#!/usr/bin/env python3
"""Scaffold a high-performance TypeScript + WASM web project.

Copies the bundled starter template and compiles the example kernels into a
real .wasm module plus a typed TypeScript loader. No Rust toolchain required.
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE.parent / "assets" / "web-starter"


def scaffold(target: Path, force: bool) -> int:
    if target.exists() and any(target.iterdir()):
        if not force:
            print(f"ERROR: {target} is not empty. Use --force to overwrite.", file=sys.stderr)
            return 2
        shutil.rmtree(target)
    target.mkdir(parents=True, exist_ok=True)

    for item in TEMPLATE.rglob("*"):
        rel = item.relative_to(TEMPLATE)
        dest = target / rel
        if item.is_dir():
            dest.mkdir(parents=True, exist_ok=True)
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, dest)
    print(f"OK: copied starter template -> {target}")

    # Compile the example kernels into a real WASM module + typed TS loader.
    cmd = [
        sys.executable, str(HERE / "wasm_kernel.py"),
        str(target / "kernels.json"),
        "-o", str(target / "public" / "kernels.wasm"),
        "--gen-ts", str(target / "src" / "wasm" / "kernels.ts"),
    ]
    proc = subprocess.run([str(c) for c in cmd], text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    print(proc.stdout, end="")
    if proc.stderr:
        print(proc.stderr, end="", file=sys.stderr)
    if proc.returncode != 0:
        print("ERROR: kernel compilation failed during scaffold", file=sys.stderr)
        return proc.returncode

    print("\nProject ready. Next steps:")
    print(f"  cd {target}")
    print("  npm install")
    print("  npm run dev")
    print("\nOptional: compile the Rust core for production")
    print("  python scripts/compiler.py wasm --crate ./rust --target web --release --out ./public/wasm")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Scaffold a TS + WASM high-performance web project")
    parser.add_argument("target", help="destination directory")
    parser.add_argument("--force", action="store_true", help="overwrite a non-empty directory")
    args = parser.parse_args(argv)
    return scaffold(Path(args.target).resolve(), args.force)


if __name__ == "__main__":
    sys.exit(main())
