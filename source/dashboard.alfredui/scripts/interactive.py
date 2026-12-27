"""Relay a live Mole prompt to the user. Only the user's explicit response is sent."""
import json
import os
from pathlib import Path
import pty
import re
import secrets
import select
import signal
import subprocess
import time
import menu
import reports
from scan_plan import Plan

CONFIRM_TTL = 10 * 60
# Mole shares this budget between disk checks and each Finder Trash request.
DISK_VERIFY_SECONDS = 90
PROMPT = re.compile(r"(?m)^.*?Remove (\d+) apps?[^\n]*Enter confirm, ESC cancel:\s*\Z")


def channel(session):
    if not re.fullmatch("[0-9a-f]{32}", session):
        raise ValueError
    return menu.cpu_status.workflow_cache() / "uninstall-ui" / (session + ".prompt")


def cancel_scan(session):
    path = channel(session)
    if path.with_suffix(".busy").exists() and not path.exists():
        path.with_suffix(".stop").touch()
        return {"update": {"ids": {"stopScan": {"enabled": False},
                                   "scanDetail": {"text": "Stopping the scan…"}}}}
    return {}


def cancelled(session):
    return channel(session).with_suffix(".stop").exists()


def stop_process(proc):
    if proc.poll() is None:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
        except ProcessLookupError:
            pass


def progress(session):
    try:
        start = channel(session).with_suffix(".busy").stat().st_mtime
        if cancelled(session):
            return {}
        minutes, seconds = divmod(max(0, int(time.time() - start)), 60)
        message = f"Mole is scanning…   {minutes:02}:{seconds:02}"
        retry = channel(session).with_suffix(".retry")
        if retry.exists():
            message = f"{json.loads(retry.read_text())}   ·   {minutes:02}:{seconds:02}"
        elif minutes:
            message += "   ·   Large installation receipts can take several minutes."
        return {"update": {"ids": {"scanDetail": {"text": message}}}}
    except (OSError, ValueError):
        return {}


def answer(session, nonce, choice):
    path = channel(session)
    question = json.loads(path.read_text())
    if not nonce or nonce != question["nonce"] or choice not in ("remove", "cancel") or time.time() >= question["until"]:
        raise ValueError
    with path.with_suffix(".answer").open("x") as f:
        json.dump([nonce, choice], f)
    message = ("Removing apps… · Check for a macOS authentication prompt for each app."
               if choice == "remove" else "Cancelling removal…")
    return {"update":{"ids":{"approve":{"enabled":False},"decline":{"enabled":False},
                             "activity":{"text":message}}}}


def poll(session):
    try:
        if not channel(session).exists():
            return progress(session)
        q = json.loads(channel(session).read_text())
        if time.time() >= q["until"] or channel(session).with_suffix(".answer").exists():
            return {}
        deadline = time.strftime("%H:%M:%S", time.localtime(q["until"]))
        label = "Review reduced scope" if q.get("narrowed") else "Review removal"
        return {"variables":{"promptID":q["nonce"]},"pulse":{"interval":0},
                "update":{"relayout":True,"ids":{"livePanel":{"hidden":False},"scanClock":{"hidden":True},
                "activity":{"text":f"{label} · Confirm or cancel by {deadline}"},
                "liveReport":{"text":q["text"]},"approve":{"enabled":True},"decline":{"enabled":True}}}}
    except (OSError,ValueError,KeyError):
        return {}


def question(text, names, expected):
    match = PROMPT.search(text)
    if not match:
        return None
    shown = re.findall(r"^\d+\. (.+?)  .*?\|\s+Last:", text, re.M)
    if sorted(shown) != sorted(names) or int(match[1]) != len(names):
        raise ValueError
    body = text[:match.start()].replace(", press D to choose:", ":")
    if "Files to be removed:" not in body:
        raise ValueError
    for original in expected:
        display = original.replace(str(Path.home()) + "/", "~/", 1)
        if not any(line.strip().startswith("✓ " + display + " · ") or line.strip() == "✓ " + display
                   for line in body.splitlines()):
            raise ValueError
    return reports.uninstall(body, names, True).split("**Next step**")[0].replace("Removal preview","Confirm removal") + "**" + match[0].strip().split("Enter confirm")[0].strip().lstrip("➤➜→ ") + "**"


def ask(path, text, process, narrowed=False):
    nonce = secrets.token_hex(16)
    until = time.time() + CONFIRM_TTL
    temp = path.with_suffix(".pending")
    temp.write_text(json.dumps(dict(nonce=nonce,until=until,text=text,narrowed=narrowed)))
    os.replace(temp,path)
    reply = path.with_suffix(".answer")
    while time.time() < until and process.poll() is None and not cancelled(path.stem):
        try:
            code, decision = json.loads(reply.read_text())
            if time.time() >= until:
                return None
            return code == nonce and decision == "remove"
        except (FileNotFoundError, ValueError):
            time.sleep(.15)
    return None if time.time() >= until else False


def bundle_status(path):
    # A permission error is not evidence that the bundle was removed.
    try:
        os.lstat(path)
    except FileNotFoundError:
        return "absent"
    except OSError:
        return "unknown"
    return "present"


