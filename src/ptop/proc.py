import threading
from time import sleep
from typing import Any, Callable, Literal

import psutil

from ptop.table import Align, Side

ATTRS = [
    "pid",
    "name",
    "username",
    "memory_usage",
    "cpu_percent",
    "num_threads",
    "exe",
]

COL_WIDTHS = {
    "pid": 8,
    "name": (6, None),
    "exe": (12, None),
    "username": (4, 8),
    "memory_usage": (None, None),
    "cpu_percent": (None, None),
}

COL_ALIGN: dict[str, Align] = {
    "pid": "right",
    "cpu_percent": "right",
    "memory_percent": "right",
    "memory_usage": "right",
}

COL_TRUNCATE: dict[str, Side] = {"exe": "left"}

ATTRS_MAP: dict[str, str] = {
    "net_connections": "Network",
    "cpu_affinity": "CPU Affinity",
    "cpu_num": "CPU Core",
    "cpu_percent": "CPU%",
    "cwd": "CWD",
    "environ": "Environment",
    "exe": "Command",
    "gids": "Group IDs",
    "io_counters": "I/O",
    "memory_percent": "MEM%",
    "memory_usage": "MemB",
    "name": "Name",
    "num_ctx_switches": "# CTX Switches",
    "num_threads": "#T",
    "open_files": "Open Files",
    "pid": "PID",
    "ppid": "PPID",
    "status": "Status",
    "terminal": "Terminal",
    "uids": "UIDs",
    "username": "User",
}

COL_WIDTHS_DISPLAY = {ATTRS_MAP[k]: v for k, v in COL_WIDTHS.items()}
COL_ALIGN_DISPLAY: dict[str, Align] = {ATTRS_MAP[k]: v for k, v in COL_ALIGN.items()}
COL_TRUNCATE_DISPLAY: dict[str, Side] = {
    ATTRS_MAP[k]: v for k, v in COL_TRUNCATE.items()
}
DERIVED = {"memory_usage": "memory_info"}


def fetch_attrs(keys) -> list[str]:
    needed = {DERIVED.get(k, k) for k in keys}
    return [a for a in needed if a is not None and hasattr(psutil.Process, a)]


NCPU = psutil.cpu_count() or 1


def fmt(key, val):
    if val is None:
        return "-"
    if key == "memory_usage":
        return f"{val.rss / 1024**2:.1f}M"
    if key == "memory_percent":
        return f"{val:.1f}"
    if key == "cpu_percent":
        return f"{val / NCPU:.1f}"
    if key == "environ":
        return f"{len(val)} vars"
    if key in ("open_files", "net_connections"):
        return str(len(val))
    if key == "cpu_affinity":
        return ",".join(map(str, val))
    if key in ("uids", "gids"):
        return str(val.real)
    if key == "num_ctx_switches":
        return str(val.voluntary + val.involuntary)
    if key == "io_counters":
        return f"r{val.read_bytes // 1024**2}M w{val.write_bytes // 1024**2}M"
    if key == "exe":
        return val[-40:]
    return str(val)


def get_table(keys, procs):
    attrs = fetch_attrs(keys)
    shown = [k for k in keys if DERIVED.get(k, k) in attrs]
    headers = [ATTRS_MAP[k] for k in shown]
    rows = [[fmt(k, info.get(DERIVED.get(k, k))) for k in shown] for info in procs]
    return headers, rows


SORT_BY: dict[str, Callable] = {
    "cpu_percent": lambda i: i.get("cpu_percent") or 0,
    "memory_usage": lambda i: i.get("memory_info").rss or 0,
}


class Processes:
    def __init__(self) -> None:
        self.procs: list[dict[str, Any]] | None = None
        self.lock = threading.Lock()
        self._stop = threading.Event()

    def poll(self):
        while True:
            proc_iter = psutil.process_iter(fetch_attrs(ATTRS))

            proclst = []
            for proc in proc_iter:
                proclst.append(proc.info)

            proclst.sort(key=SORT_BY["memory_usage"], reverse=True)
            with self.lock:
                self.procs = proclst
            self._stop.wait(1)

    def get_procs(self):
        with self.lock:
            return self.procs
