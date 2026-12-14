"""Physical measurements and read-only diagnostics."""

from math import isfinite

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.const import MAX_LENGTH_STATE_STATE, EntityCategory
from homeassistant.helpers import entity_registry as er

from . import DOMAIN
from .entity import VentboxEntity
from .protocol import AIRFLOW_REGISTERS

_REMOVED_CLOCK_KEYS = (
    "year",
    "month",
    "day",
    "hour",
    "minute",
    "second",
    "staged_year",
    "staged_month",
    "staged_day",
    "staged_hour",
    "staged_minute",
    "staged_second",
)


async def async_setup_entry(hass, entry, async_add_entities):
    registry = er.async_get(hass)
    removed_ids = {f"{entry.unique_id}_{key}" for key in _REMOVED_CLOCK_KEYS}
    removed_ids.update(
        f"{entry.unique_id}_{key}_{probe}"
        for probe in (10, 20, 21, 22, 23)
        for key in ("probe_radon", "probe_life_used")
    )
    removed_ids.update(
        f"{entry.unique_id}_{key}_{probe}"
        for probe in range(11, 19)
        for key in ("room_co2", "room_rh", "room_tvoc", "room_hcho")
    )
    for registered in er.async_entries_for_config_entry(registry, entry.entry_id):
        if (
            registered.domain == "sensor"
            and registered.platform == DOMAIN
            and registered.unique_id in removed_ids
        ):
            registry.async_remove(registered.entity_id)

    coordinator = entry.runtime_data
    airflow = entry.data["airflow"]
    entities = []

    def add(address, key, unit=None, device_class=None, divisor=1, *, category=None):
        source = coordinator.airflow if address in AIRFLOW_REGISTERS else coordinator
        entities.append(
            Reading(source, key, address, unit, device_class, divisor, category)
        )

    add(100, "serial", category=EntityCategory.DIAGNOSTIC)
    for address, key in enumerate(("te1", "te1p", "te2", "ti1", "ti2"), 110):
        add(address, key, "°C", "temperature", 10)
    add(115, "efficiency", "%")
    add(116, "power", "W", "power")
    for address, key in enumerate(("output", "m1_output", "m2_output"), 117):
        add(
            address,
            key,
            "m³/h" if airflow else "%",
            "volume_flow_rate" if airflow else None,
        )
    for i in range(2):
        motor = f"m{i + 1}"
        add(120 + i, motor + "_speed", "rpm")
        if airflow:
            add(122 + i, motor + "_rh", "%", "humidity")
            add(124 + i, motor + "_temp", "°C", "temperature", 10)
            add(126 + i, motor + "_mass", "kg/h")
        add(170 + i, f"ai{i + 1}", "V", "voltage", 10, category=EntityCategory.DIAGNOSTIC)
    add(134, "error_code", category=EntityCategory.DIAGNOSTIC)
    for key, page, field, unit, device_class in (
        ("preheat_output", "Info", "wProcPred", "%", None),
        ("filter_condition", "Info", "wFiltr", "%", None),
        ("m1_power", "Infoeng", "wPowerM1", "W", "power"),
        ("m2_power", "Infoeng", "wPowerM2", "W", "power"),
        ("outdoor_exchanger", "Infohc", "wTempOut", "°C", "temperature"),
        ("indoor_exchanger", "Infohc", "wTempExch", "°C", "temperature"),
        ("hc_output", "Infohc", "wCPower", "%", None),
    ):
        entities.append(WebReading(coordinator, key, page, field, unit, device_class))

    entities.append(FaultLog(coordinator, "fault_log", "Infolog", "wActErr"))
    async_add_entities(entities)


class Reading(VentboxEntity, SensorEntity):
    def __init__(self, coordinator, key, address, unit, device_class, divisor, category):
        super().__init__(coordinator, key, "ir", address)
        self.divisor = divisor
        self._attr_native_unit_of_measurement = unit
        self._attr_device_class = device_class
        self._attr_entity_category = category
        if unit:
            self._attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self):
        value = self.raw
        if value is None:
            return None
        if self.address not in (100, 126, 127) and value >= 32768:
            value -= 65536
        return value if self.divisor == 1 else value / self.divisor


class WebReading(VentboxEntity, SensorEntity):
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator, key, page, field, unit, device_class):
        super().__init__(coordinator, key, page, field)
        self._attr_native_unit_of_measurement = unit
        self._attr_device_class = device_class

    @property
    def native_value(self):
        try:
            value = float(self.raw)
        except (ValueError, TypeError, OverflowError):
            return None
        return value if isfinite(value) else None

    @property
    def available(self):
        return super().available and self.native_value is not None


class FaultLog(VentboxEntity, SensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def raw(self):
        active = super().raw
        if isinstance(active, str) and active:
            return active
        latest = self.coordinator.data.get(("Infolog", "wDesc1"))
        if isinstance(latest, str):
            return latest
        return active if isinstance(active, str) else None

    @property
    def native_value(self):
        message = self.raw
        return message[:MAX_LENGTH_STATE_STATE] if message else None

    @property
    def extra_state_attributes(self):
        data = self.coordinator.data
        history = []
        for slot in range(1, 9):
            description = data.get(("Infolog", f"wDesc{slot}"))
            if isinstance(description, str) and description:
                history.append(
                    {
                        "number": data.get(("Infolog", f"wNum{slot}")),
                        "description": description,
                    }
                )
        return {"history": history}
