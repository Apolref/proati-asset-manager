"""Unit tests for dynamic hardware health alert calculation (RN-02)."""

from __future__ import annotations

from proati.models.enums import EquipmentStatus
from proati.models.equipment import Equipment
from proati.services.equipment_service import compute_health_alerts


def _make_equipment(**kwargs) -> Equipment:
    defaults = {
        "asset_tag": "NB-01",
        "equipment_type": "Notebook",
        "status": EquipmentStatus.PERFECT,
        "disk_total_gb": 200.0,
        "disk_free_gb": 100.0,
        "battery_percent": 80.0,
        "battery_plugged": False,
        "network_ok": True,
    }
    defaults.update(kwargs)
    return Equipment(**defaults)


def test_no_alerts_when_healthy() -> None:
    eq = _make_equipment()
    assert compute_health_alerts(eq) == []


def test_low_disk_space_alert() -> None:
    eq = _make_equipment(disk_total_gb=200.0, disk_free_gb=20.0)  # 10% < 15%
    assert compute_health_alerts(eq) == ["LOW_DISK_SPACE"]


def test_low_battery_unplugged_triggers_alert_but_plugged_does_not() -> None:
    unplugged = _make_equipment(battery_percent=15.0, battery_plugged=False)
    plugged = _make_equipment(battery_percent=15.0, battery_plugged=True)

    assert compute_health_alerts(unplugged) == ["LOW_BATTERY"]
    assert compute_health_alerts(plugged) == []


def test_multiple_alerts_combined() -> None:
    eq = _make_equipment(
        disk_total_gb=100.0,
        disk_free_gb=5.0,
        battery_percent=10.0,
        battery_plugged=False,
        network_ok=False,
    )
    assert compute_health_alerts(eq) == [
        "LOW_DISK_SPACE",
        "LOW_BATTERY",
        "NETWORK_UNAVAILABLE",
    ]
