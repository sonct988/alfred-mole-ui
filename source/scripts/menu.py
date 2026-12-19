#!/usr/bin/env python3
import ctypes
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys
import time

sys.dont_write_bytecode = True
import cpu_status


TERMINAL_ICON = {"type": "fileicon", "path": "/System/Applications/Utilities/Terminal.app"}
ACTIVITY_ICON = {"type": "fileicon", "path": "/System/Applications/Utilities/Activity Monitor.app"}
FINDER_ICON = {"type": "fileicon", "path": "/System/Library/CoreServices/Finder.app"}
TEXTEDIT_ICON = {"type": "fileicon", "path": "/System/Applications/TextEdit.app"}
PREFS_ICON = {"type": "fileicon", "path": "/System/Applications/System Settings.app"}
PATH_STRING = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/sbin:/usr/sbin"


def icon(name):
    return {"path": f"icons/{name}.png"}


CPU_ICON = icon("status-cpu")
RAM_ICON = icon("status-ram")
DISK_ICON = icon("status-disk")
NETWORK_ICON = icon("status-network")
POWER_ICON = icon("status-power")


def shell(cmd, timeout=6, env_extra=None):
    env = os.environ.copy()
    env["PATH"] = PATH_STRING
    if env_extra:
        env.update(env_extra)
    try:
        return subprocess.check_output(cmd, stderr=subprocess.DEVNULL, timeout=timeout, env=env).decode("utf-8", "replace")
    except Exception:
        return ""


def item(uid, title, subtitle="", module="", action="", arg="", valid=True, autocomplete=None, icon=None, mods=None):
    out = {
        "uid": uid,
        "title": title,
        "subtitle": subtitle,
        "valid": bool(valid),
        "arg": arg,
        "variables": {
            "module": module,
            "action": action,
        },
    }
    if autocomplete is not None:
        out["autocomplete"] = autocomplete
    if icon is not None:
        out["icon"] = icon
    if mods:
        out["mods"] = mods
    return out


def mod(module, action, subtitle, arg="", valid=True, autocomplete=None):
    out = {
        "valid": bool(valid),
        "arg": arg,
        "subtitle": subtitle,
        "variables": {
            "module": module,
            "action": action,
        },
    }
    if autocomplete is not None:
        out["autocomplete"] = autocomplete
    return out


def emit(items, rerun=False):
    if not items:
        items = [item("none", "No matching Mole action", "Try status, analyze, clean, optimize, uninstall, history, config", valid=False, icon=icon("diag-run"))]
    result = {"items": items}
    if rerun:
        result["rerun"] = 1
        result["skipknowledge"] = True
    print(json.dumps(result, ensure_ascii=False))


def matches(query, rows):
    q = query.strip().lower()
    if not q:
        return rows
    words = q.split()
    filtered = []
    for row in rows:
        text = " ".join([
            str(row.get("title", "")),
            str(row.get("subtitle", "")),
            str(row.get("autocomplete", "")),
        ]).lower()
        if all(word in text for word in words):
            filtered.append(row)
    return filtered


def workflow_keyword():
    return os.environ.get("keyword") or "mo"


def updates_enabled():
    value = os.environ.get("check_updates", "1").strip().lower()
    return value not in {"0", "false", "no", "off"}


def mo_cli_available():
    return bool(shutil.which("mo", path=PATH_STRING))


def mo_version_line():
    out = shell(["mo", "--version"], timeout=1.5)
    for line in out.splitlines():
        line = line.strip()
        if line:
            return line
    return "Mole CLI is installed"


def update_cache_path():
    cache_root = Path(os.environ.get("alfred_workflow_cache") or "/tmp/mole-ui")
    return cache_root / "mole-update-check.json"


def cached_update_available(max_age=21600):
    if not updates_enabled() or not shutil.which("brew", path=PATH_STRING):
        return False

    cache_file = update_cache_path()
    try:
        if cache_file.exists():
            payload = json.loads(cache_file.read_text(encoding="utf-8"))
            if time.time() - float(payload.get("checked_at", 0)) < max_age:
                return bool(payload.get("available"))
    except Exception:
        pass

    out = shell(
        ["brew", "outdated", "--quiet", "mole"],
        timeout=1.5,
        env_extra={
            "HOMEBREW_NO_AUTO_UPDATE": "1",
            "HOMEBREW_NO_ENV_HINTS": "1",
            "HOMEBREW_NO_INSTALL_CLEANUP": "1",
        },
    )
    available = any(line.strip() == "mole" for line in out.splitlines())

    try:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(json.dumps({"checked_at": time.time(), "available": available}), encoding="utf-8")
    except Exception:
        pass

    return available


def mole_cli_notice_items():
    keyword = workflow_keyword()
    if not mo_cli_available():
        return [
            item(
                "mole-install-help",
                "Install Mole CLI",
                "Required before using this workflow: brew install mole",
                "diagnostics",
                "install-help",
                icon=icon("diag-install"),
            )
        ]

    if cached_update_available():
        return [
            item(
                "mole-update-available",
                "Mole CLI Update Available",
                f"{mo_version_line()} | Press Enter to run {keyword} diagnostics -> Update Mole CLI",
                "diagnostics",
                "update",
                icon=icon("diag-update"),
            )
        ]

    return []


