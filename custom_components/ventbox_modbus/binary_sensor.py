"""Digital inputs and diagnostic coil states."""

from homeassistant.components.binary_sensor import BinarySensorEntity

from .entity import VentboxEntity


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    entities = [Bit(coordinator, f"di{i + 1}", "ir", 173 + i) for i in range(3)]
    entities.extend(
        Bit(coordinator, key, "co", addr)
        for addr, key in [(0, "clock_pulse"), (1, "restart_pulse"), (31, "master")]
    )
    async_add_entities(entities)


class Bit(VentboxEntity, BinarySensorEntity):
    @property
    def available(self):
        return super().available and self.raw in (0, 1)

    @property
    def is_on(self):
        return bool(self.raw)
