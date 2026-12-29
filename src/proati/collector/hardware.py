"""Local hardware and system telemetry collector (Linux & Windows)."""

from __future__ import annotations

import os
import platform
import socket
from typing import Any

import psutil

from proati.models.enums import normalize_asset_tag, normalize_equipment_type


def _round_gb(num_bytes: int) -> float:
    return round(num_bytes / (1024**3), 2)


def _detect_cpu_model() -> str:
    cpu = platform.processor().strip()
    if cpu:
        return cpu[:160]
    machine = platform.machine().strip()
    return machine[:160] if machine else "Unknown CPU"


def _detect_os_name() -> str:
    system = platform.system().strip()
    release = platform.release().strip()
    full = f"{system} {release}".strip()
    return full[:120] if full else "Unknown OS"


def _detect_battery() -> tuple[float | None, bool | None]:
    try:
        battery = psutil.sensors_battery()
    except (NotImplementedError, AttributeError, OSError):
        return None, None
    if battery is None:
        return None, None
    percent = round(float(battery.percent), 1) if battery.percent is not None else None
    plugged = bool(battery.power_plugged) if battery.power_plugged is not None else None
    return percent, plugged


def _detect_network(timeout: float = 1.5) -> tuple[bool, str | None]:
    """Check network reachability quickly without hanging offline machines."""
    try:
        with socket.create_connection(("1.1.1.1", 53), timeout=timeout) as sock:
            ip_address = sock.getsockname()[0]
            return True, ip_address
    except OSError:
        pass

    # Fallback: check if any non-loopback interface is up and has an IPv4 address
    try:
        stats = psutil.net_if_stats()
        addrs = psutil.net_if_addrs()
        for iface, st in stats.items():
            if not st.isup or iface.lower().startswith("lo"):
                continue
            for addr in addrs.get(iface, []):
                if addr.family == socket.AF_INET and not addr.address.startswith("127."):
                    return True, addr.address
    except OSError:
        pass

    return False, None


def collect_system_metrics(
    asset_tag: str,
    equipment_type: str = "Notebook",
) -> dict[str, Any]:
    """Collect local hardware, OS, battery, disk, and network diagnostics."""
    clean_tag = normalize_asset_tag(asset_tag)
    clean_type = normalize_equipment_type(equipment_type)

    mem = psutil.virtual_memory()
    root_path = os.path.abspath(os.sep)
    disk = psutil.disk_usage(root_path)
    battery_percent, battery_plugged = _detect_battery()
    network_ok, ip_address = _detect_network()

    return {
        "asset_tag": clean_tag,
        "equipment_type": clean_type,
        "hostname": socket.gethostname()[:120],
        "os_name": _detect_os_name(),
        "cpu_model": _detect_cpu_model(),
        "cpu_cores": psutil.cpu_count(logical=True),
        "ram_total_gb": _round_gb(mem.total),
        "disk_total_gb": _round_gb(disk.total),
        "disk_free_gb": _round_gb(disk.free),
        "battery_percent": battery_percent,
        "battery_plugged": battery_plugged,
        "network_ok": network_ok,
        "ip_address": ip_address,
    }
