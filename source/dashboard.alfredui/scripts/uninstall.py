#!/usr/bin/env python3
"""Dedicated Uninstall window. Startup only reads the inventory."""
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import appearance
import apps
import interactive


def main(args):
    if args[0] == "menu":
        return appearance.menu_action(args, "moleDashboardWindow", ["themeMenu", "sizeMenu"])
    if args == ["load"]:
        return apps.dispatch([])
    if args[0] == "remember":
        return apps.remember(args[1])
    if args[0] == "stop":
        return interactive.cancel_scan(args[1])
    if args[0] == "answer":
        try:
            return interactive.answer(*args[1:])
        except (OSError, ValueError):
            return {}
    if args[0] == "waiting":
        return interactive.poll(args[1])
    if args[0] == "scanning":
        return interactive.progress(args[1])
    if args and args[0] in ("theme", "appearance"):
        return appearance.action(*args)
    if len(args) >= 3 and args[0] == "uninstall":
        return apps.dispatch(args[1:])
    raise ValueError


if __name__ == "__main__":
    try:
        action = main(sys.argv[1:])
    except Exception as exc:
        print(type(exc).__name__, file=sys.stderr)
        action = {"pulse": {"interval": 0}, "variables": {"appSession": "reload"},
                  "update": {"ids": dict(apps.failure(),navBar={"hidden":False}), "relayout": True}}
    print(json.dumps(action, ensure_ascii=False))
