#!/usr/bin/env python3
"""In-place tab changes and the single shared pulse for the console."""
import sys, json, secrets
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"scripts"))
import appearance

TABS={"clean":"Clean","uninstall":"Uninstall","optimize":"Optimize","analyze":"Analyze","status":"System status"}


def main(op,*values):
    if op=="menu":
        return appearance.menu_action([op,*values],"moleDashboardWindow",["themeMenu","sizeMenu"])
    if op in ("theme","appearance"):
        return appearance.action(op,*values)
    if op=="tick":
        tab,watch,session,job=values
        if tab=="status":
            import dashboard
            return dashboard.dashboard(False)
        if tab=="uninstall":
            import uninstall
            return uninstall.main([watch,session])
        if tab=="clean":
            import stream
            return stream.progress(job)
        return {}
    raw,apps,disk=values
    target=Path(raw) if raw.startswith("/") else None
    tab="analyze" if target else (raw if raw in TABS else "status")
    need=(tab=="uninstall" and not apps) or (tab=="analyze" and not disk)
    if op=="switch":
        ids={"sectionTitle":{"text":"Clean & Purge" if tab=="clean" else TABS[tab]},"refresh":{"hidden":tab!="status"},
             "navBar":{"hidden":False}}
        for key in TABS:
            active=key==tab
            ids[key+"Page"]={"hidden":not active}
            ids["bg"+key]={"background":"#4E94DB4D" if active else None,
                           "border":{"width":1 if active else 0,"colour":"controlAccentColor"}}
            ids["nav"+key]={"text":("●  " if active else "")+("Status" if key=="status" else TABS[key]),
                            "font":{"size":13,"weight":"semibold" if active else "regular"},"enabled":not need}
        ids["dashboardRoot"]={"focus":True}
        if tab=="uninstall" and need:
            ids.update(scanClock={"hidden":False},scanTitle={"text":"Reading applications"},
                       scanDetail={"text":"Checking versions, install dates and last use…"})
        if tab=="analyze" and need:
            ids.update(mapWait={"hidden":False},mapMain={"hidden":True},
                       mapWaitTitle={"text":"Mapping your folders" if target else "Scanning the startup disk"},
                       mapWaitDetail={"text":str(target or "/")})
        variables={"tab":tab}
        if tab=="clean":
            variables["job"]=secrets.token_hex(16)
        return {"variables":variables,"update":{"ids":ids,"relayout":True},
                "pulse":{"interval":5 if tab=="status" else 0}}
    if op=="load":
        if tab=="status":
            import dashboard
            return dashboard.dashboard(True)
        if need:
            if tab=="uninstall":
                import apps as inventory
                result=inventory.dispatch([])
            else:
                import analyze
                if target and not target.exists():
                    raise ValueError
                folder=target.parent if target and not target.is_dir() else target
                result=analyze.scan(str(folder or "/"),str(target or ""))
                result["update"]["ids"].update(mapWait={"hidden":True},mapMain={"hidden":False})
            result["update"]["ids"].update({"nav"+k:{"enabled":True} for k in TABS})
            return result
    return {}


if __name__=="__main__":
    try:
        out=main(*sys.argv[1:])
    except Exception as error:
        print(type(error).__name__,file=sys.stderr)
        ids={"nav"+k:{"enabled":True} for k in TABS}
        if sys.argv[1]=="load":
            ids.update(scanTitle={"text":"Could not load apps. Retry the tab."},mapWait={"hidden":True},
                       mapMain={"hidden":False},mapInfo={"text":"Could not read the folder. Refresh to show mounted volumes."})
        out={"update":{"ids":ids,"relayout":True}}
    print(json.dumps(out,ensure_ascii=False))
