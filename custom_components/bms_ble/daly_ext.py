"""Daly BMS extension for the homelab fork.

This subclass of the upstream ``aiobmsble`` Daly driver adds the two things
the upstream project deliberately leaves out:

* decoding of the ``0x98`` alarm words into readable fault descriptions,
* read and write access to the parameter registers the DALY smartphone app
  ("SMART BMS", D2/Modbus variant) exposes.

The driver is registered as ``custom_components.bms_ble.daly_ext`` and is used
instead of ``aiobmsble.bms.daly_bms`` for Daly BLE modules, see ``__init__.py``.
"""

from __future__ import annotations

import asyncio
from typing import Any, Final, override

from aiobmsble import BMSSample
from aiobmsble.basebms import crc_modbus
from aiobmsble.bms.daly_bms import BMS as DalyBMS, Proto

from .const import LOGGER
from .daly_protocol import (
    SETTINGS_BLOCKS,
    SETTINGS_BY_REG,
    DalySetting,
    active_faults,
    decode_settings,
)

#: read the (unchanged) settings block every N update cycles -> 10 min at 30 s
SETTINGS_EVERY: Final[int] = 20
#: pause between a Modbus write and the verifying read (the BMS stores to EEPROM)
WRITE_SETTLE_TIME: Final[float] = 0.25
#: write attempts before a write is reported as failed
WRITE_ATTEMPTS: Final[int] = 2


