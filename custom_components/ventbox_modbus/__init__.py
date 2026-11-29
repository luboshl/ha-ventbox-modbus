"""Ventbox Modbus integration."""

import asyncio
from datetime import timedelta
import logging
from weakref import WeakValueDictionary

from homeassistant.const import Platform
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .protocol import ProtocolError, Ventbox

DOMAIN = "ventbox_modbus"
PLATFORMS = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.NUMBER,
    Platform.BUTTON,
    Platform.SWITCH,
]


def client_for(hass, data):
    endpoint = (data["host"], data["port"])
    locks = hass.data.setdefault(DOMAIN, WeakValueDictionary())
    return Ventbox(
        *endpoint, data["unit_id"], locks.setdefault(endpoint, asyncio.Lock())
    )


class Coordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        super().__init__(
            hass,
            logging.getLogger(__name__),
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(seconds=30),
        )
        self.device = client_for(hass, entry.data)

    async def _async_update_data(self):
        try:
            return await self.device.snapshot(self.config_entry.unique_id)
        except ProtocolError as exc:
            raise UpdateFailed(str(exc)) from exc


async def async_setup_entry(hass, entry):
    coordinator = Coordinator(hass, entry)
    entry.async_on_unload(coordinator.device.client.close)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
