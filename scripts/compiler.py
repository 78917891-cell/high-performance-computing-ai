#!/usr/bin/env python3
"""Performance-first compiler driver / build orchestrator.

Wraps the toolchains needed by the perf-first-stack skill and reports real
exit codes honestly. Never reports success when an underlying command fails.

Commands:
  check    detect available toolchains
  kernel   compile a JSON DSL spec into WASM (+ optional TS glue)
  wasm     compile a Rust crate to WebAssembly via wasm-pack/cargo
  ts       type-check/compile TypeScript via tsc
  build    run all requested stages, aggregate exit codes
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(cmd, cwd=None) -> int:
    """Run a command, stream its output, return its real exit code."""
    print(f"$ {' '.join(str(c) for c in cmd)}")
    try:
        proc = subprocess.run(
            [str(c) for c in cmd], cwd=cwd, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
    except OSError as exc:
        print(f"ERROR: cannot execute {cmd[0]}: {exc}", file=sys.stderr)
        return 127
    if proc.stdout:
        print(proc.stdout, end="")
    if proc.stderr:
        print(proc.stderr, end="", file=sys.stderr)
    print(f"[exit {proc.returncode}]")
    return proc.returncode


def check_toolchains() -> int:
    tools = {
        "python": "already running this script",
        "node": "https://nodejs.org",
        "npm": "ships with Node",
        "npx": "ships with Node",
        "tsc": "npm i -g typescript  (or use npx tsc)",
        "esbuild": "npm i -g esbuild",
        "rustup": "https://rustup.rs",
        "cargo": "ships with rustup",
        "wasm-pack": "cargo install wasm-pack",
        "wasm-bindgen": "cargo install wasm-bindgen-cli",
    }
    found = []
    missing = []
    print("Toolchain availability:")
    for name, hint in tools.items():
        path = shutil.which(name)
        if path:
            found.append(name)
            print(f"  [OK]      {name:14} {path}")
        else:
            missing.append(name)
            print(f"  [MISSING] {name:14} install: {hint}")
    print(f"\nsummary: {len(found)} found, {len(missing)} missing")
    print("note: the built-in kernel compiler (kernel command) needs none of these.")
    return 0


def compile_kernel(args) -> int:
    cmd = [sys.executable, str(HERE / "wasm_kernel.py"), args.spec]
    if args.output:
        cmd += ["-o", args.output]
    if args.gen_ts:
        cmd += ["--gen-ts", args.gen_ts]
    if args.wasm_url:
        cmd += ["--wasm-url", args.wasm_url]
    return run(cmd)


def compile_wasm(args) -> int:
    crate = Path(args.crate).resolve()
    if not (crate / "Cargo.toml").is_file():
        print(f"ERROR: no Cargo.toml in {crate}", file=sys.stderr)
        return 2
    out = args.output or str(crate.parent / "public" / "wasm")

    if shutil.which("wasm-pack"):
        cmd = ["wasm-pack", "build", str(crate), "--target", args.target,
               "--out-dir", out]
        cmd.append("--release" if args.release else "--dev")
        print("path: wasm-pack")
        return run(cmd)

    if shutil.which("cargo"):
        print("path: cargo (wasm-pack not found; bindings will not be generated)")
        cmd = ["cargo", "build", "--manifest-path", str(crate / "Cargo.toml"),
               "--target", "wasm32-unknown-unknown"]
        if args.release:
            cmd.append("--release")
        rc = run(cmd)
        if rc == 0:
            print(f"NOTE: raw .wasm is under {crate}/target/wasm32-unknown-unknown/. "
                  "Install wasm-pack to generate JS/TS bindings.")
        return rc

    print("ERROR: neither wasm-pack nor cargo found. "
          "Install via https://rustup.rs then 'cargo install wasm-pack'.", file=sys.stderr)
    return 127


def compile_ts(args) -> int:
    if args.file:
        cmd = ["npx", "--yes", "tsc", args.file, "--noEmit"] if shutil.which("npx") else ["tsc", args.file, "--noEmit"]
    else:
        project = args.project or "tsconfig.json"
        cmd = ["npx", "--yes", "tsc", "-p", project] if shutil.which("npx") else ["tsc", "-p", project]
    if args.no_emit:
        cmd.append("--noEmit")
    compiler = shutil.which("npx") or shutil.which("tsc")
    if not compiler:
        print("ERROR: no TypeScript compiler found. Install Node.js and 'npm i -g typescript'.",
              file=sys.stderr)
        return 127
    return run(cmd)


def build(args) -> int:
    """Run requested stages. Returns 0 only when every executed stage returns 0."""
    results = []
    if args.spec:
        print("=== stage: kernel -> WASM ===")
        results.append(("kernel", compile_kernel(args)))
    if args.crate:
        print("=== stage: Rust -> WASM ===")
        results.append(("wasm", compile_wasm(args)))
    if args.tsconfig or args.file:
        print("=== stage: TypeScript ===")
        results.append(("typescript", compile_ts(args)))

    if not results:
        print("ERROR: nothing to build. Pass --spec, --crate, and/or --tsconfig.", file=sys.stderr)
        return 2

    print("\n=== build summary ===")
    for name, rc in results:
        print(f"  {name:12} {'GREEN' if rc == 0 else 'RED'}  exit={rc}")
    failures = [name for name, rc in results if rc != 0]
    if failures:
        print(f"BUILD FAILED: {', '.join(failures)}")
        return 1
    print("BUILD OK")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="perf-first-stack compiler driver")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("check", help="detect available toolchains")

    p_kernel = sub.add_parser("kernel", help="compile JSON DSL to WASM")
    p_kernel.add_argument("spec", help="JSON spec file, or - for stdin")
    p_kernel.add_argument("-o", "--output")
    p_kernel.add_argument("--gen-ts", metavar="PATH")
    p_kernel.add_argument("--wasm-url")

    p_wasm = sub.add_parser("wasm", help="compile a Rust crate to WASM")
    p_wasm.add_argument("--crate", required=True)
    p_wasm.add_argument("--target", default="web", choices=["web", "nodejs", "bundler", "no-modules"])
    p_wasm.add_argument("--release", action="store_true")
    p_wasm.add_argument("--out", dest="output")

    p_ts = sub.add_parser("ts", help="compile/type-check TypeScript")
    p_ts.add_argument("--project", default="tsconfig.json")
    p_ts.add_argument("--file")
    p_ts.add_argument("--noEmit", action="store_true")

    p_build = sub.add_parser("build", help="run multiple stages with honest exit codes")
    p_build.add_argument("--spec", help="kernel JSON spec")
    p_build.add_argument("-o", "--output")
    p_build.add_argument("--gen-ts", metavar="PATH")
    p_build.add_argument("--wasm-url")
    p_build.add_argument("--crate", help="Rust crate dir")
    p_build.add_argument("--target", default="web")
    p_build.add_argument("--release", action="store_true")
    p_build.add_argument("--tsconfig")
    p_build.add_argument("--file")
    p_build.add_argument("--noEmit", action="store_true")

    args = parser.parse_args(argv)
    if args.command == "check":
        return check_toolchains()
    if args.command == "kernel":
        return compile_kernel(args)
    if args.command == "wasm":
        return compile_wasm(args)
    if args.command == "ts":
        return compile_ts(args)
    if args.command == "build":
        return build(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
