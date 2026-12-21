"""Verified writable TCP holding registers."""

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.exceptions import HomeAssistantError

from .entity import VentboxEntity
from .protocol import VENTILATION_DEMAND_REGISTER

SETTINGS = {
    VENTILATION_DEMAND_REGISTER: ("demand", 0, 100, "%"),
    107: ("co2_input", 400, 2000, "ppm"),
    108: ("rh_input", 0, 100, "%"),
    109: ("tvoc_input", 0, 10, "ppm"),
    110: ("radon_input", 0, 32767, "Bq/m³"),
}


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(
        Setting(entry.runtime_data, address, spec) for address, spec in SETTINGS.items()
    )


class Setting(VentboxEntity, NumberEntity):
    _attr_native_step = 1
    _attr_mode = NumberMode.BOX

    def __init__(self, coordinator, address, spec):
        key, minimum, maximum, unit = spec
        super().__init__(coordinator, key, "hr", address)
        self._attr_native_min_value = minimum
        self._attr_native_max_value = maximum
        self._attr_native_unit_of_measurement = unit

    @property
    def native_value(self):
        return self.raw

    async def async_set_native_value(self, value):
        self.coordinator.require_control()
        if (
            not float(value).is_integer()
            or not self.native_min_value <= value <= self.native_max_value
        ):
            raise HomeAssistantError("Value is outside the register range")
        value = int(value)
        if self.address == VENTILATION_DEMAND_REGISTER:
            await self.command(lambda device: device.set_ventilation_demand(value))
        else:
            await self.command(lambda device: device.registers(self.address, [value]))
