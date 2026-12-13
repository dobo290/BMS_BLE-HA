"""Daly smart BMS protocol tables for the homelab fork.

The register and bit definitions in this module are not guessed: they come
from the decompiled DALY smartphone applications, as documented in
``fl4p/batmon-ha`` ``doc/dev/DALY_PROTOCOL.md`` (DALY_PROTOCOL.md, 2026-11-23,
SMART BMS 4.0.52 and SMART BMS Pro V3.4.0).  Only the "D2" (Modbus) variant
used by the ``DL-...``/``JHB-...`` BLE modules is covered.

This module does not import Home Assistant or aiobmsble, so it can be unit
tested without the integration installed.

All values are kept in the units Home Assistant displays.  The raw Modbus
register value is computed with the scale/offset of each definition:

    native = (raw - offset) * scale      raw = round(native / scale) + offset
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Literal

# --------------------------------------------------------------------------- #
# Fault / alarm bits                                                          #
# --------------------------------------------------------------------------- #

FaultSeverity = Literal["info", "warn", "protect", "fault"]

#: ``0x98`` alarm byte -> bit -> description, ``0x98`` bytes 0..7.
_FAULT_BITS: Final[tuple[tuple[int, int, str, FaultSeverity, str, str], ...]] = (
    # byte 0 - cell / pack voltage
    (0, 0, "cell_ov_l1", "warn", "Zell-Überspannung Stufe 1", "Cell overvoltage L1"),
    (0, 1, "cell_ov_l2", "protect", "Zell-Überspannung Stufe 2", "Cell overvoltage L2"),
    (0, 2, "cell_uv_l1", "warn", "Zell-Unterspannung Stufe 1", "Cell undervoltage L1"),
    (
        0,
        3,
        "cell_uv_l2",
        "protect",
        "Zell-Unterspannung Stufe 2",
        "Cell undervoltage L2",
    ),
    (0, 4, "pack_ov_l1", "warn", "Pack-Überspannung Stufe 1", "Pack overvoltage L1"),
    (0, 5, "pack_ov_l2", "protect", "Pack-Überspannung Stufe 2", "Pack overvoltage L2"),
    (0, 6, "pack_uv_l1", "warn", "Pack-Unterspannung Stufe 1", "Pack undervoltage L1"),
    (
        0,
        7,
        "pack_uv_l2",
        "protect",
        "Pack-Unterspannung Stufe 2",
        "Pack undervoltage L2",
    ),
    # byte 1 - temperature
    (
        1,
        0,
        "chg_ot_l1",
        "warn",
        "Laden Übertemperatur Stufe 1",
        "Charge over-temperature L1",
    ),
    (
        1,
        1,
        "chg_ot_l2",
        "protect",
        "Laden Übertemperatur Stufe 2",
        "Charge over-temperature L2",
    ),
    (
        1,
        2,
        "chg_ut_l1",
        "warn",
        "Laden Untertemperatur Stufe 1",
        "Charge under-temperature L1",
    ),
    (
        1,
        3,
        "chg_ut_l2",
        "protect",
        "Laden Untertemperatur Stufe 2",
        "Charge under-temperature L2",
    ),
    (
        1,
        4,
        "dsg_ot_l1",
        "warn",
        "Entladen Übertemperatur Stufe 1",
        "Discharge over-temperature L1",
    ),
    (
        1,
        5,
        "dsg_ot_l2",
        "protect",
        "Entladen Übertemperatur Stufe 2",
        "Discharge over-temperature L2",
    ),
    (
        1,
        6,
        "dsg_ut_l1",
        "warn",
        "Entladen Untertemperatur Stufe 1",
        "Discharge under-temperature L1",
    ),
    (
        1,
        7,
        "dsg_ut_l2",
        "protect",
        "Entladen Untertemperatur Stufe 2",
        "Discharge under-temperature L2",
    ),
    # byte 2 - current / SOC
    (2, 0, "chg_oc_l1", "warn", "Ladestrom zu hoch Stufe 1", "Charge over-current L1"),
    (
        2,
        1,
        "chg_oc_l2",
        "protect",
        "Ladestrom zu hoch Stufe 2",
        "Charge over-current L2",
    ),
    (
        2,
        2,
        "dsg_oc_l1",
        "warn",
        "Entladestrom zu hoch Stufe 1",
        "Discharge over-current L1",
    ),
    (
        2,
        3,
        "dsg_oc_l2",
        "protect",
        "Entladestrom zu hoch Stufe 2",
        "Discharge over-current L2",
    ),
    (2, 4, "soc_high_l1", "warn", "Ladestand zu hoch Stufe 1", "SOC too high L1"),
    (2, 5, "soc_high_l2", "protect", "Ladestand zu hoch Stufe 2", "SOC too high L2"),
    (2, 6, "soc_low_l1", "warn", "Ladestand zu niedrig Stufe 1", "SOC too low L1"),
    (2, 7, "soc_low_l2", "protect", "Ladestand zu niedrig Stufe 2", "SOC too low L2"),
    # byte 3 - differences
    (3, 0, "cell_diff_l1", "warn", "Zelldifferenz Stufe 1", "Cell difference L1"),
    (3, 1, "cell_diff_l2", "protect", "Zelldifferenz Stufe 2", "Cell difference L2"),
    (
        3,
        2,
        "temp_diff_l1",
        "warn",
        "Temperaturdifferenz Stufe 1",
        "Temperature difference L1",
    ),
    (
        3,
        3,
        "temp_diff_l2",
        "protect",
        "Temperaturdifferenz Stufe 2",
        "Temperature difference L2",
    ),
    # byte 4 - power stage
    (
        4,
        0,
        "chg_mos_ot",
        "fault",
        "Lade-MOS überhitzt",
        "Charge MOSFET over-temperature",
    ),
    (
        4,
        1,
        "dsg_mos_ot",
        "fault",
        "Entlade-MOS überhitzt",
        "Discharge MOSFET over-temperature",
    ),
    (
        4,
        2,
        "chg_mos_temp_sensor",
        "fault",
        "Temperatursensor Lade-MOS defekt",
        "Charge MOSFET temperature sensor fault",
    ),
    (
        4,
        3,
        "dsg_mos_temp_sensor",
        "fault",
        "Temperatursensor Entlade-MOS defekt",
        "Discharge MOSFET temperature sensor fault",
    ),
    (
        4,
        4,
        "chg_mos_stuck_closed",
        "fault",
        "Lade-MOS hängt geschlossen",
        "Charge MOSFET stuck closed",
    ),
    (
        4,
        5,
        "dsg_mos_stuck_closed",
        "fault",
        "Entlade-MOS hängt geschlossen",
        "Discharge MOSFET stuck closed",
    ),
    (
        4,
        6,
        "chg_mos_open",
        "fault",
        "Lade-MOS offen (Unterbrechung)",
        "Charge MOSFET open circuit",
    ),
    (
        4,
        7,
        "dsg_mos_open",
        "fault",
        "Entlade-MOS offen (Unterbrechung)",
        "Discharge MOSFET open circuit",
    ),
    # byte 5 - hardware
    (5, 0, "afe_chip", "fault", "AFE-Chip-Fehler", "AFE chip fault"),
    (
        5,
        1,
        "cell_sense_wire",
        "fault",
        "Zellmessleitung unterbrochen",
        "Cell sense wire off",
    ),
    (
        5,
        2,
        "cell_temp_sensor",
        "fault",
        "Zelltemperatursensor defekt",
        "Cell temperature sensor fault",
    ),
    (5, 3, "eeprom", "fault", "EEPROM-Fehler", "EEPROM fault"),
    (5, 4, "rtc", "fault", "RTC/Uhr-Fehler", "RTC fault"),
    (5, 5, "precharge_failed", "fault", "Vorladung fehlgeschlagen", "Precharge failed"),
    (
        5,
        6,
        "vehicle_comm",
        "fault",
        "Fahrzeugkommunikation gestört",
        "Vehicle communication fault",
    ),
    (
        5,
        7,
        "internal_comm",
        "fault",
        "Interne Kommunikation gestört",
        "Internal communication fault",
    ),
    # byte 6 - system
    (6, 0, "current_module", "fault", "Strommessmodul defekt", "Current module fault"),
    (
        6,
        1,
        "pack_voltage_sense",
        "fault",
        "Packspannungsmessung defekt",
        "Pack voltage sense fault",
    ),
    (6, 2, "short_circuit", "fault", "Kurzschluss", "Short circuit"),
    (
        6,
        3,
        "low_voltage_no_charge",
        "protect",
        "Unterspannung – Laden gesperrt",
        "Low voltage, charging forbidden",
    ),
    (
        6,
        4,
        "soft_switch_opens_mos",
        "protect",
        "Soft-Schalter hat MOS geöffnet",
        "Soft switch opened MOSFET",
    ),
    (
        6,
        5,
        "charging_cabinet_offline",
        "warn",
        "Ladeschrank nicht erreichbar",
        "Charging cabinet offline",
    ),
    (6, 6, "thermal_runaway", "fault", "Thermisches Durchgehen", "Thermal runaway"),
    (6, 7, "heater_fault", "fault", "Heizungsfehler", "Heater fault"),
    # byte 7 - balancer / misc
    (
        7,
        0,
        "balance_module_comm",
        "fault",
        "Kommunikation Balancer-Modul gestört",
        "Balance module communication fault",
    ),
    (
        7,
        1,
        "balance_start_condition",
        "warn",
        "Startbedingung Balancing nicht erfüllt",
        "Balance start condition not met",
    ),
    (
        7,
        2,
        "voltage_collection_abnormal",
        "fault",
        "Spannungsmessung fehlerhaft",
        "Voltage collection abnormal",
    ),
    (7, 3, "battery_full", "info", "Batterie voll", "Battery full"),
    (
        7,
        4,
        "dsg_oc_l4",
        "protect",
        "Entladestrom Stufe 4",
        "Discharge over-current level 4",
    ),
)

_SEVERITY_ORDER: Final[dict[FaultSeverity, int]] = {
    "info": 0,
    "warn": 1,
    "protect": 2,
    "fault": 3,
}


@dataclass(frozen=True, slots=True)
class DalyFault:
    """One active fault bit of the Daly alarm word."""

    key: str
    byte: int
    bit: int
    severity: FaultSeverity
    text_de: str
    text_en: str

    def text(self, language: str) -> str:
        """Return the description in the requested language."""
        return self.text_de if language.startswith("de") else self.text_en

    def as_dict(self) -> dict[str, str | int]:
        """Return a JSON serialisable representation."""
        return {
            "key": self.key,
            "byte": self.byte,
            "bit": self.bit,
            "severity": self.severity,
            "text_de": self.text_de,
            "text_en": self.text_en,
        }


_FAULTS: Final[tuple[DalyFault, ...]] = tuple(
    DalyFault(key, byte, bit, severity, de, en)
    for byte, bit, key, severity, de, en in _FAULT_BITS
)


def alarm_bytes(problem_code: int) -> bytes:
    """Return the eight ``0x98`` alarm bytes of a D2 ``problem_code``.

    D2 registers ``0x3A``..``0x3D`` carry the eight ``0x98`` alarm bytes with
    swapped halves: the low byte of a register holds the even byte, the high
    byte the odd byte.  aiobmsble reads the four registers as one big-endian
    64 bit integer, which therefore reads ``b1, b0, b3, b2, b5, b4, b7, b6``.
    """
    raw: Final = (problem_code & 0xFFFF_FFFF_FFFF_FFFF).to_bytes(8, "big")
    out: bytearray = bytearray(8)
    for i in range(4):
        out[2 * i] = raw[2 * i + 1]
        out[2 * i + 1] = raw[2 * i]
    return bytes(out)


def active_faults(problem_code: int) -> list[DalyFault]:
    """Decode an aiobmsble Daly ``problem_code`` into active faults."""
    if problem_code <= 0:
        return []
    bits: Final = alarm_bytes(problem_code)
    return [
        fault
        for fault in _FAULTS
        if fault.byte < len(bits) and bits[fault.byte] & (1 << fault.bit)
    ]


# --------------------------------------------------------------------------- #
# Settings (D2 registers 0x80..0xEF)                                          #
# --------------------------------------------------------------------------- #

SettingKind = Literal["number", "switch", "select"]


@dataclass(frozen=True, slots=True)
class DalySetting:
    """One writable Daly parameter and its register encoding."""

    key: str
    reg: int
    kind: SettingKind
    name_de: str
    name_en: str
    unit: str | None = None
    scale: float = 1.0
    offset: float = 0.0
    minimum: float = 0.0
    maximum: float = 65535.0
    step: float = 1.0
    options: tuple[tuple[int, str, str], ...] = ()  # raw value, de, en
    risky: bool = False
    enabled_default: bool = True
    absolute: bool = False  # current: magnitude of (raw - offset)

    def to_raw(self, value: float) -> int:
        """Encode a native value into the raw register value."""
        raw = (
            round(abs(value) / self.scale + self.offset)
            if self.absolute
            else round(value / self.scale + self.offset)
        )
        if not 0 <= raw <= 0xFFFF:
            raise ValueError(f"{self.key}: raw value {raw} out of range")
        return raw

    def to_native(self, raw: int) -> float:
        """Decode a raw register value into the native value."""
        value = (
            abs(raw - self.offset) if self.absolute else raw - self.offset
        ) * self.scale
        return round(value, 6)

    def text(self, language: str) -> str:
        """Return the entity name in the requested language."""
        return self.name_de if language.startswith("de") else self.name_en


def _thresholds(  # noqa: PLR0917 - explicit parameter list is clearer here
    base: int,
    key_de: str,
    key_en: str,
    unit: str,
    scale: float,
    minimum: float,
    maximum: float,
    step: float,
    *,
    offset: float = 0.0,
    absolute: bool = False,
) -> tuple[DalySetting, ...]:
    """Create the level 1/level 2 pair of a protection threshold."""
    return tuple(
        DalySetting(
            key=f"{_slug(key_en)}{level_suffix}",
            reg=base + index,
            kind="number",
            name_de=f"{key_de} Stufe {index + 1}",
            name_en=f"{key_en} L{index + 1}",
            unit=unit,
            scale=scale,
            offset=offset,
            minimum=minimum,
            maximum=maximum,
            step=step,
            absolute=absolute,
        )
        for index, level_suffix in enumerate(("_l1", "_l2"))
    )


def _slug(text: str) -> str:
    """Turn an English threshold name into a stable entity key."""
    out: str = text.lower()
    for src, dst in (
        (" ", "_"),
        ("-", "_"),
        ("/", "_"),
        ("(", ""),
        (")", ""),
    ):
        out = out.replace(src, dst)
    return out


DALY_SETTINGS: Final[tuple[DalySetting, ...]] = (
    DalySetting(
        key="rated_capacity",
        reg=0x80,
        kind="number",
        name_de="Nennkapazität",
        name_en="Rated capacity",
        unit="Ah",
        scale=0.1,
        minimum=1,
        maximum=2000,
        step=0.1,
    ),
    DalySetting(
        key="cell_type",
        reg=0x89,
        kind="select",
        name_de="Zellchemie",
        name_en="Cell chemistry",
        options=((0, "LiFePO4", "LiFePO4"), (1, "NMC", "NMC"), (2, "LTO", "LTO")),
        risky=True,
    ),
    DalySetting(
        key="sleep_wait",
        reg=0x8A,
        kind="number",
        name_de="Wartezeit bis Schlafmodus",
        name_en="Sleep wait time",
        unit="s",
        minimum=0,
        maximum=65535,
    ),
    *_thresholds(
        0x8B, "Zell-Überspannung", "Cell overvoltage", "V", 0.001, 2.0, 4.5, 0.001
    ),
    *_thresholds(
        0x8D, "Zell-Unterspannung", "Cell undervoltage", "V", 0.001, 1.0, 3.5, 0.001
    ),
    *_thresholds(0x8F, "Pack-Überspannung", "Pack overvoltage", "V", 0.1, 10, 100, 0.1),
    *_thresholds(
        0x91, "Pack-Unterspannung", "Pack undervoltage", "V", 0.1, 10, 100, 0.1
    ),
    *_thresholds(
        0x93,
        "Ladestrom zu hoch",
        "Charge over-current",
        "A",
        0.1,
        0,
        2000,
        0.1,
        offset=30000,
        absolute=True,
    ),
    *_thresholds(
        0x95,
        "Entladestrom zu hoch",
        "Discharge over-current",
        "A",
        0.1,
        0,
        3000,
        0.1,
        offset=30000,
    ),
    *_thresholds(
        0x97,
        "Laden Übertemperatur",
        "Charge over-temperature",
        "°C",
        1,
        -40,
        100,
        1,
        offset=40,
    ),
    *_thresholds(
        0x99,
        "Laden Untertemperatur",
        "Charge under-temperature",
        "°C",
        1,
        -40,
        60,
        1,
        offset=40,
    ),
    *_thresholds(
        0x9B,
        "Entladen Übertemperatur",
        "Discharge over-temperature",
        "°C",
        1,
        -40,
        100,
        1,
        offset=40,
    ),
    *_thresholds(
        0x9D,
        "Entladen Untertemperatur",
        "Discharge under-temperature",
        "°C",
        1,
        -40,
        60,
        1,
        offset=40,
    ),
    *_thresholds(
        0x9F, "Zelldifferenz", "Cell difference", "V", 0.001, 0.005, 1.0, 0.001
    ),
    *_thresholds(
        0xA1, "Temperaturdifferenz", "Temperature difference", "°C", 1, 1, 50, 1
    ),
    DalySetting(
        key="balance_start_voltage",
        reg=0xA3,
        kind="number",
        name_de="Balancing Startspannung",
        name_en="Balance start voltage",
        unit="V",
        scale=0.001,
        minimum=2.0,
        maximum=4.5,
        step=0.001,
    ),
    DalySetting(
        key="balance_start_difference",
        reg=0xA4,
        kind="number",
        name_de="Balancing Startdifferenz",
        name_en="Balance start difference",
        unit="V",
        scale=0.001,
        minimum=0.001,
        maximum=1.0,
        step=0.001,
    ),
    DalySetting(
        key="charge_mos",
        reg=0xA5,
        kind="switch",
        name_de="Laden über MOS freigeben",
        name_en="Charge MOSFET enabled",
        risky=True,
        enabled_default=False,
    ),
    DalySetting(
        key="discharge_mos",
        reg=0xA6,
        kind="switch",
        name_de="Entladen über MOS freigeben",
        name_en="Discharge MOSFET enabled",
        risky=True,
        enabled_default=False,
    ),
    DalySetting(
        key="soc",
        reg=0xA7,
        kind="number",
        name_de="Ladestand setzen",
        name_en="Set SOC",
        unit="%",
        scale=0.1,
        minimum=0,
        maximum=100,
        step=0.1,
        risky=True,
        enabled_default=False,
    ),
    DalySetting(
        key="mos_over_temperature",
        reg=0xA8,
        kind="number",
        name_de="MOS-Übertemperatur (Lüfter)",
        name_en="MOS over-temperature (fan)",
        unit="°C",
        offset=40,
        minimum=-40,
        maximum=150,
    ),
    DalySetting(
        key="active_balancer",
        reg=0xCF,
        kind="switch",
        name_de="Aktiver Balancer",
        name_en="Active balancer",
    ),
    DalySetting(
        key="balance_current",
        reg=0xD0,
        kind="number",
        name_de="Balancing-Strom",
        name_en="Balance current",
        unit="A",
        scale=0.1,
        minimum=0.1,
        maximum=10,
        step=0.1,
    ),
    DalySetting(
        key="heating_switch",
        reg=0xD8,
        kind="switch",
        name_de="Heizung",
        name_en="Heating",
    ),
    DalySetting(
        key="heating_on_temperature",
        reg=0xE4,
        kind="number",
        name_de="Heizung Einschalttemperatur",
        name_en="Heating on temperature",
        unit="°C",
        offset=40,
        minimum=-40,
        maximum=60,
    ),
    DalySetting(
        key="heating_off_temperature",
        reg=0xE7,
        kind="number",
        name_de="Heizung Ausschalttemperatur",
        name_en="Heating off temperature",
        unit="°C",
        offset=40,
        minimum=-40,
        maximum=60,
    ),
)

SETTINGS_BY_KEY: Final[dict[str, DalySetting]] = {s.key: s for s in DALY_SETTINGS}
SETTINGS_BY_REG: Final[dict[int, DalySetting]] = {s.reg: s for s in DALY_SETTINGS}

#: Register blocks read for the settings, kept small enough for the BLE MTU.
SETTINGS_BLOCKS: Final[tuple[tuple[int, int], ...]] = (
    (0x80, 0x20),
    (0xA0, 0x20),
    (0xC0, 0x20),
    (0xE0, 0x10),
)


def decode_settings(registers: dict[int, int]) -> dict[str, float | int | str]:
    """Decode the raw settings block into native values keyed by setting key."""
    result: dict[str, float | int | str] = {}
    for setting in DALY_SETTINGS:
        raw = registers.get(setting.reg)
        if raw is None:
            continue
        if setting.kind == "switch":
            result[setting.key] = bool(raw)
        elif setting.kind == "select":
            for value, _name_de, name_en in setting.options:
                if raw == value:
                    result[setting.key] = name_en
                    break
            else:
                result[setting.key] = f"unknown ({raw})"
        else:
            value = setting.to_native(raw)
            # raw value 0xFFFF or 0x0000 in optional registers means "disabled"
            if value < setting.minimum or value > setting.maximum:
                continue
            result[setting.key] = value
    return result