class DalyExtBMS(DalyBMS):
    """Daly smart BMS with fault decoding and parameter access."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Initialize the extended Daly driver."""
        super().__init__(*args, **kwargs)
        self._pending: list[tuple[DalySetting, int]] = []
        self._settings: dict[str, float | int | str] | None = None
        self._raw_settings: dict[int, int] = {}
        self._write_result: dict[str, Any] | None = None
        self._poll: int = 0
        self._settings_refresh: bool = False

    # ------------------------------------------------------------------ #
    # public API used by the number/switch/select entities                #
    # ------------------------------------------------------------------ #
    def queue_write(self, setting: DalySetting, raw: int) -> None:
        """Queue a register write, executed with the next coordinator update."""
        self._pending = [item for item in self._pending if item[0].reg != setting.reg]
        self._pending.append((setting, raw))
        self._settings_refresh = True
        LOGGER.debug("%s: write 0x%04X = 0x%04X queued", self.name, setting.reg, raw)

    @property
    def settings(self) -> dict[str, float | int | str]:
        """Return the last decoded settings block."""
        return dict(self._settings or {})

    # ------------------------------------------------------------------ #
    # Modbus helpers                                                      #
    # ------------------------------------------------------------------ #
    async def _read_registers(self, start: int, count: int) -> bytes:
        """Read holding registers and return the raw payload."""
        await self._await_msg(self._cmd_modbus(self._proto, 0x03, start, count))
        msg: Final[bytes] = bytes(self._msg)
        if len(msg) < count * 2 + 5 or msg[2] != count * 2:
            raise TimeoutError(f"short settings reply for 0x{start:04X}")
        return msg[3 : 3 + count * 2]

    async def _read_settings(self) -> dict[str, float | int | str]:
        """Read the complete parameter block from the BMS."""
        registers: dict[int, int] = {}
        for start, count in SETTINGS_BLOCKS:
            payload: Final = await self._read_registers(start, count)
            for index in range(count):
                registers[start + index] = int.from_bytes(
                    payload[index * 2 : index * 2 + 2], "big"
                )
        self._raw_settings = registers
        return decode_settings(registers)

    async def _write_registers(self, setting: DalySetting, raw: int) -> None:
        """Send a single Modbus "write one register" frame."""
        frame: Final[bytes] = (
            bytes((self._proto, 0x06))
            + setting.reg.to_bytes(2, "big")
            + raw.to_bytes(2, "big")
        )
        await self._send_msg(
            frame + crc_modbus(frame).to_bytes(2, "little"),
            0,
            self.uuid_tx(),
            0,
        )

    async def _process_writes(self) -> None:
        """Execute queued writes and verify them against the BMS."""
        pending: Final = self._pending
        if not pending:
            return
        self._pending = []
        results: list[dict[str, Any]] = []
        for setting, raw in pending:
            sent: bool = False
            for _attempt in range(WRITE_ATTEMPTS):
                try:
                    await self._write_registers(setting, raw)
                    sent = True
                    break
                except TimeoutError:
                    LOGGER.error("%s: write timeout for 0x%04X", self.name, setting.reg)
                except Exception:  # noqa: BLE001 - reported to the entity
                    LOGGER.exception(
                        "%s: write failed for 0x%04X", self.name, setting.reg
                    )
            results.append(
                {
                    "key": setting.key,
                    "register": f"0x{setting.reg:04X}",
                    "raw": raw,
                    "sent": sent,
                }
            )
            await asyncio.sleep(WRITE_SETTLE_TIME)

        try:
            await asyncio.sleep(WRITE_SETTLE_TIME)
            settings = await self._read_settings()
        except (TimeoutError, ValueError, EOFError) as err:
            LOGGER.warning("%s: write verification failed (%s)", self.name, err)
            self._settings_refresh = True
            self._write_result = {
                "ok": False,
                "message": "BMS did not answer the verification read.",
                "results": results,
            }
            return

        self._settings = settings
        self._settings_refresh = False
        ok: bool = True
        for entry in results:
            entry_setting = SETTINGS_BY_REG[int(entry["register"], 16)]
            if entry_setting.kind == "switch":
                actual: Any = 1 if settings.get(entry_setting.key) else 0
            elif entry_setting.kind == "select":
                actual = next(
                    (
                        value
                        for value, _de, name_en in entry_setting.options
                        if name_en == settings.get(entry_setting.key)
                    ),
                    None,
                )
            else:
                actual = (
                    entry_setting.to_raw(float(settings[entry_setting.key]))
                    if entry_setting.key in settings
                    else None
                )
            entry["readback"] = actual
            entry["ok"] = entry["sent"] and actual == entry["raw"]
            ok = ok and entry["ok"]

        self._write_result = {
            "ok": ok,
            "message": "Parameter written and verified."
            if ok
            else "Parameter was NOT confirmed by the BMS.",
            "results": results,
        }
        if ok:
            LOGGER.info("%s: %s", self.name, self._write_result["message"])
        else:
            LOGGER.error("%s: %s %s", self.name, self._write_result["message"], results)

    # ------------------------------------------------------------------ #
    # coordinator integration                                             #
    # ------------------------------------------------------------------ #
    @override
    async def _async_update(self) -> BMSSample:
        """Return BMS data plus decoded faults, settings and write results."""
        data: BMSSample = await super()._async_update()

        if self._proto is not Proto.D2:
            LOGGER.debug(
                "%s: protocol 0x%X, homelab extensions are D2 only",
                self.name,
                int(self._proto),
            )
            return data

        problem_code: Final[int] = int(data.get("problem_code", 0))
        faults: Final = active_faults(problem_code)
        data["homelab_faults"] = [fault.as_dict() for fault in faults]

        await self._process_writes()

        self._poll += 1
        if (
            self._settings is None
            or self._settings_refresh
            or self._poll % SETTINGS_EVERY == 0
        ):
            try:
                self._settings = await self._read_settings()
                self._settings_refresh = False
            except (TimeoutError, ValueError, EOFError) as err:
                LOGGER.debug("%s: reading settings failed (%s)", self.name, err)

        if self._settings is not None:
            data["homelab_settings"] = dict(self._settings)
        if self._raw_settings:
            # undocumented registers (e.g. the SOC protection thresholds) are
            # exposed raw, see HOMELAB.md
            data["homelab_settings_raw"] = {
                f"0x{reg:02X}": raw for reg, raw in sorted(self._raw_settings.items())
            }
        if self._write_result is not None:
            data["homelab_write_result"] = self._write_result

        return data


# The integration imports ``plugin.BMS`` - keep the upstream attribute name.
BMS = DalyExtBMS
