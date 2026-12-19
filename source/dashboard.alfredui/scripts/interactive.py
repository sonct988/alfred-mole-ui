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

PROMPT = re.compile(r"(?m)^.*?Remove (\d+) apps?[^\n]*Enter confirm, ESC cancel:\s*\Z")


def channel(session):
    if not re.fullmatch("[0-9a-f]{32}", session):
        raise ValueError
    return menu.cpu_status.workflow_cache() / "uninstall-ui" / (session + ".prompt")


def answer(session, nonce, choice):
    path = channel(session)
    question = json.loads(path.read_text())
    if not nonce or nonce != question["nonce"] or choice not in ("remove", "cancel") or time.time() >= question["until"]:
        raise ValueError
    with path.with_suffix(".answer").open("x") as f:
        json.dump([nonce, choice], f)
    return {"update":{"ids":{"approve":{"enabled":False},"decline":{"enabled":False},
                             "activity":{"text":"Waiting for Mole…"}}}}


def poll(session):
    try:
        q = json.loads(channel(session).read_text())
        if time.time() >= q["until"] or channel(session).with_suffix(".answer").exists():
            return {}
        return {"variables":{"promptID":q["nonce"]},"pulse":{"interval":0},
                "update":{"relayout":True,"ids":{"livePanel":{"hidden":False},"scanClock":{"hidden":True},
                "activity":{"text":"Mole is waiting for your decision · 90 s timeout"},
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


def ask(path, text, process):
    nonce = secrets.token_hex(16)
    until = time.time() + 90
    temp = path.with_suffix(".pending")
    temp.write_text(json.dumps(dict(nonce=nonce,until=until,text=text)))
    os.replace(temp,path)
    reply = path.with_suffix(".answer")
    while time.time() < until and process.poll() is None:
        try:
            code, decision = json.loads(reply.read_text())
            return code == nonce and decision == "remove"
        except (FileNotFoundError, ValueError):
            time.sleep(.15)
    return False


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
    env.update(PATH=menu.PATH_STRING,NO_COLOR="1",TERM="dumb")
    master, slave = pty.openpty()
    proc = None
    authorized = False
    try:
        args = ["mo","uninstall", *state["policy"], *names]
        proc = subprocess.Popen(args, stdin=slave, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                start_new_session=True,env=env)
        os.close(slave)
        slave = -1
        end = time.monotonic()+300
        buffer = bytearray()
        tail = ""
        while time.monotonic()<end:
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
                    if not ask(path,text,proc):
                        os.write(master,b"\x1b")
                        return "Cancelled","No removal confirmed."
                    if validate(state)!=names or proc.poll() is not None or select.select([proc.stdout],[],[],0)[0]:
                        raise ValueError
                    os.write(master,b"y")
                    authorized=True
                    buffer.clear()
            else:
                tail=plain
        rc=proc.wait(timeout=4)
        if authorized and rc==0 and all(not os.path.lexists(p) for p in paths):
            title="Removal complete"
        else:
            title="Removal not verified"
        return title, "\n\n".join(reports.literal(line) for line in tail.splitlines()[-12:] if line.strip()) or "Refresh the app list. Mole did not return a verified result."
    except (ValueError, OSError, subprocess.SubprocessError):
        return "Review required", "Mole did not return a matching confirmation or final result. Check the app list before retrying."
    finally:
        if proc and proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGTERM)
                proc.wait(timeout=3)
            except (OSError,subprocess.TimeoutExpired):
                pass
        os.close(master)
        if slave>=0:
            os.close(slave)
        path.unlink(missing_ok=True)
        reply.unlink(missing_ok=True)