def main_menu(query=""):
    keyword = workflow_keyword()
    rows = mole_cli_notice_items() + [
        item("status", "Status", f"Shortcut: {keyword} s | CPU, RAM, disk, network, and power overview", valid=False, autocomplete="status ", icon=icon("module-status")),
        item("analyze", "Analyze", f"Shortcut: {keyword} a | Disk usage and Finder selection", valid=False, autocomplete="analyze ", icon=icon("module-analyze")),
        item("clean", "Clean & Purge", f"{keyword} c or {keyword} purge | Preview caches, Aerial videos and project artifacts", valid=False, autocomplete="clean ", icon=icon("module-clean")),
        item("optimize", "Optimize", f"Shortcut: {keyword} o | Preview and apply maintenance tasks", valid=False, autocomplete="optimize ", icon=icon("module-optimize")),
        item("uninstall", "Uninstall", f"Shortcut: {keyword} u | Preview or remove apps with Mole", valid=False, autocomplete="uninstall ", icon=icon("module-uninstall")),
        item("history", "History", f"Shortcut: {keyword} h | Operations, deletion paths, logs, export", valid=False, autocomplete="history ", icon=icon("module-history")),
        item("config", "Config", f"Shortcut: {keyword} cfg | Whitelists, Clean list, workflow files", valid=False, autocomplete="config ", icon=icon("module-config")),
        item("diagnostics", "Diagnostics", f"Shortcut: {keyword} d | Install, update, PATH, permissions, help", valid=False, autocomplete="diagnostics ", icon=icon("module-diagnostics")),
    ]
    return matches(query, rows)


def dashboard_entry(module, title, alias, description):
    return item(f"{module}-window", f"Open {title} Dashboard",
                f"Shortcut: {workflow_keyword()} {alias} | {description}",
                module, "dashboard", module, icon=icon(f"module-{module}"))


def clean_menu(query=""):
    return matches(query, [dashboard_entry("clean", "Clean & Purge", "c",
                                           "Scan caches, Aerial videos and project artifacts")])


def optimize_menu(query=""):
    return matches(query, [dashboard_entry("optimize", "Optimize", "o",
                                           "Preview and apply maintenance tasks")])


def uninstall_menu(query=""):
    return matches(query, [
        dashboard_entry("uninstall", "Uninstall", "u", "Review apps and their files before removal"),
        item("uninstall-terminal", "Uninstall in Terminal…", "Use for admin prompts or unsupported questions",
             "uninstall", "real", icon=icon("uninstall-real")),
    ])


def analyze_menu(query=""):
    return matches(query, [dashboard_entry("analyze", "Analyze", "a", "Explore disk usage by folder and size")])


def short_bytes(n):
    try:
        n = float(n)
    except Exception:
        return "?"
    if n >= 1024**4:
        return f"{n / 1024**4:.1f}T"
    if n >= 1024**3:
        return f"{n / 1024**3:.1f}G"
    if n >= 1024**2:
        return f"{n / 1024**2:.1f}M"
    return f"{n:.0f}B"


def stats_bytes(n):
    try:
        n = float(n)
    except Exception:
        return "?"
    if n >= 1024**3:
        s = f"{n / 1024**3:.2f}".rstrip("0").rstrip(".")
        return f"{s} GB"
    if n >= 1024**2:
        s = f"{n / 1024**2:.1f}".rstrip("0").rstrip(".")
        return f"{s} MB"
    return f"{n / 1024:.0f} KB"


def pct(n):
    try:
        return f"{float(n):.1f}%"
    except Exception:
        return "?"


def fast_cpu_status():
    return {"cpu": cpu_status.snapshot()}


def fast_memory_status():
    total_text = shell(["sysctl", "-n", "hw.memsize"], timeout=1).strip()
    vm_text = shell(["vm_stat"], timeout=1)
    swap_text = shell(["sysctl", "vm.swapusage"], timeout=1)
    try:
        total = int(total_text)
    except Exception:
        total = 0

    page_match = re.search(r"page size of (\d+) bytes", vm_text)
    page_size = int(page_match.group(1)) if page_match else 4096
    pages = {}
    for key in ("free", "inactive", "speculative"):
        match = re.search(rf"^Pages {key}:\s+(\d+)\.", vm_text, flags=re.M)
        pages[key] = int(match.group(1)) if match else 0
    available = min(total, sum(pages.values()) * page_size) if total else 0
    used = max(0, total - available)

    swap_match = re.search(r"total\s*=\s*([\d.]+)M\s+used\s*=\s*([\d.]+)M", swap_text)
    swap_total = int(float(swap_match.group(1)) * 1024**2) if swap_match else 0
    swap_used = int(float(swap_match.group(2)) * 1024**2) if swap_match else 0
    return {
        "memory": {
            "used": used,
            "total": total,
            "available": available,
            "used_percent": 100 * used / total if total else 0,
            "swap_used": swap_used,
            "swap_total": swap_total,
        }
    }


def fast_disk_status():
    disks = []
    for volume in mounted_volumes(include_names=False):
        disks.append({
            "used": volume["used"],
            "total": volume["total"],
            "external": volume["mount"] != "/",
        })
    return {"disks": disks}


def network_snapshot_path():
    cache_root = Path(os.environ.get("alfred_workflow_cache") or "/tmp/mole-ui")
    return cache_root / "network-rate.json"


def default_network_totals():
    route = shell(["/sbin/route", "-n", "get", "default"], timeout=1)
    interface_match = re.search(r"^\s*interface:\s+(\S+)", route, flags=re.M)
    interface = interface_match.group(1) if interface_match else ""
    if not interface:
        return "", 0, 0

    stats = shell(["/usr/sbin/netstat", "-ibnI", interface], timeout=1)
    for line in stats.splitlines():
        if not line.startswith(interface) or "<Link#" not in line:
            continue
        fields = line.split()
        if len(fields) >= 10:
            try:
                return interface, int(fields[6]), int(fields[9])
            except Exception:
                pass
    return interface, 0, 0


