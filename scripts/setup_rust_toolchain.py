#!/usr/bin/env python3
"""Detect or install the Rust -> WebAssembly toolchain.

Safety rules:
  * --check does not modify anything.
  * --install without --yes only prints the plan (dry run).
  * --install --yes refuses to proceed when free disk space is insufficient.
  * No shell=True; installers are downloaded and executed explicitly.
"""
import argparse
import platform
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

MIN_FREE_GB = 4.0
TARGET = "wasm32-unknown-unknown"


def report(label: str, ok: bool, detail: str = "") -> bool:
    status = "OK     " if ok else "MISSING"
    print(f"  [{status}] {label:18} {detail}")
    return ok


def check() -> int:
    print("Rust/WASM toolchain check:")
    results = {}
    results["rustup"] = report("rustup", shutil.which("rustup") is not None,
                               shutil.which("rustup") or "")
    results["cargo"] = report("cargo", shutil.which("cargo") is not None,
                              shutil.which("cargo") or "")
    results["rustc"] = report("rustc", shutil.which("rustc") is not None,
                              shutil.which("rustc") or "")
    results["wasm-pack"] = report("wasm-pack", shutil.which("wasm-pack") is not None,
                                  shutil.which("wasm-pack") or "")
    results["node"] = report("node", shutil.which("node") is not None,
                             shutil.which("node") or "")

    if shutil.which("rustup"):
        try:
            proc = subprocess.run(["rustup", "target", "list", "--installed"],
                                  text=True, capture_output=True, timeout=30)
            installed = TARGET in proc.stdout
            results["wasm32 target"] = report("wasm32 target", installed,
                                              "installed" if installed else "not installed")
        except (OSError, subprocess.TimeoutExpired) as exc:
            results["wasm32 target"] = report("wasm32 target", False, str(exc))
    else:
        results["wasm32 target"] = report("wasm32 target", False, "rustup missing")

    ready = all(results.values())
    print(f"\nresult: {'READY' if ready else 'NOT READY'}")
    return 0 if ready else 1


def free_gb() -> float:
    usage = shutil.disk_usage(Path.home().anchor)
    return usage.free / (1024 ** 3)


def install(assume_yes: bool) -> int:
    available = free_gb()
    print(f"Free disk space on {Path.home().anchor}: {available:.1f} GB")
    if available < MIN_FREE_GB:
        print(f"ERROR: need at least {MIN_FREE_GB:.0f} GB free for rustup + wasm32 target "
              "+ wasm-pack. Refusing to install.", file=sys.stderr)
        return 2

    steps = [
        "install rustup (stable, minimal profile) with wasm32-unknown-unknown target",
        "install wasm-pack via cargo",
    ]
    print("\nPlan:")
    for i, step in enumerate(steps, 1):
        print(f"  {i}. {step}")
    if not assume_yes:
        print("\nDry run only. Re-run with --yes to execute.")
        return 0

    system = platform.system()
    tmp = Path(tempfile.mkdtemp(prefix="rust-toolchain-"))
    print(f"\nUsing temp dir: {tmp}")

    try:
        if system == "Windows":
            installer = tmp / "rustup-init.exe"
            url = "https://win.rustup.rs/x86_64"
            print(f"Downloading {url}")
            urllib.request.urlretrieve(url, installer)
            cmd = [str(installer), "-y", "--profile", "minimal",
                   "--default-toolchain", "stable", "--target", TARGET]
            rc = subprocess.run(cmd, cwd=tmp).returncode
        else:
            script = tmp / "rustup-init.sh"
            url = "https://sh.rustup.rs"
            print(f"Downloading {url}")
            urllib.request.urlretrieve(url, script)
            cmd = ["sh", str(script), "-y", "--profile", "minimal",
                   "--default-toolchain", "stable", "--target", TARGET]
            rc = subprocess.run(cmd, cwd=tmp).returncode
        if rc != 0:
            print(f"ERROR: rustup install failed with exit {rc}", file=sys.stderr)
            return rc
        print("rustup installed.")

        cargo = shutil.which("cargo") or str(Path.home() / ".cargo" / "bin" / "cargo")
        rc = subprocess.run([cargo, "install", "wasm-pack", "--locked"]).returncode
        if rc != 0:
            print(f"ERROR: wasm-pack install failed with exit {rc}", file=sys.stderr)
            return rc
        print("wasm-pack installed.")
        print("\nDone. Open a new shell so PATH picks up ~/.cargo/bin, then run:")
        print("  python scripts/setup_rust_toolchain.py --check")
        return 0
    except (OSError, urllib.error.URLError) as exc:
        print(f"ERROR: installation failed: {exc}", file=sys.stderr)
        return 2
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Detect or install Rust/WASM toolchain")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true", help="report toolchain status only")
    group.add_argument("--install", action="store_true", help="install missing toolchain")
    parser.add_argument("--yes", action="store_true", help="confirm installation (required)")
    args = parser.parse_args(argv)
    if args.check:
        return check()
    return install(args.yes)


if __name__ == "__main__":
    sys.exit(main())
