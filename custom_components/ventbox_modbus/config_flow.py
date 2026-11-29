"""Configure or move a Ventbox connection."""

from ipaddress import ip_address

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import config_validation as cv

from . import DOMAIN, client_for
from .protocol import ProtocolError


class VentboxFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        return await self._connection("user", user_input)

    async def async_step_reconfigure(self, user_input=None):
        return await self._connection("reconfigure", user_input)

    async def _connection(self, step, data):
        entry = self._get_reconfigure_entry() if step == "reconfigure" else None
        defaults = entry.data if entry else {}
        errors = {}
        if data is not None:
            try:
                data = {**data, "host": str(ip_address(data["host"]))}
            except ValueError:
                errors["host"] = "invalid_host"
            else:
                device = client_for(self.hass, data)
                try:
                    async with device.lock:
                        serial = await device.identify()
                except ProtocolError:
                    errors["base"] = "cannot_connect"
                else:
                    await self.async_set_unique_id(serial)
                    if entry:
                        self._abort_if_unique_id_mismatch(reason="wrong_device")
                        return self.async_update_reload_and_abort(entry, data=data)
                    self._abort_if_unique_id_configured()
                    return self.async_create_entry(title=f"Ventbox {serial}", data=data)
                finally:
                    device.client.close()
        schema = vol.Schema(
            {
                vol.Required("host", default=defaults.get("host", "")): cv.string,
                vol.Required("port", default=defaults.get("port", 502)): vol.All(
                    cv.port, vol.Range(min=1)
                ),
                vol.Required("unit_id", default=defaults.get("unit_id", 3)): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=247)
                ),
                vol.Required("airflow", default=defaults.get("airflow", True)): bool,
            }
        )
        return self.async_show_form(step_id=step, data_schema=schema, errors=errors)
