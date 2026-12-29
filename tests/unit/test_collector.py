"""Unit tests for local hardware collector and CLI."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import httpx
import pytest

from proati.collector.cli import main as cli_main
from proati.collector.hardware import collect_system_metrics


def _mock_mem_and_disk():
    mem = SimpleNamespace(total=8 * 1024**3)
    disk = SimpleNamespace(total=256 * 1024**3, free=64 * 1024**3)
    return mem, disk


def test_collect_system_metrics_with_battery() -> None:
    mem, disk = _mock_mem_and_disk()
    battery = SimpleNamespace(percent=78.45, power_plugged=False)

    with (
        patch("proati.collector.hardware.psutil.virtual_memory", return_value=mem),
        patch("proati.collector.hardware.psutil.disk_usage", return_value=disk),
        patch("proati.collector.hardware.psutil.cpu_count", return_value=8),
        patch("proati.collector.hardware.psutil.sensors_battery", return_value=battery),
        patch("proati.collector.hardware._detect_network", return_value=(True, "192.168.0.15")),
        patch("proati.collector.hardware.socket.gethostname", return_value="LAB-NOTE-17T"),
    ):
        data = collect_system_metrics(asset_tag=" 17t ", equipment_type="Note")

    assert data["asset_tag"] == "17T"
    assert data["equipment_type"] == "Notebook"
    assert data["hostname"] == "LAB-NOTE-17T"
    assert data["cpu_cores"] == 8
    assert data["ram_total_gb"] == 8.0
    assert data["disk_total_gb"] == 256.0
    assert data["disk_free_gb"] == 64.0
    assert data["battery_percent"] == 78.5
    assert data["battery_plugged"] is False
    assert data["network_ok"] is True
    assert data["ip_address"] == "192.168.0.15"


def test_collect_system_metrics_desktop_without_battery_and_offline() -> None:
    mem, disk = _mock_mem_and_disk()

    with (
        patch("proati.collector.hardware.psutil.virtual_memory", return_value=mem),
        patch("proati.collector.hardware.psutil.disk_usage", return_value=disk),
        patch("proati.collector.hardware.psutil.cpu_count", return_value=4),
        patch("proati.collector.hardware.psutil.sensors_battery", return_value=None),
        patch("proati.collector.hardware.socket.create_connection", side_effect=OSError("offline")),
        patch("proati.collector.hardware.psutil.net_if_stats", return_value={}),
        patch("proati.collector.hardware.psutil.net_if_addrs", return_value={}),
    ):
        data = collect_system_metrics(asset_tag="dsk-01", equipment_type="Desktop")

    assert data["asset_tag"] == "DSK-01"
    assert data["equipment_type"] == "Desktop"
    assert data["battery_percent"] is None
    assert data["battery_plugged"] is None
    assert data["network_ok"] is False
    assert data["ip_address"] is None


def test_cli_outputs_json_to_file(tmp_path: Path) -> None:
    out_file = tmp_path / "diag.json"
    sample = {
        "asset_tag": "NB-01",
        "equipment_type": "Notebook",
        "hostname": "NOTE-01",
        "network_ok": True,
    }
    with patch("proati.collector.cli.collect_system_metrics", return_value=sample):
        code = cli_main(["--asset-tag", "nb-01", "--output", str(out_file)])

    assert code == 0
    saved = json.loads(out_file.read_text(encoding="utf-8"))
    assert saved["asset_tag"] == "NB-01"


def test_cli_sends_to_api_and_prints_alerts(capsys: pytest.CaptureFixture[str]) -> None:
    sample = {"asset_tag": "17T", "equipment_type": "Notebook", "network_ok": False}
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"asset_tag": "17T", "health_alerts": ["NETWORK_UNAVAILABLE"]}
    mock_resp.raise_for_status.return_value = None

    with (
        patch("proati.collector.cli.collect_system_metrics", return_value=sample),
        patch("proati.collector.cli.httpx.post", return_value=mock_resp) as post_mock,
    ):
        code = cli_main(["--asset-tag", "17T", "--api-url", "http://localhost:8000"])

    assert code == 0
    post_mock.assert_called_once_with(
        "http://localhost:8000/api/v1/equipments/collect",
        json=sample,
        timeout=10.0,
    )
    stdout = capsys.readouterr().out
    assert "NETWORK_UNAVAILABLE" in stdout


def test_cli_returns_nonzero_on_http_error(capsys: pytest.CaptureFixture[str]) -> None:
    sample = {"asset_tag": "17T", "equipment_type": "Notebook"}
    with (
        patch("proati.collector.cli.collect_system_metrics", return_value=sample),
        patch(
            "proati.collector.cli.httpx.post",
            side_effect=httpx.ConnectError("connection refused"),
        ),
    ):
        code = cli_main(["--asset-tag", "17T", "--api-url", "http://localhost:9999"])

    assert code == 1
    assert "Falha ao enviar" in capsys.readouterr().err
