#!/usr/bin/env python3
"""Scaffold a Rust-first high-performance web project.

All application logic lives in the Rust crate; TypeScript is a ~5-line
bootstrap shell. Copies assets/rust-web-starter/ verbatim, including hidden
files such as .gitignore.
"""
import argparse
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE.parent / "assets" / "rust-web-starter"


def scaffold(target: Path, force: bool) -> int:
    if target.exists() and any(target.iterdir()):
        if not force:
            print(f"ERROR: {target} is not empty. Use --force to overwrite.", file=sys.stderr)
            return 2
        shutil.rmtree(target)
    target.mkdir(parents=True, exist_ok=True)

    copied = 0
    # rglob includes dotfiles such as .gitignore.
    for item in TEMPLATE.rglob("*"):
        rel = item.relative_to(TEMPLATE)
        dest = target / rel
        if item.is_dir():
            dest.mkdir(parents=True, exist_ok=True)
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, dest)
            copied += 1
    print(f"OK: copied {copied} files from rust-web-starter -> {target}")

    missing = [t for t in ("rustup", "cargo", "wasm-pack") if not shutil.which(t)]
    print("\nRust-first project ready.")
    if missing:
        print(f"WARNING: missing toolchains: {', '.join(missing)}")
        print("  Run: python scripts/setup_rust_toolchain.py --check")
        print("  Then: python scripts/setup_rust_toolchain.py --install --yes")
        print("  (installation requires disk space; script checks before acting)")
    else:
        print("Toolchains detected. Next steps:")
        print(f"  cd {target}")
        print("  npm install && npm run build && npm run dev")

    print("\nArchitecture:")
    print("  rust/src/lib.rs   - state, DOM binding, rendering (all application logic)")
    print("  rust/src/kernel.rs - pure Rust compute kernels + unit tests")
    print("  src/main.ts       - 5-line bootstrap only")
    print("  index.html        - minimal shell")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Scaffold a Rust-first web project")
    parser.add_argument("target", help="destination directory")
    parser.add_argument("--force", action="store_true", help="overwrite a non-empty directory")
    args = parser.parse_args(argv)
    return scaffold(Path(args.target).resolve(), args.force)


if __name__ == "__main__":
    sys.exit(main())
