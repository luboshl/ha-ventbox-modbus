"""Explicit one-shot commands."""

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.util import dt as dt_util

from .entity import VentboxControl


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(
        [
            Command(entry.runtime_data, "sync_clock", "co", 0),
            Command(entry.runtime_data, "restart", "co", 1),
        ]
    )


class Command(VentboxControl, ButtonEntity):
    _attr_entity_category = EntityCategory.CONFIG

    async def async_press(self):
        if self.address == 1:
            await self.command(lambda device: device.pulse(1))
        else:
            await self.command(
                lambda device: device.set_clock(
                    dt_util.now().replace(tzinfo=None, microsecond=0)
                )
            )
