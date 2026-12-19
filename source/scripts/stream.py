"""Expose actual Mole section names and elapsed time to Alfred pulse."""
import fcntl
import os
from pathlib import Path
import re
import subprocess
import time
import menu

ANSI = re.compile(r"\x1b\[[0-9;?]*[a-zA-Z]")
SECTIONS = ("User essentials","App caches","Browsers","System","Cloud & Office","Developer tools",
            "Apps & utilities","Virtualization","Application Support","App leftovers","Large files",
            "Device backups & firmware","Time Machine","Project artifacts","External volume")


def file(job):
    if not re.fullmatch("[0-9a-f]{32}",job):
        raise ValueError
    folder = menu.cpu_status.workflow_cache() / "clean-progress"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    return folder / job


def run(job, dry=True):
    if dry is not True:
        raise ValueError
    dest = file(job)
    with (dest.parent / "guard").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for old in dest.parent.iterdir():
            if old.name!="guard" and time.time()-old.stat().st_mtime>1800:
                old.unlink(missing_ok=True)
        env = {k:v for k,v in os.environ.items() if not k.startswith("MOLE_")}
        env.update(PATH=menu.PATH_STRING,NO_COLOR="1")
        args = ["mo","clean","--dry-run"]
        env["MOLE_DRY_RUN"]="1"
        try:
            with os.fdopen(os.open(dest,os.O_WRONLY|os.O_CREAT|os.O_TRUNC|os.O_NOFOLLOW,0o600),"w") as f:
                print(time.time(),file=f,flush=True)
                result=subprocess.run(args,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,
                                      env=env,timeout=600)
            return result.returncode, ANSI.sub("",dest.read_text(errors="replace").partition("\n")[2])
        finally:
            dest.unlink(missing_ok=True)


def progress(job):
    try:
        raw=file(job).read_text(errors="replace")
        start,_,log=raw.partition("\n")
        elapsed=int(time.time()-float(start))
        lines=ANSI.sub("",log).splitlines()
        if len(lines)==2 and lines[0].startswith('Extra scan · '):
            return {'update':{'ids':{'cleanWaitTitle':{'text':lines[0]+f'   ·   {elapsed} s'},
                                     'cleanWaitDetail':{'text':lines[1]}}}}
        stages=[s for line in lines for s in SECTIONS if line.strip().endswith(" "+s) or line.strip()==s]
        stage=stages[-1] if stages else "Preparing scan"
        recent=next((x.strip() for x in reversed(lines) if len(x.strip())>2 and stage not in x and "sudo" not in x),"")
        text=f"{stage}   ·   {elapsed} s   ·   {len(stages)} sections started"
        return {"update":{"ids":{"cleanWaitTitle":{"text":text},
                                 "cleanWaitDetail":{"text":recent or "Collecting file sizes…"}}}}
    except (ValueError,OSError):
        return {}


def exclusions(log):
    result=[]
    current=""
    for line in log.splitlines():
        line=line.strip()
        if not line:
            continue
        if any(line.endswith(" "+s) or line==s for s in SECTIONS):
            current=line.lstrip("→➤➜◎▸ ")
        if re.search(r"skipp|protect|whitelist:|deferred|need sudo|nothing to clean|limited access|time limit|permission denied",line,re.I):
            result.append((current+" · " if current else "") + line)
    return list(dict.fromkeys(result))