def fast_network_status():
    interface, received, sent = default_network_totals()
    now = time.time()
    down = 0.0
    up = 0.0
    cache_file = network_snapshot_path()
    sampled = False
    try:
        previous = json.loads(cache_file.read_text(encoding="utf-8"))
        elapsed = now - float(previous.get("time") or 0)
        if interface and previous.get("interface") == interface and 0.05 <= elapsed <= 30:
            sampled = True
            down = max(0, received - int(previous.get("received") or 0)) / elapsed / 1024**2
            up = max(0, sent - int(previous.get("sent") or 0)) / elapsed / 1024**2
    except Exception:
        pass

    try:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(json.dumps({
            "time": now,
            "interface": interface,
            "received": received,
            "sent": sent,
        }), encoding="utf-8")
    except Exception:
        pass

    ifconfig = shell(["/sbin/ifconfig"], timeout=1)
    tunnel_active = bool(re.search(r"^utun\d+: flags=.*<[^>]*UP[^>]*>", ifconfig, flags=re.M))
    return {
        "network": [{
            "rx_rate_mbs": down,
            "tx_rate_mbs": up,
            "interface": interface,
            "sampled": sampled,
        }],
        "proxy": {"enabled": tunnel_active, "type": "TUN" if tunnel_active else ""},
    }


def fast_status():
    data = {}
    data.update(fast_cpu_status())
    data.update(fast_memory_status())
    data.update(fast_disk_status())
    data.update(fast_network_status())
    return data


def cpu_line(data):
    cpu = data.get("cpu") or {}
    if not cpu.get("per_core"):
        return "CPU sample unavailable"
    usage = float(cpu["usage"])
    contributions = cpu_status.core_contributions(cpu)
    if contributions:
        p_usage, e_usage = contributions
        return f"CPU Total {usage:.1f}% | P-Core {p_usage:.1f}% | E-Core {e_usage:.1f}%"
    return f"CPU Total {usage:.1f}%"

def ram_line(data):
    mem = data.get("memory") or {}
    return (
        f"RAM Used {pct(mem.get('used_percent') or 0)} | "
        f"{short_bytes(mem.get('used') or 0)} / {short_bytes(mem.get('total') or 0)} | "
        f"Avail {short_bytes(mem.get('available') or 0)} | "
        f"Swap {short_bytes(mem.get('swap_used') or 0)} / {short_bytes(mem.get('swap_total') or 0)}"
    )


def pick_disk(disks, external):
    candidates = [d for d in disks if bool(d.get("external")) == external]
    if not candidates:
        return None
    return sorted(candidates, key=lambda d: int(d.get("total") or 0), reverse=True)[0]


def disk_part(label, d):
    if not d:
        return f"{label} none"
    used = int(d.get("used") or 0)
    total = int(d.get("total") or 0)
    free = max(0, total - used)
    return f"{label} {decimal_bytes(used)} used, {decimal_bytes(free)} free"


def disk_line(data):
    disks = data.get("disks") or []
    return f"Disk {disk_part('INTR', pick_disk(disks, False))} | {disk_part('EXTR', pick_disk(disks, True))}"


def decimal_bytes(n):
    try:
        value = float(n)
    except Exception:
        return "?"

    units = ("B", "KB", "MB", "GB", "TB", "PB")
    unit = units[0]
    for unit in units:
        if abs(value) < 1000 or unit == units[-1]:
            break
        value /= 1000
    formatted = f"{value:.2f}".rstrip("0").rstrip(".")
    return f"{formatted} {unit}"


def volume_name(mount_path):
    if mount_path != "/":
        return os.path.basename(mount_path.rstrip("/")) or mount_path

    details = shell(["diskutil", "info", "-plist", mount_path], timeout=2)
    if details:
        try:
            name = plistlib.loads(details.encode("utf-8")).get("VolumeName")
            if name:
                return str(name)
        except Exception:
            pass
    if mount_path == "/":
        return "Macintosh HD"
    return mount_path


def mounted_volumes(include_names=True):
    out = shell(["df", "-kP"], timeout=5)
    volumes = []
    seen = set()
    for line in out.splitlines()[1:]:
        match = re.match(r"^(\S+)\s+(\d+)\s+\d+\s+(\d+)\s+\d+%\s+(.+)$", line)
        if not match:
            continue

        filesystem, total_kb, available_kb, mount_path = match.groups()
        mount_path = mount_path.strip()
        if mount_path in seen or mount_path.startswith("/System/Volumes/") or mount_path == "/dev":
            continue

        is_visible_volume = (
            mount_path == "/"
            or mount_path.startswith("/Volumes/")
            or (":" in filesystem and mount_path.startswith(f"{Path.home()}/"))
        )
        if not is_visible_volume:
            continue

        total = int(total_kb) * 1024
        free = int(available_kb) * 1024
        if total <= 0:
            continue

        seen.add(mount_path)
        volumes.append({
            "mount": mount_path,
            "name": volume_name(mount_path) if include_names else (os.path.basename(mount_path.rstrip("/")) or "Macintosh HD"),
            "total": total,
            "free": max(0, free),
            "used": max(0, total - free),
            "free_percent": max(0, min(100, int(free * 100 / total))),
        })

    return sorted(volumes, key=lambda volume: (volume["mount"] != "/", volume["name"].casefold()))


def dashboard_item(section):
    title = "Open Status Dashboard"
    subtitle = "Internal and external capacity · Disk I/O" if section == "disk" else "CPU, memory, storage, network, and power"
    return item(f"{section}-dashboard", title, subtitle, "status", "dashboard", section, icon=DISK_ICON if section == "disk" else icon("module-status"))


