"""M1 overpressure coil."""

from homeassistant.components.switch import SwitchEntity

from .entity import VentboxControl
from .protocol import ProtocolError


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([Overpressure(entry.runtime_data, "overpressure", "co", 2)])


class Overpressure(VentboxControl, SwitchEntity):
    @property
    def is_on(self):
        return self.raw

    async def _write(self, enabled):
        async def operation(device):
            await device.coil(2, enabled)
            if (await device.read("co", 2, 1))[0] != enabled:
                raise ProtocolError("Overpressure readback mismatch")

        await self.command(operation)

    async def async_turn_on(self, **kwargs):
        await self._write(True)

    async def async_turn_off(self, **kwargs):
        await self._write(False)
