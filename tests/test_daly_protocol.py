"""Tests for the Daly protocol tables of the homelab fork (no HA needed)."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys

import pytest

# The protocol module is deliberately free of Home Assistant imports, so it is
# loaded directly to keep this test runnable without a Home Assistant install.
_SPEC = importlib.util.spec_from_file_location(
    "daly_protocol",
    Path(__file__).resolve().parent.parent
    / "custom_components"
    / "bms_ble"
    / "daly_protocol.py",
)
assert _SPEC and _SPEC.loader
_protocol = importlib.util.module_from_spec(_SPEC)
sys.modules["daly_protocol"] = _protocol
_SPEC.loader.exec_module(_protocol)

DALY_SETTINGS = _protocol.DALY_SETTINGS
SETTINGS_BLOCKS = _protocol.SETTINGS_BLOCKS
SETTINGS_BY_KEY = _protocol.SETTINGS_BY_KEY
active_faults = _protocol.active_faults
alarm_bytes = _protocol.alarm_bytes
decode_settings = _protocol.decode_settings


def test_alarm_bytes_swap_register_halves() -> None:
    """The D2 registers store the 0x98 bytes with swapped halves."""
    # register 0x3A = alarm bytes b1 (high) / b0 (low), 0x3B = b3 / b2
    code = int.from_bytes(
        bytes((0x12, 0x34, 0x56, 0x78, 0x9A, 0xBC, 0xDE, 0xF0)), "big"
    )
    assert alarm_bytes(code) == bytes((0x34, 0x12, 0x78, 0x56, 0xBC, 0x9A, 0xF0, 0xDE))


def test_active_faults_soc_low() -> None:
    """A real value of a shed battery: SOC low level 1 and 2."""
    faults = active_faults(0xC000000000)
    assert [fault.key for fault in faults] == ["soc_low_l1", "soc_low_l2"]
    assert [fault.severity for fault in faults] == ["warn", "protect"]


def test_active_faults_empty() -> None:
    """No alarm bits set."""
    assert not active_faults(0)
    assert not active_faults(-1)


def test_active_faults_cell_ov() -> None:
    """Alarm byte 0 bit 0 = cell overvoltage L1 -> second int64 byte."""
    assert [f.key for f in active_faults(1 << 48)] == ["cell_ov_l1"]


def test_active_faults_unknown_bits_are_ignored() -> None:
    """Bits without a definition must not raise."""
    # 0x98 byte 3 bit 4 and byte 7 bit 5 are not assigned by the vendor spec
    assert [f.key for f in active_faults(0x10 << 40)] == []
    assert [f.key for f in active_faults(0x20 << 8)] == []


@pytest.mark.parametrize(
    ("key", "raw", "native"),
    [
        ("cell_overvoltage_l1", 3650, 3.65),
        ("pack_overvoltage_l1", 560, 56.0),
        ("charge_over_current_l1", 30100, 10.0),
        ("charge_over_temperature_l1", 85, 45.0),
        ("rated_capacity", 2800, 280.0),
        ("soc", 55, 5.5),
    ],
)
def test_setting_scaling(key: str, raw: int, native: float) -> None:
    """Raw register values decode into native units and back."""
    setting = SETTINGS_BY_KEY[key]
    assert setting.to_native(raw) == pytest.approx(native)
    assert setting.to_raw(native) == raw


def test_setting_table_is_consistent() -> None:
    """Keys and registers are unique and inside the read blocks."""
    keys = [setting.key for setting in DALY_SETTINGS]
    assert len(keys) == len(set(keys))
    assert len({setting.reg for setting in DALY_SETTINGS}) == len(keys)
    for setting in DALY_SETTINGS:
        assert any(
            start <= setting.reg < start + count for start, count in SETTINGS_BLOCKS
        ), setting.key
        assert setting.minimum <= setting.maximum


def test_decode_settings_skips_out_of_range() -> None:
    """Registers with sentinel values do not produce entities."""
    settings = decode_settings({0x8B: 3650, 0x8C: 0xFFFF, 0x80: 2800})
    assert settings["cell_overvoltage_l1"] == 3.65
    assert "cell_overvoltage_l2" not in settings
    assert settings["rated_capacity"] == 280.0