def disk_view(query=""):
    rows = [
        item(
            "back-status",
            "Back to Status",
            "Return to CPU, RAM, disk, network, and power overview",
            valid=False,
            autocomplete="status ",
            icon=DISK_ICON,
        )
    ]

    if not query.strip():
        rows.insert(0, dashboard_item("disk"))

    volumes = mounted_volumes()
    if not volumes:
        rows.append(item(
            "disk-no-volumes",
            "No visible volumes found",
            "Disk data could not be read with df",
            valid=False,
            icon=DISK_ICON,
        ))

    for volume in volumes:
        mount_path = volume["mount"]
        uid_path = re.sub(r"[^a-z0-9]+", "-", mount_path.casefold()).strip("-") or "root"
        rows.append(item(
            f"disk-volume-{uid_path}",
            f"{volume['name']}: {decimal_bytes(volume['free'])} free",
            (
                f"{volume['free_percent']}% free · {decimal_bytes(volume['used'])} used of "
                f"{decimal_bytes(volume['total'])} · {mount_path} | ⌥ Finder · ⌘ Analyze · ⇧ Full status"
            ),
            "status",
            "disk-browse",
            mount_path,
            icon={"type": "fileicon", "path": mount_path},
            mods={
                "alt": mod("status", "disk-open", "Option: Open this volume in Finder", mount_path),
                "cmd": mod("analyze", "disk", "Command: Open Mole disk analyzer"),
                "shift": mod("status", "open", "Shift: Open full mo status in Terminal"),
            },
        ))

    return matches(query, rows)


def network_line(data):
    nets = data.get("network") or []
    down = sum(float(n.get("rx_rate_mbs") or 0) for n in nets)
    up = sum(float(n.get("tx_rate_mbs") or 0) for n in nets)
    proxy = data.get("proxy") or {}
    proxy_label = proxy.get("type") if proxy.get("enabled") else "off"
    return f"Network down {down:.2f} MB/s | up {up:.2f} MB/s | Proxy {proxy_label}"


def clean_pmset_token(value):
    value = re.sub(r"\s+", " ", str(value or "").strip())
    value = re.sub(r"\s*present:\s*(true|false)\s*$", "", value, flags=re.I)
    return value.strip()


def ioreg_value(text, key):
    match = re.search(rf'"{re.escape(key)}"\s*=\s*("[^"]*"|Yes|No|-?\d+)', text)
    if not match:
        return None
    raw = match.group(1)
    if raw == "Yes":
        return True
    if raw == "No":
        return False
    if raw.startswith('"') and raw.endswith('"'):
        return raw[1:-1]
    try:
        return int(raw)
    except Exception:
        return raw


def power_info():
    pmset = shell(["pmset", "-g", "batt"], timeout=2)
    ioreg = shell(["ioreg", "-rn", "AppleSmartBattery", "-r"], timeout=2)
    first_line = pmset.splitlines()[0].strip() if pmset.splitlines() else ""

    source_match = re.search(r"Now drawing from '([^']+)'", first_line)
    source = source_match.group(1) if source_match else "Unknown"

    battery_line = ""
    for line in pmset.splitlines()[1:]:
        if "%" in line or "InternalBattery" in line:
            battery_line = line.strip()
            break

    installed = ioreg_value(ioreg, "BatteryInstalled")
    if installed is None:
        installed = bool(battery_line and "%" in battery_line)

    external_connected = ioreg_value(ioreg, "ExternalConnected")
    is_charging = ioreg_value(ioreg, "IsCharging")
    fully_charged = ioreg_value(ioreg, "FullyCharged")
    cycle_count = ioreg_value(ioreg, "CycleCount")
    current_capacity = ioreg_value(ioreg, "CurrentCapacity")
    max_capacity = ioreg_value(ioreg, "MaxCapacity")
    design_capacity = ioreg_value(ioreg, "DesignCapacity")

    percent = None
    percent_match = re.search(r"(\d+)%", battery_line)
    if percent_match:
        percent = int(percent_match.group(1))
    elif isinstance(current_capacity, int) and isinstance(max_capacity, int) and max_capacity > 0:
        percent = round(current_capacity * 100 / max_capacity)

    parts = [clean_pmset_token(part) for part in battery_line.split(";")]
    pmset_state = parts[1].lower() if len(parts) > 1 else ""
    time_remaining = parts[2] if len(parts) > 2 else ""

    if not installed:
        state = "AC connected" if source == "AC Power" else "No battery"
    elif pmset_state:
        state = pmset_state
    elif is_charging:
        state = "charging"
    elif fully_charged:
        state = "charged"
    elif external_connected:
        state = "not charging"
    else:
        state = "discharging"

    health_percent = None
    if isinstance(max_capacity, int) and isinstance(design_capacity, int) and design_capacity > 0:
        health_percent = round(max_capacity * 100 / design_capacity)

    return {
        "source": source,
        "installed": bool(installed),
        "percent": percent,
        "state": state,
        "time_remaining": time_remaining,
        "cycle_count": cycle_count,
        "external_connected": external_connected,
        "current_capacity": current_capacity,
        "max_capacity": max_capacity,
        "design_capacity": design_capacity,
        "health_percent": health_percent,
    }


def power_line():
    info = power_info()
    if not info["installed"]:
        return f"Power {info['source']} | Battery not installed"

    fields = [f"Power Battery {info['percent']}%" if info["percent"] is not None else "Power Battery"]
    if info["state"]:
        fields.append(str(info["state"]).title())
    if info["time_remaining"]:
        fields.append(info["time_remaining"])
    if isinstance(info["cycle_count"], int):
        fields.append(f"Cycle {info['cycle_count']}")
    if isinstance(info["health_percent"], int):
        fields.append(f"Health {info['health_percent']}%")
    return " | ".join(fields)


