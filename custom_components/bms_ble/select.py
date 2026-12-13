"""Select platform for the Daly parameter registers (homelab fork)."""

from __future__ import annotations

from typing import Final

from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import format_mac
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import BTBmsConfigEntry
from .daly_protocol import DALY_SETTINGS
from .homelab import DalySelect, is_homelab_daly

PARALLEL_UPDATES = 0


async def async_setup_entry(
    _hass: HomeAssistant,
    config_entry: BTBmsConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the enumerated Daly parameters of this BMS."""
    if not is_homelab_daly(config_entry):
        return

    mac: Final = format_mac(config_entry.unique_id)
    async_add_entities(
        [
            DalySelect(config_entry.runtime_data, setting, mac)
            for setting in DALY_SETTINGS
            if setting.kind == "select"
        ]
    )
