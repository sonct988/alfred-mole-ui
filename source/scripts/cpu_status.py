"""Sample macOS CPU usage once for both Mole status views."""

import ctypes
import fcntl
import json
import os
from pathlib import Path
import plistlib
import subprocess
import tempfile
import time


SAMPLE_SECONDS = 1.0
FRESH_SECONDS = 2.5
WORKFLOW_ID = "com.sonct.alfred.mole-ui"
SAMPLE_NAME = "cpu-snapshot-v2.json"


def _snapshot_ticks(lib, host, task):
    processor_count = ctypes.c_uint()
    info = ctypes.POINTER(ctypes.c_int)()
    info_count = ctypes.c_uint()
    result = lib.host_processor_info(
        host, 2, ctypes.byref(processor_count), ctypes.byref(info), ctypes.byref(info_count)
    )
    if result != 0 or not info:
        return []
    try:
        if not processor_count.value or info_count.value != processor_count.value * 4:
            return []
        values = [info[index] & 0xFFFFFFFF for index in range(info_count.value)]
        return [values[index:index + 4] for index in range(0, len(values), 4)]
    finally:
        lib.vm_deallocate(task, ctypes.cast(info, ctypes.c_void_p), info_count.value * ctypes.sizeof(ctypes.c_int))


def per_core_usage(before, after):
    if not before or len(before) != len(after):
        return []
    usage = []
    for start, end in zip(before, after):
        delta = [(b - a) & 0xFFFFFFFF for a, b in zip(start, end)]
        total = sum(delta)
        usage.append(100 * (total - delta[2]) / total if total else 0.0)
    return usage


def core_types_for_ids(tree, count):
    # XNU returns PROCESSOR_CPU_LOAD_INFO in logical CPU ID order. Match each
    # tuple against the device tree rather than assuming either cluster comes first.
    types = {}
    nodes = list(tree) if isinstance(tree, list) else []
    while nodes:
        node = nodes.pop()
        nodes.extend(node.get("IORegistryEntryChildren", []))
        index = node.get("logical-cpu-id")
        cluster = node.get("cluster-type", "")
        if type(index) is not int or not 0 <= index < count:
            continue
        if isinstance(cluster, bytes):
            cluster = cluster.rstrip(b"\0").decode("ascii", errors="replace")
        if cluster not in ("P", "E") or index in types:
            return []
        types[index] = cluster
    return [types[index] for index in range(count)] if len(types) == count else []


def _read_core_types(count):
    try:
        tree = subprocess.check_output(
            ["/usr/sbin/ioreg", "-a", "-l", "-p", "IODeviceTree", "-r", "-n", "cpus", "-d", "2"],
            timeout=1,
            stderr=subprocess.DEVNULL,
        )
        return core_types_for_ids(plistlib.loads(tree), count)
    except (OSError, subprocess.SubprocessError, plistlib.InvalidFileException):
        return []


def _measure():
    try:
        lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
        lib.mach_host_self.restype = ctypes.c_uint
        lib.host_processor_info.argtypes = (
            ctypes.c_uint, ctypes.c_int, ctypes.POINTER(ctypes.c_uint),
            ctypes.POINTER(ctypes.POINTER(ctypes.c_int)), ctypes.POINTER(ctypes.c_uint),
        )
        lib.vm_deallocate.argtypes = (ctypes.c_uint, ctypes.c_void_p, ctypes.c_size_t)
        lib.mach_port_deallocate.argtypes = (ctypes.c_uint, ctypes.c_uint)
        task = ctypes.c_uint.in_dll(lib, "mach_task_self_").value
        host = lib.mach_host_self()
        try:
            before = _snapshot_ticks(lib, host, task)
            if before:
                time.sleep(SAMPLE_SECONDS)
                usage = per_core_usage(before, _snapshot_ticks(lib, host, task))
            else:
                usage = []
        finally:
            lib.mach_port_deallocate(task, host)
    except (OSError, ValueError, AttributeError):
        usage = []
    sampled_at = time.time()
    return {
        "sampled_at": sampled_at,
        "usage": sum(usage) / len(usage) if usage else 0.0,
        "per_core": usage,
        "core_types": _read_core_types(len(usage)) if usage else [],
    }


def _read_fresh(path):
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        if (
            0 <= time.time() - value["sampled_at"] <= FRESH_SECONDS
            and isinstance(value["per_core"], list)
            and isinstance(value["core_types"], list)
            and isinstance(value["usage"], (int, float))
        ):
            return value
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return None


def _write(path, sample):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(sample, handle)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def workflow_cache():
    cache_dir = os.environ.get("alfred_workflow_cache")
    return Path(cache_dir) if cache_dir else (
        Path.home() / "Library/Caches/com.runningwithcrayons.Alfred/Workflow Data" / WORKFLOW_ID
    )


def snapshot():
    cache = workflow_cache()
    path = cache / SAMPLE_NAME
    cached = _read_fresh(path)
    if cached is not None:
        return cached
    try:
        cache.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (cache / "cpu-snapshot.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            cached = _read_fresh(path)
            if cached is not None:
                return cached
            sample = _measure()
            try:
                _write(path, sample)
            except OSError:
                pass
            return sample
    except OSError:
        return _measure()


def core_contributions(sample):
    usage = sample.get("per_core", [])
    types = sample.get("core_types", [])
    if len(usage) != len(types) or set(types) != {"P", "E"}:
        return None
    total_tenths = round(10 * sum(usage) / len(usage))
    performance_tenths = round(10 * sum(value for value, kind in zip(usage, types) if kind == "P") / len(usage))
    return performance_tenths / 10, (total_tenths - performance_tenths) / 10


def sample_time(sample):
    at = sample.get("sampled_at")
    return time.strftime("%H:%M:%S", time.localtime(at)) if at is not None else ""
