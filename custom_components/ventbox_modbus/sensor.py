"""Physical measurements and read-only diagnostics."""

from homeassistant.components.sensor import SensorEntity, SensorStateClass

from .entity import VentboxEntity

CLOCK = ("year", "month", "day", "hour", "minute", "second")


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    airflow = entry.data["airflow"]
    entities = []

    def add(address, key, unit=None, device_class=None, divisor=1, table="ir"):
        entities.append(
            Reading(coordinator, key, table, address, unit, device_class, divisor)
        )

    add(100, "serial")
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
        add(170 + i, f"ai{i + 1}", "V", "voltage", 10)
    for offset, field in enumerate(CLOCK):
        add(128 + offset, field)
        add(100 + offset, "staged_" + field, table="hr")
    add(134, "error_code")
    async_add_entities(entities)


class Reading(VentboxEntity, SensorEntity):
    def __init__(self, coordinator, key, table, address, unit, device_class, divisor):
        super().__init__(coordinator, key, table, address)
        self.divisor = divisor
        self._attr_native_unit_of_measurement = unit
        self._attr_device_class = device_class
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