def power_view():
    info = power_info()
    rows = [
        item("back-status", "Back to Status", "Return to status overview", valid=False, autocomplete="status ", icon=POWER_ICON),
        item("power-source", f"Power Source: {info['source']}", "Current macOS power source | ⌘ Full status", valid=False, icon=POWER_ICON, mods={
            "cmd": mod("status", "open", "Command: Open full mo status in Terminal"),
        }),
    ]

    if not info["installed"]:
        rows.append(item("power-battery-none", "Battery: Not Installed", "This Mac is currently running without an internal battery | ⌘ Full status", valid=False, icon=POWER_ICON, mods={
            "cmd": mod("status", "open", "Command: Open full mo status in Terminal"),
        }))
        return rows

    battery_title = f"Battery: {info['percent']}%" if info["percent"] is not None else "Battery"
    battery_bits = []
    if info["state"]:
        battery_bits.append(str(info["state"]).title())
    if info["time_remaining"]:
        battery_bits.append(info["time_remaining"])
    if info["external_connected"] is not None:
        battery_bits.append("Adapter connected" if info["external_connected"] else "Adapter disconnected")
    battery_subtitle = " | ".join(battery_bits) or "Battery details"
    rows.append(item("power-battery", battery_title, f"{battery_subtitle} | ⌘ Full status", valid=False, icon=POWER_ICON, mods={
        "cmd": mod("status", "open", "Command: Open full mo status in Terminal"),
    }))

    if isinstance(info["cycle_count"], int):
        rows.append(item("power-cycle", f"Cycle Count: {info['cycle_count']}", "Battery cycle count reported by macOS | ⌘ Full status", valid=False, icon=POWER_ICON, mods={
            "cmd": mod("status", "open", "Command: Open full mo status in Terminal"),
        }))

    if isinstance(info["health_percent"], int):
        rows.append(item("power-health", f"Battery Health: {info['health_percent']}%", "Based on current maximum capacity versus design capacity | ⌘ Full status", valid=False, icon=POWER_ICON, mods={
            "cmd": mod("status", "open", "Command: Open full mo status in Terminal"),
        }))

    if isinstance(info["current_capacity"], int) and isinstance(info["max_capacity"], int):
        rows.append(item("power-capacity", f"Capacity: {info['current_capacity']} / {info['max_capacity']} mAh", "Current capacity and maximum capacity | ⌘ Full status", valid=False, icon=POWER_ICON, mods={
            "cmd": mod("status", "open", "Command: Open full mo status in Terminal"),
        }))

    return rows


def pid_comm_map():
    global PID_COMM
    if PID_COMM is not None:
        return PID_COMM

    out = shell(["ps", "-axo", "pid=,comm="], timeout=5)
    mapping = {}
    for line in out.splitlines():
        match = re.match(r"\s*(\d+)\s+(.+)$", line)
        if match:
            mapping[int(match.group(1))] = match.group(2).strip()
    PID_COMM = mapping
    return PID_COMM


PID_COMM = None


def load_responsibility_api():
    try:
        lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
        fn = lib.responsibility_get_pid_responsible_for_pid
        fn.argtypes = [ctypes.c_int]
        fn.restype = ctypes.c_int
        return fn
    except Exception:
        return None


RESPONSIBLE_FN = load_responsibility_api()


def responsible_pid(pid):
    if not RESPONSIBLE_FN:
        return pid
    try:
        r = int(RESPONSIBLE_FN(int(pid)))
        if r > 0:
            return r
    except Exception:
        pass
    return pid


def display_name(command):
    command = (command or "").strip()
    base = os.path.basename(command)
    match = re.search(r"/([^/]+)\.app/Contents/MacOS/", command)
    if match:
        return match.group(1)
    if base.endswith(".app"):
        return base[:-4]
    return base or command or "Unknown"


def app_name_for_pid(pid, fallback_command):
    command = pid_comm_map().get(responsible_pid(pid)) or fallback_command
    return display_name(command)


def can_terminate_process(pid):
    try:
        pid = int(pid)
        if pid <= 1:
            return False
        os.kill(pid, 0)
        return True
    except Exception:
        return False


def primary_target_pid(target_scores):
    if not target_scores:
        return 0
    return max(target_scores, key=target_scores.get)


def parse_mem_to_bytes(s):
    s = str(s).strip().replace("+", "").replace("-", "")
    match = re.match(r"([\d.]+)\s*([KMGTP]?)", s, re.I)
    if not match:
        return 0
    n = float(match.group(1))
    unit = match.group(2).upper()
    return int(n * {"": 1, "K": 1024, "M": 1024**2, "G": 1024**3, "T": 1024**4, "P": 1024**5}.get(unit, 1))


def cpu_process_rows():
    out = shell(["ps", "-Aceo", "pid=,pcpu=,rss=,comm=", "-r"], timeout=6)
    for line in out.splitlines():
        match = re.match(r"\s*(\d+)\s+([\d.]+)\s+(\d+)\s+(.+)$", line)
        if match:
            pid, cpu, rss, command = match.groups()
            yield int(pid), float(cpu), int(rss) * 1024, command.strip()


