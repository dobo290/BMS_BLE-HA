"""Home Assistant entities for the Daly homelab extensions.

Reads the decoded alarm word as a text sensor and exposes the parameter
registers of the DALY smartphone app as number/switch/select entities.

Writing is disabled by default and has to be enabled in the integration
options (``allow_write``).  Destructive commands of the app (restart, factory
reset, zero-current calibration, lock/unlock) are deliberately not implemented.
"""

from __future__ import annotations

import math
from typing import Any, Final, override

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.components.select import SelectEntity
from homeassistant.components.sensor import SensorEntity
from homeassistant.components.switch import SwitchEntity
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfTime,
)
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import BTBmsConfigEntry
from .const import CONF_ADVANCED_OPTIONS, CONF_ALLOW_WRITE, DOMAIN, LOGGER
from .coordinator import BTBmsCoordinator
from .daly_ext import DalyExtBMS
from .daly_protocol import DalySetting

_UNITS: Final[dict[str, str]] = {
    "V": UnitOfElectricPotential.VOLT,
    "A": UnitOfElectricCurrent.AMPERE,
    "°C": "°C",
    "%": PERCENTAGE,
    "s": UnitOfTime.SECONDS,
    "Ah": "Ah",
}


def is_homelab_daly(entry: BTBmsConfigEntry) -> bool:
    """Return True if this config entry runs the extended Daly driver."""
    coordinator = getattr(entry, "runtime_data", None)
    return isinstance(getattr(coordinator, "bms", None), DalyExtBMS)


def write_allowed(entry: BTBmsConfigEntry) -> bool:
    """Return True if the user enabled parameter writing for this entry."""
    options = entry.options
    if CONF_ALLOW_WRITE in options:
        return bool(options[CONF_ALLOW_WRITE])
    # earlier builds stored the flag inside the advanced options section
    return bool(options.get(CONF_ADVANCED_OPTIONS, {}).get(CONF_ALLOW_WRITE, False))


def language_of(hass_language: str) -> str:
    """Return 'de' for German, 'en' otherwise."""
    return "de" if str(hass_language).lower().startswith("de") else "en"


def _decimals(step: float) -> int:
    """Return the number of decimals needed for a step size."""
    if step >= 1:
        return 0
    return max(0, min(4, round(-math.log10(step))))


