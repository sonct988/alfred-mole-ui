"""Session-local Mole inventory, dry-run review and explicit in-window confirmation."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import json
import math
import os
import plistlib
import re
import secrets
import subprocess
import tempfile
import time

import menu
import reports
import interactive
from scan_plan import MAX_RETRIES, Plan

PAGE_SIZES = (10, 20, 30, 50)
TTL = 3600
REVIEW_TTL = 30 * 60


SORTS = {"Name":("name","Name"), "Source":("source","App"), "Size":("bytes","Size"),
         "Used":("used","Last Used"), "Date":("date","Installed")}


def installed(app):
    app.update(used=0,version="—",bytes=menu.parse_mem_to_bytes(app["size"]))
    try:
        meta=plistlib.loads((Path(app["path"])/"Contents/Info.plist").read_bytes())
        app["version"]=str(meta.get("CFBundleShortVersionString") or meta.get("CFBundleVersion") or "—")
    except (OSError,ValueError,TypeError,AttributeError):
        pass
    try:
        raw=subprocess.check_output(["/usr/bin/mdls","-name","kMDItemLastUsedDate","-name","kMDItemDateAdded",
                                     "-plist","-",app["path"]],timeout=3,stderr=subprocess.DEVNULL)
        attrs=plistlib.loads(raw)
    except (OSError,ValueError,TypeError,subprocess.SubprocessError):
        attrs={}
    for key,field in (("used","kMDItemLastUsedDate"),("date","kMDItemDateAdded")):
        dt=attrs.get(field)
        app[key]=dt.replace(tzinfo=timezone.utc).timestamp() if isinstance(dt,datetime) else 0
    try:
        raw = subprocess.check_output(["/usr/sbin/pkgutil", "--file-info-plist", app["path"]],
                                      timeout=3, stderr=subprocess.DEVNULL)
        receipts = plistlib.loads(raw).get("path-info", [])
        stamp = max((int(r.get("install-time", 0)) for r in receipts), default=0)
        if stamp > 0:
            app.update(date=stamp, date_source="Package receipt")
            return
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        pass
    app["date_source"] = "Date added · No installation receipt"


def inventory():
    rows = json.loads(menu.shell(["mo", "uninstall", "--list"], timeout=None))
    if not isinstance(rows, list):
        raise ValueError
    for app in rows:
        app["identity"] = identity(app)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(installed, rows))
    return rows


def identity(app):
    try:
        stat = Path(app["path"]).lstat()
        return [stat.st_dev, stat.st_ino, stat.st_mtime_ns]
    except OSError:
        return None


def page(state):
    rows = state["rows"]
    words = state["query"].casefold().split()
    indices = [i for i, r in enumerate(rows) if all(w in
               " ".join((r["name"], r["bundle_id"], r["path"], r["source"])).casefold() for w in words)]
    column = SORTS[state["sort"]][0]
    indices.sort(key=lambda i: rows[i]["name"].casefold())
    def value(i):
        v=rows[i].get(column)
        return v.casefold() if isinstance(v,str) else v
    indices.sort(key=value,reverse=state["descending"])
    if column in ("date","used"):
        indices.sort(key=lambda i:not value(i))
    limit = state["limit"]
    count = max(1, math.ceil(len(indices) / limit))
    state["page"] = min(count - 1, max(0, state["page"]))
    start = state["page"] * limit
    return indices[start:start+limit], count, len(indices)


def cell(state, index):
    row = state["rows"][index]
    selected = index in state["selected"]
    return {
        "uid": str(index), "appIndex": str(index),
        "tick.image": {"type": "symbol", "src": "checkmark.square.fill" if selected else "square",
                       "size": {"width": 18, "height": 18}},
        "tick.tooltip": ("Deselect " if selected else "Select ") + row["name"],
        "appIcon.image": {"type": "fileicon", "src": row["path"]},
        "appName.text": row["name"], "appName.tooltip": row["path"],
        "lastUsed.text":datetime.fromtimestamp(row["used"]).strftime("%Y-%m-%d") if row["used"] else "—",
        "bundle.text": row["version"]+"   ·   "+ row["bundle_id"], "bundle.tooltip": row["path"],
        "size.text": row["size"], "source.text": row["source"],
        "date.text": datetime.fromtimestamp(row["date"]).strftime("%Y-%m-%d") if row["date"] else "—",
        "date.tooltip": row["date_source"] if row["date"] else "Installation date unavailable",
    }


def display(state, changed=None):
    indices, pages, total = page(state)
    current = state["page"] + 1
    selected = state["selected"]
    ids = {
        "sectionTitle": {"text": "Uninstall"},
        "activity": {"text": f"{total} {'app' if total == 1 else 'apps'}   ·   {len(selected)} selected   ·   Preview only"},
        "appsPanel": {"hidden": False}, "reviewPanel": {"hidden": True},
        "appList": {"hidden": False},
        **{"sort"+k:{"text":name+((" ↓" if state["descending"] else " ↑") if state["sort"]==k else ""),
                        "bordered":state["sort"]==k} for k,(_,name) in SORTS.items()},
        "pageCaption": {"text": f"{state['limit']} / page"},
        "appPages": {"text": f"Page {current} of {pages}" if total else "No matches"},
        "prev": {"enabled": current > 1}, "next": {"enabled": current < pages},
        "scan": {"enabled": bool(selected)}, "clear": {"enabled": bool(selected)},
        "continueApp": {"enabled": False}, "report": {"text": ""},
    }
    if changed is None:
        data = {"src": [cell(state, i) for i in indices]}
    else:
        data = {"modify": {"replace": {"autoselect": True, "srcmap": {str(changed): cell(state, changed)}}}}
    ids["appTable"] = {"data": data}
    if changed is not None:
        ids["appTable"].update(select=str(changed), focus=True)
        return {k: ids[k] for k in ("activity","appTable","clear","scan")}
    if indices:
        ids["appTable"]["select"] = str(indices[0])
    return ids


class ScanError(ValueError):
    """A user-facing reason why a scan cannot proceed."""


def targets(state):
    names = []
    for index in state["selected"]:
        app = state["rows"][index]
        name = app["name"]
        if (not name.strip() or not name.isprintable() or name.startswith("-") or re.search(r"[\x00-\x1f\x7f*?\[\\/]", name)
                or not app["identity"] or identity(app) != app["identity"]
                or sum(name.casefold() in (a["name"].casefold(), Path(a["path"]).stem.casefold())
                       for a in state["rows"]) != 1):
            raise ScanError("A selected app changed, is missing or has an ambiguous name. Reload the app list.")
        names.append(name)
    if not names:
        raise ValueError
    return names


def preference():
    folder = os.environ.get("alfred_workflow_data") or (
        Path.home() / "Library/Application Support/Alfred/Workflow Data" / menu.cpu_status.WORKFLOW_ID)
    return Path(folder) / "include-personal-data.json"


def include_data():
    try:
        return json.loads(preference().read_bytes()) is True
    except (OSError, ValueError):
        return False


def remember(value):
    path = preference()
    try:
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        save(path, value.lower() in ("1", "true", "yes"))
        return {}
    except OSError:
        return {"update": {"ids": {"activity": {"text": "Could not save this choice. Check it again next time."}}}}


def dry_run(state, token, names):
    cmd = ["mo", "uninstall", "--dry-run", *state["policy"], *names]
    with subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          start_new_session=True, env=dict(os.environ, PATH=menu.PATH_STRING,
                                                           NO_COLOR="1", MOLE_DRY_RUN="1")) as result:
        # Poll only for cancellation. Mole owns the scan duration and its probe timeouts.
        while True:
            if interactive.cancelled(token):
                interactive.stop_process(result)
                return None
            try:
                output, _ = result.communicate(timeout=0.5)
                break
            except subprocess.TimeoutExpired:
                continue
    report = re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]", "", output.decode(errors="replace")).strip()
    if interactive.cancelled(token):
        return None
    if result.returncode or "Dry run complete" not in report or "no apps were removed" not in report:
        if "cannot be removed safely" in report:
            report = "Mole blocked this location. Protected data was left in place.\n\n" + report
        raise ScanError("Preview incomplete. Review Mole’s output before retrying.\n\n" + reports.literal(report))
    paths = {row["name"]: row["path"] for row in state["rows"] if row["name"] in names}
    try:
        return Plan(report, paths)
    except ValueError as exc:
        raise ScanError("Could not match the preview to the selected apps.\n\n" + reports.literal(report)) from exc


def preview(state, token):
    names = targets(state)
    plan = dry_run(state, token, names)
    attempts = {}
    stopped = failure("Scan cancelled. No removal requested.", "Cancelled")
    if plan is None:
        return stopped
    for name in names:
        if not plan.incomplete(name):
            continue
        for attempt in range(1, MAX_RETRIES + 1):
            if interactive.cancelled(token):
                return stopped
            targets(state)
            save(interactive.channel(token).with_suffix(".retry"),
                 f"Rescanning {name} · Attempt {attempt}/{MAX_RETRIES}")
            retry = dry_run(state, token, [name])
            if retry is None:
                return stopped
            attempts[name] = attempt
            plan.replace(name, retry)
            if not plan.incomplete(name):
                break

    targets(state)
    if interactive.cancelled(token):
        return stopped
    partial = [name for name in names if plan.incomplete(name)]
    summary = []
    if attempts or any(plan.warning(name) for name in names):
        for name in names:
            status = "Scanned"
            if name in partial:
                status = "**Incomplete · related data may remain**"
            elif plan.warning(name):
                status = "Shared data protected"
            if name in attempts:
                status += f" · {attempts[name]}/{MAX_RETRIES} retries used"
            summary.append(f"- {reports.literal(name)} · {status}")
    report = reports.uninstall(plan.render(), names, True, summary)
    state["plan"] = plan.signature()
    state["reviewed"] = time.time()
    deadline = datetime.fromtimestamp(state["reviewed"] + REVIEW_TTL).strftime("%H:%M:%S")
    policy = "Include personal data" if state["policy"] == ["--with-data"] else "Keep personal data"
    note = f"{len(partial)} incomplete · Check remaining data" if partial else "Review the plan"
    return {"appList": {"hidden": True}, "reviewPanel": {"hidden": False},
            "activity": {"text": f"{len(names)} selected   ·   {policy}   ·   {note}"},
            "warning": {"text": f"Preview valid until {deadline} · Mole will recheck before removal."},
            "report": {"text": report}, "continueApp": {"enabled": True}}


def save(path, state):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as stream:
        json.dump(state, stream)
    os.replace(stream.name, path)


def failure(message="Could not read the app list. Go back to reload it.", title="Could not complete this step"):
    return {"sectionTitle": {"text": "Uninstall"}, "activity": {"text": title},
            "appList": {"hidden": True}, "reviewPanel": {"hidden": False}, "scanClock": {"hidden": True},
            "report": {"text": message},
            "continueApp": {"enabled": False}}


def dispatch(args):
    directory = menu.cpu_status.workflow_cache() / "uninstall-ui"
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    token = ""
    changed = None
    try:
        if not args or (args[0] == "back" and not re.fullmatch("[0-9a-f]{32}", args[1])):
            for old in directory.iterdir():
                if old.suffix not in (".json", ".busy", ".stop", ".retry"):
                    continue
                # Keep active scans cancellable even if a large batch takes over an hour.
                try:
                    if old.suffix == ".busy":
                        owner = json.loads(old.read_bytes()).get("worker")
                        if owner:
                            os.kill(owner, 0)
                            continue
                    elif old.with_suffix(".busy").exists():
                        continue
                except ProcessLookupError:
                    pass
                except (OSError, ValueError, TypeError):
                    continue
                if old.exists() and time.time() - old.stat().st_mtime > TTL:
                    old.unlink(missing_ok=True)
            token = secrets.token_hex(16)
            state = dict(rows=inventory(), selected=[], query="", sort="Date", descending=True, page=0, limit=10)
            path = directory / (token + ".json")
            op = "init"
        else:
            op, token, *values = args
            if not re.fullmatch("[0-9a-f]{32}", token):
                raise ValueError
            path = directory / (token + ".json")
            if not path.exists() or time.time() - path.stat().st_mtime > TTL:
                raise ScanError("Session expired. Go back to reload the app list.")
            state = json.loads(path.read_text())
        state.pop("reviewed", None)
        state.pop("plan", None)
        if op in ("preview", "prepare"):
            # Consume a preview before handoff, including failures and repeated clicks.
            busy = directory / (token + ".busy")
            path.rename(busy)
            path = busy
            state = json.loads(path.read_text())
            save(busy, {"worker": os.getpid()})
            reviewed = state.pop("reviewed", None)
            if op == "prepare":
                if not state.get("plan") or not reviewed or not 0 <= time.time() - reviewed < REVIEW_TTL:
                    raise ScanError("Preview expired after 30 minutes. Use Back to apps to preview again.")
                title, detail = interactive.run(token,state,targets)
                if title == "Removal complete" and state.get("policy")==["--with-data"]:
                    from residuals import audit
                    note,remains=audit([state["rows"][i]["bundle_id"] for i in state["selected"]])
                    if remains:
                        title="App removed · Review remaining data"
                    detail=note+"\n\n"+detail
                ids = {"activity":{"text":title}, "report":{"text":"## " + title + "\n\n" + detail},
                       "reviewPanel":{"hidden":False},"appList":{"hidden":True},"continueApp":{"enabled":False}}
                if title in ("Removal complete", "App removed · Review remaining data", "Removal incomplete", "Removal not verified", "Administrator access required"):
                    ids["warning"] = {"text": "Back to apps reloads the installed app list."}
                    token="reload"
            else:
                state.pop("plan", None)
                state["policy"] = ["--with-data"] if values and values[0].lower() in ("1","true","yes") else ["--keep-data"]
                ids = preview(state, token)
        else:
            if op == "search":
                state.update(query=values[0] if values else "", page=0)
            elif op == "sort":
                key=values[0]
                if key not in SORTS:
                    raise ValueError
                descend=not state["descending"] if state["sort"]==key else key in ("Date","Used","Size")
                state.update(sort=key,descending=descend,page=0)
            elif op == "size" and int(values[0]) in PAGE_SIZES:
                state.update(limit=int(values[0]), page=0)
            elif op in ("next", "prev"):
                state["page"] += 1 if op == "next" else -1
            elif op == "toggle":
                if not values or not values[0].isdigit():
                    return {}
                changed = int(values[0])
                if changed not in page(state)[0]:
                    raise ValueError
                chosen = state["selected"]
                if changed in chosen:
                    chosen.remove(changed)
                else:
                    chosen.append(changed)
            elif op == "clear":
                state["selected"] = []
            ids = display(state, changed)
            if op == "init":
                ids.update(findApp={"text": ""}, withData={"checked": include_data()})
        if token != "reload":
            save(directory / (token + ".json"), state)
        if op in ("init","next","prev","back"):
            ids["appTable"]["focus"]=True
    except (OSError, ValueError, KeyError, IndexError, TypeError, subprocess.SubprocessError) as exc:
        if "path" in locals() and path.suffix == ".busy" and "state" in locals():
            state.pop("reviewed", None)
            save(directory / (token + ".json"), state)
        else:
            token = "reload"
        if isinstance(exc, ScanError):
            ids = failure(str(exc))
            if op != "prepare":
                token = "reload"
        elif isinstance(exc, FileNotFoundError) and exc.filename == "mo":
            ids = failure("Mole CLI was not found. Check its installation in Diagnostics.")
        else:
            ids = failure()
    finally:
        if "path" in locals() and path.suffix == ".busy":
            path.with_suffix(".retry").unlink(missing_ok=True)
            path.with_suffix(".stop").unlink(missing_ok=True)
            path.unlink(missing_ok=True)
    if changed is None:
        ids.setdefault("warning", {"text": "Mole checks the plan again before confirmation."})
        ids["navBar"] = {"hidden":False}
        ids["scanClock"] = {"hidden": True}
        ids["livePanel"] = {"hidden": True}
    return {"pulse": {"interval": 0}, "variables": {"appSession": token}, "update": {"ids": ids, "relayout": changed is None}}
