"""Digital inputs and diagnostic coil states."""

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.const import EntityCategory

from .entity import VentboxEntity
from .protocol import MASTER_RTU_COIL


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    entities: list[Bit] = [
        DiagnosticBit(coordinator, f"di{i + 1}", "ir", 173 + i) for i in range(3)
    ]
    entities.extend(
        DiagnosticBit(coordinator, key, "co", addr)
        for addr, key in [
            (0, "clock_pulse"),
            (1, "restart_pulse"),
            (MASTER_RTU_COIL, "master"),
        ]
    )
    for key, page, field in (
        ("preheat", "Index", "wwwpred"),
        ("bypass", "Index", "wwwbyp"),
        ("filter_alert", "Index", "wFiltr"),
        ("manual_mode", "Index", "wAM"),
        ("running", "Index", "wPWR"),
        ("boost", "Index", "wInt"),
        ("holiday", "Index", "wDov"),
        ("defrost", "ServisInf", "wServisDefros"),
    ):
        entities.append(Bit(coordinator, key, page, field))
    async_add_entities(entities)


class Bit(VentboxEntity, BinarySensorEntity):
    @property
    def available(self):
        return super().available and self.raw in (0, 1, "0", "1")

    @property
    def is_on(self):
        return self.raw in (1, "1")


class DiagnosticBit(Bit):
    _attr_entity_category = EntityCategory.DIAGNOSTIC