def cpu_view(query=""):
    grouped = {}
    for pid, cpu, rss, command in cpu_process_rows():
        target_pid = responsible_pid(pid)
        name = app_name_for_pid(pid, command)
        grouped.setdefault(name, {"cpu": 0.0, "rss": 0, "targets": {}})
        grouped[name]["cpu"] += cpu
        grouped[name]["rss"] += rss
        grouped[name]["targets"][target_pid] = grouped[name]["targets"].get(target_pid, 0.0) + cpu

    rows = [item("back-status", "Back to Status", "Return to status overview", valid=False, autocomplete="status ", icon=ACTIVITY_ICON)]
    sorted_groups = sorted(grouped.items(), key=lambda x: x[1]["cpu"], reverse=True)
    if not query:
        sorted_groups = sorted_groups[:20]
    for name, values in sorted_groups:
        if values["cpu"] >= 0.5 or query:
            target_pid = primary_target_pid(values["targets"])
            can_terminate = can_terminate_process(target_pid)
            target_note = f"PID {target_pid} | Enter Review Termination" if can_terminate else f"PID {target_pid} | Protected"
            rows.append(item(
                f"cpu-{name}",
                f"{name}  {values['cpu']:.1f}% CPU",
                f"{stats_bytes(values['rss'])} RAM | {target_note} | ⌥ Full status",
                "status",
                "process-kill",
                str(target_pid),
                valid=can_terminate,
                icon=CPU_ICON,
                mods={"alt": mod("status", "open", "Option: Open full mo status in Terminal")},
            ))
    filtered = matches(query, rows)
    if query and not filtered:
        return [item(
            "cpu-no-match",
            f"No CPU process matching: {query}",
            "The application may not be running; edit the query to search again",
            valid=False,
            icon=CPU_ICON,
        )]
    return filtered


def ram_view(query=""):
    out = shell(["top", "-l", "1", "-o", "mem", "-stats", "pid,mem,command", "-n", "80"], timeout=8)
    grouped = {}
    for line in out.splitlines():
        match = re.match(r"\s*(\d+)\s+([0-9.]+[KMGTP]?[+-]?)\s+(.+)$", line)
        if not match:
            continue
        pid = int(match.group(1))
        target_pid = responsible_pid(pid)
        name = app_name_for_pid(pid, match.group(3).strip())
        mem_bytes = parse_mem_to_bytes(match.group(2))
        grouped.setdefault(name, {"memory": 0, "targets": {}})
        grouped[name]["memory"] += mem_bytes
        grouped[name]["targets"][target_pid] = grouped[name]["targets"].get(target_pid, 0) + mem_bytes

    rows = [item("back-status", "Back to Status", "Return to status overview", valid=False, autocomplete="status ", icon=ACTIVITY_ICON)]
    sorted_groups = sorted(grouped.items(), key=lambda x: x[1]["memory"], reverse=True)
    if not query:
        sorted_groups = sorted_groups[:20]
    for name, values in sorted_groups:
        if values["memory"] >= 50 * 1024 * 1024 or query:
            target_pid = primary_target_pid(values["targets"])
            can_terminate = can_terminate_process(target_pid)
            target_note = f"PID {target_pid} | Enter Review Termination" if can_terminate else f"PID {target_pid} | Protected"
            rows.append(item(
                f"ram-{name}",
                f"{name}  {stats_bytes(values['memory'])} RAM",
                f"{target_note} | ⌥ Full status",
                "status",
                "process-kill",
                str(target_pid),
                valid=can_terminate,
                icon=RAM_ICON,
                mods={"alt": mod("status", "open", "Option: Open full mo status in Terminal")},
            ))
    filtered = matches(query, rows)
    if query and not filtered:
        return [item(
            "ram-no-match",
            f"No RAM process matching: {query}",
            "The application may not be running; edit the query to search again",
            valid=False,
            icon=RAM_ICON,
        )]
    return filtered


def status_subquery(query, aliases):
    raw = query.strip()
    normalized = raw.lower()
    for alias in aliases:
        if normalized == alias:
            return ""
        if normalized.startswith(f"{alias} "):
            return raw[len(alias):].strip()
    return None


def status_menu(query=""):
    normalized = query.strip().lower()
    cpu_query = status_subquery(query, ("cpu",))
    if cpu_query is not None:
        return cpu_view(cpu_query)
    ram_query = status_subquery(query, ("ram", "mem", "memory"))
    if ram_query is not None:
        return ram_view(ram_query)
    disk_query = status_subquery(query, ("disk", "storage", "volume", "volumes"))
    if disk_query is not None:
        return disk_view(disk_query)
    if normalized.startswith(("power", "battery", "batt")):
        return power_view()

    dashboard = [dashboard_item("status")] if not normalized else []
    data = fast_status()
    if not data:
        return dashboard + [
            item("status-power", power_line(), "Type: mo status power | ⌘ Full status", valid=False, autocomplete="status power ", icon=POWER_ICON, mods={
                "cmd": mod("status", "open", "Command: Open full mo status in Terminal"),
            }),
            item("status-error", "Cannot read fast macOS status", "Press Enter to open mo status in Terminal", "status", "open", icon=icon("module-status")),
            item("diagnostics", "Run Diagnostics", "Check whether mo is installed and visible to Alfred", "diagnostics", "run", icon=icon("diag-run")),
        ]

    cpu_at = cpu_status.sample_time(data["cpu"])
    cpu_subtitle = "Type: mo status cpu | ⌘ Full status"
    if cpu_at and data["cpu"].get("per_core"):
        cpu_subtitle = f"Sample {cpu_at} | {cpu_subtitle}"
    rows = [
        item("status-cpu", cpu_line(data), cpu_subtitle, valid=False, autocomplete="status cpu ", icon=CPU_ICON, mods={
            "cmd": mod("status", "open", "Command: Open full mo status in Terminal"),
        }),
        item("status-ram", ram_line(data), "Type: mo status ram | ⌘ Full status", valid=False, autocomplete="status ram ", icon=RAM_ICON, mods={
            "cmd": mod("status", "open", "Command: Open full mo status in Terminal"),
        }),
        item("status-disk", disk_line(data), "Press Enter for volume details | ⌘ Analyze | ⇧ Full status", valid=False, autocomplete="status disk ", icon=DISK_ICON, mods={
            "cmd": mod("analyze", "disk", "Command: Open Mole disk analyzer"),
            "shift": mod("status", "open", "Shift: Open full mo status in Terminal"),
        }),
        item("status-network", network_line(data), "Press Enter to open full mo status", "status", "open", icon=NETWORK_ICON),
        item("status-power", power_line(), "Type: mo status power | ⌘ Full status", valid=False, autocomplete="status power ", icon=POWER_ICON, mods={
            "cmd": mod("status", "open", "Command: Open full mo status in Terminal"),
        }),
    ]
    return dashboard + matches(query, rows)


