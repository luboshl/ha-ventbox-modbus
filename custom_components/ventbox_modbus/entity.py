"""Entities sharing the device coordinator and serialized command path."""

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import DOMAIN
from .protocol import ProtocolError


class VentboxEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, key, table, address):
        super().__init__(coordinator)
        serial = coordinator.config_entry.unique_id
        self.table = table
        self.address = address
        self._attr_translation_key = key
        self._attr_unique_id = f"{serial}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, serial)},
            name="Ventbox",
            manufacturer="LICON",
            serial_number=serial,
        )

    @property
    def raw(self):
        return self.coordinator.data.get((self.table, self.address))

    @property
    def available(self):
        return super().available and self.raw is not None

    async def command(self, operation):
        device = self.coordinator.device
        try:
            async with device.lock:
                if await device.identify() != self.coordinator.config_entry.unique_id:
                    raise ProtocolError("Unexpected Ventbox serial number")
                await operation(device)
        except ProtocolError as exc:
            raise HomeAssistantError(
                f"Ventbox command could not be confirmed: {exc}"
            ) from exc
        finally:
            await self.coordinator.async_request_refresh()
