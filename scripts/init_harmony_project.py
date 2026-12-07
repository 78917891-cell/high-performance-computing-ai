#!/usr/bin/env python3
"""Scaffold a HarmonyOS app project (ArkTS UI + C++ NDK hot path).

Mirrors init_rust_project.py: copies the bundled template verbatim (including
dotfiles and binary icons), then verifies the critical files landed and reports
toolchain status.

Honest limitation: this script cannot compile or validate the HAP. Building
requires DevEco Studio / the HarmonyOS SDK toolchain (hvigorw + ohpm), which is
not installable non-interactively.
"""
import argparse
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE.parent / "assets" / "harmony-starter"

REQUIRED = [
    "AppScope/app.json5",
    "AppScope/resources/base/media/app_icon.png",
    "build-profile.json5",
    "hvigorfile.ts",
    "oh-package.json5",
    "entry/build-profile.json5",
    "entry/hvigorfile.ts",
    "entry/oh-package.json5",
    "entry/src/main/module.json5",
    "entry/src/main/ets/entryability/EntryAbility.ets",
    "entry/src/main/ets/pages/Index.ets",
    "entry/src/main/cpp/CMakeLists.txt",
    "entry/src/main/cpp/napi_init.cpp",
    "entry/src/main/cpp/types/libentry/Index.d.ts",
    "entry/src/main/resources/base/profile/main_pages.json",
    "entry/src/main/resources/base/element/string.json",
    "entry/src/main/resources/base/element/color.json",
    "entry/src/ohosTest/ets/test/Ability.test.ets",
]


def scaffold(target: Path, force: bool) -> int:
    if target.exists() and any(target.iterdir()):
        if not force:
            print(f"ERROR: {target} is not empty. Use --force to overwrite.", file=sys.stderr)
            return 2
        shutil.rmtree(target)
    target.mkdir(parents=True, exist_ok=True)

    copied = 0
    for item in TEMPLATE.rglob("*"):
        rel = item.relative_to(TEMPLATE)
        dest = target / rel
        if item.is_dir():
            dest.mkdir(parents=True, exist_ok=True)
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, dest)
            copied += 1
    print(f"OK: copied {copied} files from harmony-starter -> {target}")

    missing = [p for p in REQUIRED if not (target / p).is_file()]
    if missing:
        print("ERROR: template incomplete, missing:", file=sys.stderr)
        for p in missing:
            print(f"  - {p}", file=sys.stderr)
        return 3
    print(f"OK: all {len(REQUIRED)} critical files present")

    tools = {t: shutil.which(t) for t in ("hvigorw", "ohpm", "node", "hdc")}
    absent = [k for k, v in tools.items() if not v]
    print("\nHarmonyOS project ready.")
    if absent:
        print(f"WARNING: not on PATH: {', '.join(absent)}")
        print("  HarmonyOS builds require DevEco Studio + the HarmonyOS SDK.")
        print("  Open the folder in DevEco Studio, let it sync, then Run.")
        print("  CLI alternative (after SDK install): hvigorw assembleHap --mode module -p product=default")
    else:
        print("Toolchain detected: " + ", ".join(f"{k}" for k, v in tools.items() if v))

    print("\nArchitecture:")
    print("  entry/src/main/ets/pages/Index.ets     - ArkTS UI (declarative, app-layer logic)")
    print("  entry/src/main/ets/entryability/       - UIAbility lifecycle")
    print("  entry/src/main/cpp/napi_init.cpp       - C++ kernels exposed via NAPI")
    print("  entry/src/ohosTest/                    - instrumented tests (hand-computed assertions)")
    print("\nNot verified: this scaffold was generated without the HarmonyOS SDK;")
    print("it reproduces the official Stage-model layout but has not been compiled.")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Scaffold a HarmonyOS ArkTS + C++ NDK project")
    parser.add_argument("target", help="destination directory")
    parser.add_argument("--force", action="store_true", help="overwrite a non-empty directory")
    args = parser.parse_args(argv)
    return scaffold(Path(args.target).resolve(), args.force)


if __name__ == "__main__":
    sys.exit(main())