def human_kb(kb):
    try:
        n = float(kb) * 1024
    except Exception:
        return "?"
    if n >= 1024**3:
        return f"{n / 1024**3:.1f}GB"
    if n >= 1024**2:
        return f"{n / 1024**2:.1f}MB"
    return f"{n / 1024:.0f}KB"


def history_menu(query=""):
    rows = [
        item("history-open", "Open Mole History", "Show full history in Terminal | ⌘ Operations log | ⌥ Deletions log | ⇧ Export", "history", "open", icon=icon("history-open"), mods={
            "cmd": mod("history", "operations-log", "Command: Open operations.log"),
            "alt": mod("history", "deletions-log", "Option: Open deletions.log"),
            "shift": mod("history", "export-json", "Shift: Export Mole history JSON to Desktop"),
        }),
        item("history-ops-log", "Open Operations Log", "~/Library/Logs/mole/operations.log | ⌘ History", "history", "operations-log", icon=icon("history-operations"), mods={
            "cmd": mod("history", "open", "Command: Open full Mole history"),
        }),
        item("history-del-log", "Open Deletions Log", "~/Library/Logs/mole/deletions.log | ⌘ History", "history", "deletions-log", icon=icon("history-deletions"), mods={
            "cmd": mod("history", "open", "Command: Open full Mole history"),
        }),
        item("history-export", "Export History JSON", "Save full JSON report to Desktop | ⌘ History", "history", "export-json", icon=icon("history-export"), mods={
            "cmd": mod("history", "open", "Command: Open full Mole history"),
        }),
    ]

    out = shell(["mo", "history", "--json", "--limit", "30"], timeout=6)
    try:
        data = json.loads(out)
    except Exception:
        data = {}

    for idx, session in enumerate((data.get("sessions") or [])[:10]):
        command = session.get("command") or "unknown"
        started = session.get("started_at") or "unknown time"
        size = session.get("size") or "0B"
        count = session.get("items") or 0
        actions = session.get("actions") or {}
        title = f"{command}  {size}  {count} items"
        subtitle = f"{started} | removed {actions.get('removed', 0)}, trashed {actions.get('trashed', 0)}, skipped {actions.get('skipped', 0)}, failed {actions.get('failed', 0)}"
        rows.append(item(f"history-session-{idx}", title, f"{subtitle} | ⌘ Operations log | ⌥ Deletions log", "history", "open", icon=icon("history-open"), mods={
            "cmd": mod("history", "operations-log", "Command: Open operations.log"),
            "alt": mod("history", "deletions-log", "Option: Open deletions.log"),
        }))

    for idx, deletion in enumerate((data.get("deletions") or [])[:12]):
        path = deletion.get("path") or ""
        status = deletion.get("status") or "unknown"
        mode = deletion.get("mode") or "delete"
        size = human_kb(deletion.get("size_kb"))
        name = os.path.basename(path) or path or "unknown"
        rows.append(item(f"history-delete-{idx}", f"{status} | {size} | {name}", f"{mode} | {path} | ⌘ History | ⌥ Deletions log", "history", "copy-path", path, icon=icon("history-copy"), mods={
            "cmd": mod("history", "open", "Command: Open full Mole history"),
            "alt": mod("history", "deletions-log", "Option: Open deletions.log"),
        }))

    return matches(query, rows)


def config_menu(query=""):
    rows = [
        item("config-clean-whitelist", "Clean Whitelist", "Manage protected cleanup paths", "config", "clean-whitelist", icon=icon("config-clean-whitelist")),
        item("config-optimize-whitelist", "Optimize Whitelist", "Choose optimization tasks to skip", "config", "optimize-whitelist", icon=icon("config-optimize-whitelist")),
        item("config-open-clean-list", "Open Clean List", "Open ~/.config/mole/clean-list.txt", "config", "open-clean-list", icon=icon("config-clean-list")),
        item("config-open-folder", "Open Mole Config Folder", "Open ~/.config/mole in Finder", "config", "open-folder", icon=icon("config-mole-folder")),
        item("config-open-workflow", "Open Workflow Folder", "Open workflow package | ⌘ Scripts | ⌥ Icons | ⇧ README", "config", "open-workflow-folder", icon=icon("config-workflow-folder"), mods={
            "cmd": mod("config", "open-scripts-folder", "Command: Open editable workflow scripts"),
            "alt": mod("config", "open-icons-folder", "Option: Open editable icon assets"),
            "shift": mod("config", "open-readme", "Shift: Open README and editing notes"),
        }),
        item("config-open-scripts", "Open Scripts Folder", "Open editable workflow scripts | ⌘ Workflow | ⇧ README", "config", "open-scripts-folder", icon=icon("config-scripts"), mods={
            "cmd": mod("config", "open-workflow-folder", "Command: Open workflow package"),
            "shift": mod("config", "open-readme", "Shift: Open README and editing notes"),
        }),
        item("config-open-icons", "Open Icons Folder", "Open editable status icons | ⌘ Workflow | ⇧ README", "config", "open-icons-folder", icon=icon("config-icons"), mods={
            "cmd": mod("config", "open-workflow-folder", "Command: Open workflow package"),
            "shift": mod("config", "open-readme", "Shift: Open README and editing notes"),
        }),
        item("config-open-readme", "Open README", "Open editing notes | ⌘ Workflow | ⌥ Scripts", "config", "open-readme", icon=icon("config-readme"), mods={
            "cmd": mod("config", "open-workflow-folder", "Command: Open workflow package"),
            "alt": mod("config", "open-scripts-folder", "Option: Open editable workflow scripts"),
        }),
    ]
    return matches(query, rows)