class DalyEntity(CoordinatorEntity[BTBmsCoordinator]):
    """Base class for parameter entities of the Daly extension."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(
        self,
        coordinator: BTBmsCoordinator,
        setting: DalySetting,
        mac: str,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._setting: Final = setting
        self._attr_device_info = coordinator.device_info
        self._attr_unique_id = f"{DOMAIN}-{mac}-daly_{setting.key}"
        self._attr_translation_key = f"daly_{setting.key}"
        self._attr_entity_registry_enabled_default = setting.enabled_default

    @property
    def settings(self) -> dict[str, Any]:
        """Return the current decoded settings."""
        return dict((self.coordinator.data or {}).get("homelab_settings") or {})

    @property
    def bms(self) -> DalyExtBMS:
        """Return the extended BMS driver."""
        return self.coordinator.bms  # type: ignore[return-value]

    @property
    @override
    def available(self) -> bool:
        """Only available while the settings block has been read."""
        return super().available and self._setting.key in self.settings

    async def async_write(self, raw: int) -> None:
        """Queue a register write and wait for the verified result."""
        entry: Final = self.coordinator.config_entry
        if entry is None or not write_allowed(entry):
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="write_disabled",
            )
        LOGGER.debug(
            "%s: writing 0x%04X = 0x%04X", self.entity_id, self._setting.reg, raw
        )
        self.bms.queue_write(self._setting, raw)
        await self.coordinator.async_refresh()

        result: Final = (self.coordinator.data or {}).get("homelab_write_result") or {}
        if not result.get("ok"):
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="write_failed",
                translation_placeholders={
                    "entity": self.name or self._setting.key,
                    "reason": str(result.get("message", "unknown error")),
                },
            )


class DalyNumber(DalyEntity, NumberEntity):
    """A numeric Daly parameter."""

    _attr_mode = NumberMode.BOX

    def __init__(
        self, coordinator: BTBmsCoordinator, setting: DalySetting, mac: str
    ) -> None:
        """Initialize the number entity."""
        super().__init__(coordinator, setting, mac)
        self._attr_native_min_value = setting.minimum
        self._attr_native_max_value = setting.maximum
        self._attr_native_step = setting.step
        self._attr_native_unit_of_measurement = (
            _UNITS.get(setting.unit, setting.unit) if setting.unit else None
        )
        self._attr_suggested_display_precision = _decimals(setting.step)

    @property
    @override
    def native_value(self) -> float | None:
        """Return the currently configured value."""
        value = self.settings.get(self._setting.key)
        return float(value) if isinstance(value, (int, float)) else None

    @override
    async def async_set_native_value(self, value: float) -> None:
        """Write a new value to the BMS."""
        try:
            raw = self._setting.to_raw(value)
        except ValueError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="write_range",
                translation_placeholders={
                    "entity": self.name or self._setting.key,
                    "reason": str(err),
                },
            ) from err
        await self.async_write(raw)


class DalySwitch(DalyEntity, SwitchEntity):
    """A boolean Daly parameter (0/1 register)."""

    @property
    @override
    def is_on(self) -> bool | None:
        """Return the current switch state."""
        value = self.settings.get(self._setting.key)
        return bool(value) if value is not None else None

    @override
    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable the function."""
        await self.async_write(1)

    @override
    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable the function."""
        await self.async_write(0)


class DalySelect(DalyEntity, SelectEntity):
    """An enumerated Daly parameter."""

    _attr_options: list[str] = []

    def __init__(
        self, coordinator: BTBmsCoordinator, setting: DalySetting, mac: str
    ) -> None:
        """Initialize the select entity."""
        super().__init__(coordinator, setting, mac)
        self._attr_options = [name_en for _value, _de, name_en in setting.options]

    @property
    @override
    def current_option(self) -> str | None:
        """Return the current option."""
        value = self.settings.get(self._setting.key)
        return value if isinstance(value, str) and value in self._attr_options else None

    @override
    async def async_select_option(self, option: str) -> None:
        """Write a new option to the BMS."""
        raw = next(
            (
                value
                for value, _de, name_en in self._setting.options
                if name_en == option
            ),
            None,
        )
        if raw is None:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="write_range",
                translation_placeholders={
                    "entity": self.name or self._setting.key,
                    "reason": f"invalid option {option}",
                },
            )
        await self.async_write(raw)


class HomelabFaultSensor(CoordinatorEntity[BTBmsCoordinator], SensorEntity):
    """Text sensor with the decoded Daly alarm words."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "daly_faults"
    _attr_icon = "mdi:alert-circle-outline"
    _unrecorded_attributes = frozenset(
        {
            "fault_texts",
            "fault_keys",
            "fault_severities",
            "last_write",
            "raw_settings",
        }
    )

    def __init__(
        self,
        coordinator: BTBmsCoordinator,
        mac: str,
        language: str,
    ) -> None:
        """Initialize the fault sensor."""
        super().__init__(coordinator)
        self._attr_device_info = coordinator.device_info
        self._attr_unique_id = f"{DOMAIN}-{mac}-daly_faults"
        self._language: Final = language_of(language)

    @property
    def _faults(self) -> list[dict[str, Any]]:
        return list((self.coordinator.data or {}).get("homelab_faults") or [])

    @property
    def _problem_code(self) -> int:
        return int((self.coordinator.data or {}).get("problem_code") or 0)

    @property
    @override
    def native_value(self) -> str | None:
        """Return a readable description of all active fault bits."""
        if "homelab_faults" not in (self.coordinator.data or {}):
            return None  # protocol variant without the homelab extensions
        faults = self._faults
        text_key = "text_de" if self._language == "de" else "text_en"
        if faults:
            return "\n".join(
                f"{fault[text_key]} [{fault['severity']}]" for fault in faults
            )
        if code := self._problem_code:
            return (
                f"Unbekannter Fehlercode 0x{code:X}"
                if self._language == "de"
                else f"Unknown fault code 0x{code:X}"
            )
        return "OK"

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the structured fault information."""
        text_key = "text_de" if self._language == "de" else "text_en"
        faults = self._faults
        return {
            "problem_code": f"0x{self._problem_code:X}",
            "fault_count": len(faults),
            "fault_keys": [fault["key"] for fault in faults],
            "fault_texts": [fault[text_key] for fault in faults],
            "fault_severities": [fault["severity"] for fault in faults],
            "registers": "0x3A-0x3D (D2 alarm words)",
            "last_write": (self.coordinator.data or {}).get("homelab_write_result"),
            "raw_settings": (self.coordinator.data or {}).get("homelab_settings_raw"),
        }


__all__ = [
    "DalyNumber",
    "DalySelect",
    "DalySwitch",
    "HomelabFaultSensor",
    "is_homelab_daly",
    "write_allowed",
]
