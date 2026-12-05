"""Ventbox Modbus integration."""

import asyncio
from datetime import timedelta
import logging
from weakref import WeakValueDictionary

from homeassistant.const import Platform
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .firmware import async_read_firmware, async_read_web_data
from .protocol import MASTER_RTU_COIL, ProtocolError, Ventbox

DOMAIN = "ventbox_modbus"
MASTER_RTU_INTERVAL = 5
_LOGGER = logging.getLogger(__name__)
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
            _LOGGER,
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(seconds=30),
        )
        self.device = client_for(hass, entry.data)
        self.read_web = entry.data.get("read_web", True)
        self.firmware_version = None

    async def _async_update_data(self):
        try:
            data = await self.device.snapshot(self.config_entry.unique_id)
        except ProtocolError as exc:
            raise UpdateFailed(str(exc)) from exc

        if self.read_web:
            data.update(await async_read_web_data(self.hass, self.config_entry.data))
        return data

    async def async_maintain_master_rtu(self):
        failed = False
        while True:
            try:
                async with self.device.lock:
                    if await self.device.identify() != self.config_entry.unique_id:
                        raise ProtocolError("Unexpected Ventbox serial number")
                    await self.device.coil(MASTER_RTU_COIL, True)
            except ProtocolError as exc:
                if not failed:
                    _LOGGER.warning(
                        "Cannot send MasterRTU for %s: %s", self.config_entry.title, exc
                    )
                failed = True
            else:
                failed = False
            await asyncio.sleep(MASTER_RTU_INTERVAL)


async def async_setup_entry(hass, entry):
    coordinator = Coordinator(hass, entry)
    entry.async_on_unload(coordinator.device.client.close)
    await coordinator.async_config_entry_first_refresh()
    if coordinator.read_web:
        coordinator.firmware_version = await async_read_firmware(hass, entry.data["host"])
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_create_background_task(
        hass, coordinator.async_maintain_master_rtu(), f"{DOMAIN} MasterRTU"
    )
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