def diagnostics_menu(query=""):
    rows = [
        item("diagnostics-run", "Run Diagnostics", "Check mo, PATH, help, and JSON status output | ⌘ Help | ⌥ Update | ⇧ Install", "diagnostics", "run", icon=icon("diag-run"), mods={
            "cmd": mod("diagnostics", "main-help", "Command: Show mo --help"),
            "alt": mod("diagnostics", "update", "Option: Update Mole CLI after confirmation"),
            "shift": mod("diagnostics", "install-help", "Shift: Show Homebrew install instructions"),
        }),
        item("diagnostics-install", "Install Mole CLI Help", "Show Homebrew install instructions | ⌘ Diagnostics", "diagnostics", "install-help", icon=icon("diag-install"), mods={
            "cmd": mod("diagnostics", "run", "Command: Run diagnostics"),
        }),
        item("diagnostics-update", "Update Mole CLI", "Run mo update after confirmation | ⌘ Help | ⇧ Diagnostics", "diagnostics", "update", icon=icon("diag-update"), mods={
            "cmd": mod("diagnostics", "main-help", "Command: Show mo --help"),
            "shift": mod("diagnostics", "run", "Shift: Run diagnostics"),
        }),
        item("diagnostics-clean-debug", "Clean Preview Debug", "Run a read-only preview with debug output in Terminal",
             "diagnostics", "clean-preview-debug", icon=icon("clean-debug")),
        item("diagnostics-optimize-debug", "Optimize Preview Debug", "Run a read-only preview with debug output in Terminal",
             "diagnostics", "optimize-preview-debug", icon=icon("optimize-debug")),
        item("diagnostics-analyze-cache", "Clear Analyze Cache…", "Reset Mole CLI's Analyze cache after confirmation",
             "diagnostics", "clear-analyze-cache", icon=icon("analyze-cache")),
        item("diagnostics-mole-help", "Mole Help", "Show mo --help", "diagnostics", "main-help", icon=icon("diag-main-help")),
        item("diagnostics-status-help", "Status Help", "Show mo status --help", "diagnostics", "status-help", icon=icon("diag-status-help")),
        item("diagnostics-clean-help", "Clean Help", "Show mo clean --help", "diagnostics", "clean-help", icon=icon("diag-clean-help")),
        item("diagnostics-optimize-help", "Optimize Help", "Show mo optimize --help", "diagnostics", "optimize-help", icon=icon("diag-optimize-help")),
        item("diagnostics-analyze-help", "Analyze Help", "Show mo analyze --help", "diagnostics", "analyze-help", icon=icon("diag-analyze-help")),
        item("diagnostics-uninstall-help", "Uninstall Help", "Show mo uninstall --help", "diagnostics", "uninstall-help", icon=icon("diag-uninstall-help")),
    ]
    return matches(query, rows)


ALIASES = {
    "s": "status",
    "stat": "status",
    "status": "status",
    "a": "analyze",
    "ana": "analyze",
    "analyze": "analyze",
    "p": "clean",
    "purge": "clean",
    "c": "clean",
    "cl": "clean",
    "clean": "clean",
    "o": "optimize",
    "opt": "optimize",
    "optimize": "optimize",
    "u": "uninstall",
    "un": "uninstall",
    "uninstall": "uninstall",
    "h": "history",
    "hist": "history",
    "history": "history",
    "cfg": "config",
    "config": "config",
    "d": "diagnostics",
    "diag": "diagnostics",
    "diagnostics": "diagnostics",
    "install": "diagnostics",
    "update": "diagnostics",
    "upgrade": "diagnostics",
    "help": "diagnostics",
}


def route(query):
    rows = route_items(query)
    key = query.strip().lower()
    if ALIASES.get(key) == "status":
        # New IDs keep the live overview independent of previously learned row ordering.
        for row in rows:
            row["uid"] = "live-" + row["uid"]
    elif key in ("clean","c","purge","p","analyze","a","optimize","o","uninstall","u","disk"):
        for row in rows:
            row.pop("uid", None)
    return rows


def route_items(query):
    q = (query or "").strip()
    if not q:
        return main_menu()
    tokens = q.split()
    first = tokens[0].lower()
    if first in {"update", "upgrade"}:
        return [row for row in diagnostics_menu("update") if row["uid"] == "diagnostics-update"]
    if first == "install":
        return [row for row in diagnostics_menu("install") if row["uid"] == "diagnostics-install"]
    if first in {"disk", "storage", "volume", "volumes"}:
        return disk_view(" ".join(tokens[1:]))
    root = ALIASES.get(first)
    rest = " ".join(tokens[1:])
    if root == "status":
        return status_menu(rest)
    if root == "analyze":
        return analyze_menu(rest)
    if root == "clean":
        return clean_menu(rest)
    if root == "optimize":
        return optimize_menu(rest)
    if root == "uninstall":
        rows = uninstall_menu(rest)
        return rows[:1] if first == "u" and not rest else rows
    if root == "history":
        return history_menu(rest)
    if root == "config":
        return config_menu(rest)
    if root == "diagnostics":
        return diagnostics_menu(rest)
    return main_menu(q)


if __name__ == "__main__":
    query = sys.argv[1] if len(sys.argv) > 1 else ""
    emit(route(query), rerun=ALIASES.get(query.strip().lower()) == "status")
