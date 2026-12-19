#!/usr/bin/env python3
"""Read Mole's existing macOS collectors for the Alfred UI dashboard."""

import json
import os
import time
import re
import plistlib
import subprocess
from datetime import datetime
from itertools import islice
from pathlib import Path
import sys

# The same collectors also back the classic Script Filter.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import dashboard_actions
import appearance
import menu
import reports


def meter(ids, name, value, amount=None):
    ids[name + "Value"] = {"text": value}
    ids[name + "Bar"] = {
        "hidden": amount is None,
        "progress": max(0.0, min(1.0, amount)) if amount is not None else 0.0,
    }


def cpu_metrics(sample):
    ids = {}
    online = bool(sample["per_core"])
    usage = sample["usage"]
    meter(ids, "cpuTotal", menu.pct(usage) if online else "—", usage / 100 if online else None)
    contributions = menu.cpu_status.core_contributions(sample)
    for name, amount in zip(("cpuPerf", "cpuEff"), contributions or (None, None)):
        meter(ids, name, menu.pct(amount) if amount is not None else "—", amount / 100 if amount is not None else None)
    try:
        load = " / ".join(f"{n:.2f}" for n in os.getloadavg())
    except OSError:
        load = "—"
    at = menu.cpu_status.sample_time(sample) if online else ""
    ids["cpuLoadValue"] = {"text": load + "   ·   1 / 5 / 15 min"}
    ids["cpuSample"] = {"text": f"1 s avg · {at}" if at else "Sample unavailable"}
    return ids


def memory_metrics(memory):
    ids = {}
    total = memory["total"]
    for name, amount in (("memoryUsed", memory["used"]), ("memoryFree", memory["available"])):
        if total:
            ratio = amount / total
            meter(ids, name, f"{menu.pct(ratio * 100)} · {menu.short_bytes(amount)}", ratio)
        else:
            meter(ids, name, "—")
    swap_total = memory["swap_total"]
    swap_used = memory["swap_used"]
    if swap_total:
        ratio = swap_used / swap_total
        meter(ids, "memorySwap", f"{menu.pct(ratio * 100)} · {menu.short_bytes(swap_used)} / {menu.short_bytes(swap_total)}", ratio)
    else:
        meter(ids, "memorySwap", "—")
    ids["memoryTotalValue"] = {"text": menu.short_bytes(total) if total else "—"}
    return ids


def disk_images():
    try:
        raw = subprocess.check_output(["/usr/bin/hdiutil", "info", "-plist"], timeout=2, stderr=subprocess.DEVNULL)
        return {entity.get("dev-entry") for image in plistlib.loads(raw).get("images", [])
                for entity in image.get("system-entities", [])}
    except (OSError, ValueError, subprocess.SubprocessError):
        return set()


def storage_metrics(disks, images=()):
    ids = {}
    for name, external in (("storageInternal", False), ("storageExternal", True)):
        # Use Mole's filtered disk inventory. Count shared APFS space once.
        stores = {}
        for disk in disks or []:
            if bool(disk["external"]) != external or not disk["total"]:
                continue
            device = disk["device"]
            if device in images or not re.fullmatch(r"/dev/disk[0-9]+(?:s[0-9]+)*", device):
                continue
            if disk.get("fstype") == "apfs":
                device = device.split("disk")[-1].split("s")[0]
            stores.setdefault(device, disk)
        total = sum(d["total"] for d in stores.values())
        used = sum(d["used"] for d in stores.values())
        if total:
            meter(ids, name, f"{reports.size(used)} used · {reports.size(max(0,total-used))} free", used / total)
            ids[name + "Value"]["tooltip"] = "\n".join(
                f"{d['mount']} · {reports.size(d['total'])}" for d in stores.values())
        else:
            meter(ids, name, "—")
    return ids


def counters():
    try:
        raw = subprocess.check_output(["/usr/sbin/ioreg", "-a", "-r", "-c", "IOBlockStorageDriver", "-d", "1"],
                                      timeout=2, stderr=subprocess.DEVNULL)
        entries = plistlib.loads(raw)
        return time.monotonic(), {d["IORegistryEntryID"]: (d["Statistics"]["Bytes (Read)"],
                                    d["Statistics"]["Bytes (Write)"]) for d in entries if "Statistics" in d}
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        return 0, {}


def rates(before, after):
    elapsed = after[0] - before[0]
    shared = before[1].keys() & after[1].keys()
    if elapsed < 0.05 or not shared:
        return "—"
    read, write = [sum(max(0, after[1][k][n] - before[1][k][n]) for k in shared)
                   / elapsed / 1024**2 for n in (0, 1)]
    return f"R {read:.2f}   ·   W {write:.2f} MB/s"


