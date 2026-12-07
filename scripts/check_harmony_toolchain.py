#!/usr/bin/env python3
"""Check HarmonyOS toolchain availability (read-only).

Deliberately read-only: the HarmonyOS SDK ships through DevEco Studio's GUI
installer, so there is no safe non-interactive install path. This mirrors
setup_rust_toolchain.py --check and never modifies the system.
"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

TOOLS = {
    "hvigorw": "bundled with DevEco Studio (project-local wrapper)",
    "ohpm": "OpenHarmony package manager, ships with DevEco Studio",
    "node": "required by hvigor (DevEco bundles one)",
    "hdc": "HarmonyOS device connector, ships with the SDK",
}


def report(label: str, ok: bool, detail: str = "") -> bool:
    status = "OK     " if ok else "MISSING"
    print(f"  [{status}] {label:12} {detail}")
    return ok


def find_deveco() -> list:
    """Look for DevEco Studio install directories in common locations."""
    candidates = [
        Path(r"C:/Program Files/Huawei/DevEco Studio"),
        Path(r"C:/Program Files/Huawei/DevEco-Studio"),
        Path.home() / "AppData/Local/Huawei/DevEcoStudio",
    ]
    return [p for p in candidates if p.exists()]


def check() -> int:
    print("HarmonyOS toolchain check:")
    found = {}
    for name, hint in TOOLS.items():
        path = shutil.which(name)
        found[name] = report(name, path is not None, path or f"missing — {hint}")

    ide = find_deveco()
    if ide:
        print(f"  [OK     ] DevEco Studio {ide[0]}")
    else:
        print("  [INFO   ] DevEco Studio 未在常见路径发现（也可能装在自定义目录）")

    if shutil.which("node"):
        try:
            proc = subprocess.run(["node", "-v"], text=True, capture_output=True, timeout=15)
            print(f"  node version: {proc.stdout.strip()}")
        except (OSError, subprocess.TimeoutExpired):
            pass

    sdk_root = Path.home() / "AppData/Local/OpenHarmony/Sdk"
    sdk_alt = Path.home() / "AppData/Local/Huawei/Sdk"
    sdk = sdk_root if sdk_root.exists() else (sdk_alt if sdk_alt.exists() else None)
    print(f"  SDK path: {sdk}" if sdk else "  SDK path: 未找到（需在 DevEco Studio 内下载）")

    ready = all(found.values())
    print(f"\nresult: {'READY' if ready else 'NOT READY'}")
    if not ready:
        print("note: 鸿蒙构建无法通过命令行安装解决，需在 DevEco Studio 中完成 SDK 下载与签名。")
    return 0 if ready else 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Check HarmonyOS toolchain (read-only)")
    parser.add_argument("--check", action="store_true", help="report status only (default)")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    args = parser.parse_args(argv)

    if args.json:
        payload = {name: bool(shutil.which(name)) for name in TOOLS}
        print(json.dumps({"tools": payload, "deveco": [str(p) for p in find_deveco()]}, indent=2))
        return 0
    return check()


if __name__ == "__main__":
    sys.exit(main())
