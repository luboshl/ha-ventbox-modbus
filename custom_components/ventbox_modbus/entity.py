"""Entities sharing the device coordinator and serialized command path."""

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import slugify

from . import DOMAIN, control_enabled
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
        self._attr_device_info = dr.DeviceInfo(
            identifiers={(DOMAIN, serial)},
            name="Ventbox",
            manufacturer="LICON",
            serial_number=serial,
        )
        firmware_version = coordinator.config_entry.runtime_data.firmware_version
        if firmware_version is not None:
            self._attr_device_info["sw_version"] = firmware_version

    def add_to_platform_start(self, hass, platform, parallel_updates):
        super().add_to_platform_start(hass, platform, parallel_updates)
        # HA has now loaded the platform translations used for entity IDs.
        entry = self.coordinator.config_entry
        device = dr.async_get(hass).async_get_device_by_identifier(
            (DOMAIN, entry.unique_id), entry.entry_id
        )
        device_name = (device.name_by_user or device.name) if device else None
        entity_name = self.suggested_object_id or self.translation_key
        object_id = slugify(f"{device_name or self.device_info['name']} {entity_name}")
        self.entity_id = f"{platform.domain}.{object_id}"

    @property
    def raw(self):
        return self.coordinator.data.get((self.table, self.address))

    @property
    def available(self):
        return super().available and self.raw is not None

    async def command(self, operation):
        device = self.coordinator.device
        try:
            self.coordinator.require_control()
            async with device.identified(self.coordinator.config_entry.unique_id):
                await operation(device)
        except ProtocolError as exc:
            raise HomeAssistantError(
                f"Ventbox command could not be confirmed: {exc}"
            ) from exc
        finally:
            entry = self.coordinator.config_entry
            if (
                control_enabled(entry)
                and getattr(entry, "runtime_data", None) is self.coordinator
            ):
                await self.coordinator.airflow.async_request_refresh()
                await self.coordinator.async_request_refresh()


class VentboxControl(VentboxEntity):
    """A button or switch that is unavailable while monitoring only."""

    @property
    def available(self):
        return control_enabled(self.coordinator.config_entry) and super().available