def hardware(data):
    hw = data.get("hardware") or {}
    gpu = sum(g.get("core_count") or 0 for g in data.get("gpu") or [])
    return "  ·  ".join(filter(None, [hw.get("model"), hw.get("cpu_model"),
                        f"{gpu} GPU cores" if gpu else "", "RAM " + hw["total_ram"] if hw.get("total_ram") else ""]))


def status_metrics():
    before = counters()
    data = json.loads(menu.shell(["mo", "status", "--json"], timeout=10))
    io = rates(before, counters())
    cpu = menu.fast_cpu_status()["cpu"]
    power = menu.power_info()
    usage = power.get("percent")
    draw = (data.get("thermal") or {}).get("system_power")
    nets = data.get("network") or []
    interface = menu.default_network_totals()[0]
    net = next((n for n in nets if n["name"] == interface), None)
    if not net:
        net = max(nets, key=lambda n: n["rx_rate_mbs"] + n["tx_rate_mbs"], default={})
    ids = {
        **cpu_metrics(cpu), **memory_metrics(data["memory"]), **storage_metrics(data["disks"], disk_images()),
        "hardware": {"text": hardware(data) or "macOS"},
        "updated": {"text": f"Updated {datetime.now():%H:%M:%S}   ·   Auto 5 s"},
        "storageIOValue": {"text": io},
        "powerDrawValue": {"text": f"{draw:.1f} W" if draw and draw > 0 else "—"},
        "powerSourceValue": {"text": power["source"]},
        "powerBatteryValue": {"text": f"{usage}%" if power["installed"] and usage is not None else "—"},
        "powerStateValue": {"text": power["state"].capitalize() if power["installed"] else "No battery"},
        "networkDownValue": {"text": f"{net['rx_rate_mbs']:.2f} MB/s" if net else "Unavailable"},
        "networkUpValue": {"text": f"{net['tx_rate_mbs']:.2f} MB/s" if net else "Unavailable"},
        "networkInterfaceValue": {"text": "  ·  ".join(filter(None, [net.get("name"),net.get("ip")])) or "Offline"},
        "networkTunnelValue": {"text": (data.get("proxy") or {}).get("type") or "Off"},
    }
    processes = data.get("top_processes") or []
    gpu = (data.get("gpu") or [{}])[0]
    gpu_usage = gpu.get("usage")
    ids["gpuValue"] = {"text": menu.pct(gpu_usage) if isinstance(gpu_usage,(int,float)) and gpu_usage>=0 else "Not reported"}
    ids["healthValue"] = {"text": str(data.get("health_score","—")) + "  ·  " + str(data.get("health_score_msg") or "")}
    ids["pressureValue"] = {"text": str(data["memory"].get("pressure") or "—").capitalize()}
    ids["uptimeValue"] = {"text": str(data.get("uptime") or "—")}
    for i in range(1,6):
        proc = processes[i-1] if i<=len(processes) else None
        fields = (proc["name"],str(proc["pid"]),menu.short_bytes(proc["memory_bytes"]),f"{proc['cpu']:.1f}%") if proc else ("",)*4
        for key,value in zip(("procName","pid","ram","pct"),fields):
            ids[key+str(i)]={"text":value}
    return ids


def dashboard(first):
    ids = {"refresh": {"enabled": True}, "statusPanel": {"hidden": False},
           "statusFooter": {"hidden": False}}
    try:
        ids.update(status_metrics())
    except (OSError, ValueError, TypeError, KeyError):
        ids["updated"] = {"text": "Refresh failed · Check mo status --json"}
        ids["hardware"] = {"text": "Waiting for Mole · Last values may be stale"}
    result = {"update": {"ids": ids, "relayout": first}}
    return result


def main(args):
    try:
        if args[0] == "menu":
            action = appearance.menu_action(args, "moleDashboardWindow", ["themeMenu"])
        elif args[0] in ("theme", "appearance"):
            action = appearance.action(*args)
        elif args in (["terminal"], ["analyze"]):
            action = {"open": {"type": "url", "src": dashboard_actions.ticket_url(args[0])}}
        else:
            action = dashboard(args != ["tick"])
    except Exception as exc:
        print(type(exc).__name__, file=sys.stderr)
        action = {"update": {"ids": {"hardware": {"text": "Action failed. Reopen this window to retry."}}}}
    print(json.dumps(action, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1:])