def removal_result(order, paths, rc, tail):
    """Report observed bundle state separately from Mole's execution status."""
    status = {name: bundle_status(paths[name]) for name in order}
    output = "\n\n".join(reports.literal(line) for line in tail.splitlines() if line.strip())
    if rc == 0 and all(value == "absent" for value in status.values()):
        return "Removal complete", output or "All selected app bundles are gone."

    # Only a matching CLI stop message establishes which later apps were skipped.
    stops = re.findall(
        r"(?m)^[^\w\n]*Uninstall stopped at (.+)(?:: [^\n]+ timed out| during [^\n]+ \(exit \d+\))"
        r"; apps after it were not touched\s*$", tail)
    stopped = stops[0] if len(stops) == 1 and stops[0] in status else None
    lines = []
    skipped = False
    for name, value in status.items():
        if value == "unknown":
            label = "Could not check app path"
        elif value == "absent":
            label = "App path missing" if skipped else "App removed"
        else:
            label = "Still installed"
        if name == stopped:
            label = "Stopped here · " + label
            skipped = True
        elif skipped:
            label = "Not attempted · " + label
        lines.append(f"- {reports.literal(name)} · **{label}**")

    parts = ["\n".join(lines)]
    if stopped and f"Uninstall stopped at {stopped}: app removal timed out;" in tail:
        parts.append(f"Mole timed out during app removal. Finder may request authentication "
                     f"for each app. The timeout for each Trash request is {DISK_VERIFY_SECONDS} seconds.")
    parts.append("Related files may remain. Check Applications and Trash before retrying. "
                 "Select only the apps you still want to remove.")
    if output:
        parts.extend(["### Mole output", output])
    title = "Removal incomplete" if stopped or "absent" in status.values() else "Removal not verified"
    return title, "\n\n".join(parts)


def run(session, state, validate):
    if state.get("policy") not in (["--keep-data"], ["--with-data"]):
        raise ValueError
    names = validate(state)
    paths = [state["rows"][i]["path"] for i in state["selected"]]
    path = channel(session)
    reply = path.with_suffix(".answer")
    reply.unlink(missing_ok=True)
    path.unlink(missing_ok=True)
    env = {k:v for k,v in os.environ.items() if not k.startswith("MOLE_")}
    env.update(PATH=menu.PATH_STRING, NO_COLOR="1", TERM="dumb",
               MOLE_TIMEOUT_DISK_VERIFY_SEC=str(DISK_VERIFY_SECONDS))
    master, slave = pty.openpty()
    proc = None
    authorized = False
    try:
        args = ["mo","uninstall", *state["policy"], *names]
        proc = subprocess.Popen(args, stdin=slave, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                start_new_session=True,env=env)
        os.close(slave)
        slave = -1
        buffer = bytearray()
        while True:
            if not authorized and cancelled(session):
                return "Cancelled", "Scan cancelled. No removal confirmed."
            if not select.select([proc.stdout],[],[],.3)[0]:
                continue
            chunk=os.read(proc.stdout.fileno(),65536)
            if not chunk:
                break
            buffer.extend(chunk)
            plain=re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]","",buffer.decode(errors="replace")).replace("\r","")
            if re.search(r"(?i)(password|passphrase)\s*:\s*$", plain):
                return "Administrator access required", "Mole requested a password. No credentials were sent. Check app status before using the classic Terminal action."
            if not authorized:
                text=question(plain,names,paths)
                if text:
                    if state["policy"] == ["--keep-data"] and "including personal data" in PROMPT.search(plain)[0]:
                        raise ValueError
                    current = Plan(plain[:PROMPT.search(plain).start()], dict(zip(names, paths)))
                    previous = state.get("plan")
                    affected = []
                    if current.signature() != previous:
                        affected = current.narrowed_apps(previous)
                        if not affected:
                            return "Plan changed · Preview again", (
                                "Mole could not verify the same removal scope. No removal confirmed. "
                                "Use Back to apps to review the selection and preview again.\n\n" +
                                reports.uninstall(current.render(), names, False))
                        labels = ", ".join(reports.literal(name) for name in affected)
                        text = ("## Reduced removal scope\n\n**App only** · " + labels +
                                "\n\nMole could not check all paths for these apps. Their related data "
                                "will remain. Review the list below. Cancel to scan again.\n\n" + text)
                    decision = ask(path, text, proc, narrowed=bool(affected))
                    if not decision:
                        os.write(master,b"\x1b")
                        if decision is None:
                            return "Confirmation expired", "No removal confirmed within 10 minutes. Use Back to apps to preview again."
                        return "Cancelled","No removal confirmed."
                    if cancelled(session) or validate(state)!=names or proc.poll() is not None or select.select([proc.stdout],[],[],0)[0]:
                        raise ValueError
                    os.write(master,b"y")
                    authorized=True
                    buffer.clear()
        rc=proc.wait()
        tail=re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]", "", buffer.decode(errors="replace")).replace("\r","")
        if authorized:
            # Mole processes the app blocks in the live plan's order.
            return removal_result(current.blocks, dict(zip(names, paths)), rc, tail)
        return "Removal not verified", "No confirmation sent. Check the app list before retrying."
    except (ValueError, OSError, subprocess.SubprocessError):
        return "Review required", "Mole did not return a matching confirmation or final result. Check the app list before retrying."
    finally:
        if proc:
            stop_process(proc)
        os.close(master)
        if slave>=0:
            os.close(slave)
        path.unlink(missing_ok=True)
        reply.unlink(missing_ok=True)
