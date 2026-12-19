#!/usr/bin/env python3
"""Hand off explicit Dashboard clicks to Alfred's existing workflow actions."""

import json
import os
import re
import secrets
import sys
import time

sys.dont_write_bytecode = True
from cpu_status import WORKFLOW_ID, workflow_cache

TRIGGER = "dashboard-action"
TICKET_AGE = 30


def mounted(path):
    return isinstance(path, str) and os.path.isabs(path) and os.path.ismount(path)


def valid_action(route, mount):
    if route == "browse":
        return mounted(mount)
    return route in ("analyze", "terminal", "view-dashboard", "view-analyze", "view-clean", "view-uninstall") and mount == ""


def ticket_url(route, mount=""):
    if not valid_action(route, mount):
        raise ValueError("This action or mounted volume is unavailable.")
    directory = workflow_cache() / "dashboard-actions"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    now = time.time()
    for old in directory.glob("*.json"):
        try:
            if now - old.stat().st_mtime > TICKET_AGE:
                old.unlink()
        except OSError:
            pass
    token = secrets.token_hex(16)
    path = directory / (token + ".json")
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w", encoding="utf-8") as file:
        json.dump({"route": route, "mount": mount, "created": now}, file)
    return f"alfred://runtrigger/{WORKFLOW_ID}/{TRIGGER}/?argument={token}"


def consume(token):
    if not re.fullmatch(r"[0-9a-f]{32}", token):
        return None
    path = workflow_cache() / "dashboard-actions" / (token + ".json")
    try:
        raw = path.read_text(encoding="utf-8")
        path.unlink()  # Only the consumer that removes the ticket may dispatch it.
        request = json.loads(raw)
        if not 0 <= time.time() - request["created"] <= TICKET_AGE:
            return None
        route, mount = request["route"], request["mount"]
        return (route, mount) if valid_action(route, mount) else None
    except (OSError, KeyError, TypeError, ValueError):
        return None


def main():
    action = consume(sys.argv[1]) if len(sys.argv) == 2 else None
    route, mount = action or ("", "")
    print(json.dumps({"alfredworkflow": {"arg": route[5:] if route.startswith("view-") else mount, "variables": {"dashboard_route": route}}}))


if __name__ == "__main__":
    main()
