"""Configure or move a Ventbox connection."""

from ipaddress import ip_address

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import selector

from . import (
    DEFAULT_AIRFLOW_INTERVAL,
    DOMAIN,
    client_for,
    connection_lock,
    control_enabled,
)
from .protocol import ProtocolError


class VentboxFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        return await self._connection("user", user_input)

    async def async_step_reconfigure(self, user_input=None):
        return await self._connection("reconfigure", user_input)

    async def _update_entry(self, entry, data):
        # Finish any active pulse on the original connection before changing modes.
        async with connection_lock(self.hass, entry.data):
            return self.async_update_reload_and_abort(entry, data=data)

    async def _connection(self, step, data):
        entry = self._get_reconfigure_entry() if step == "reconfigure" else None
        defaults = data or (entry.data if entry else {})
        errors = {}
        if data is not None:
            try:
                host = str(ip_address(data["host"]))
            except ValueError:
                errors["host"] = "invalid_host"
            if not float(data["unit_id"]).is_integer():
                errors["unit_id"] = "invalid_unit_id"
            if not float(data["airflow_interval"]).is_integer():
                errors["airflow_interval"] = "invalid_airflow_interval"
            if not errors:
                data = {
                    **data,
                    "host": host,
                    "unit_id": int(data["unit_id"]),
                    "airflow_interval": int(data["airflow_interval"]),
                }
                # Revoking control on the same connection must also work offline.
                if (
                    control_enabled(entry)
                    and not data["control_enabled"]
                    and all(
                        data[key] == entry.data[key]
                        for key in ("host", "port", "unit_id")
                    )
                ):
                    return await self._update_entry(entry, data)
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
                        return await self._update_entry(entry, data)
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
                vol.Required(
                    "unit_id", default=defaults.get("unit_id", 3)
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=1,
                        max=247,
                        step=1,
                        mode=selector.NumberSelectorMode.BOX,
                    )
                ),
                vol.Required("read_web", default=defaults.get("read_web", True)): bool,
                vol.Required("airflow", default=defaults.get("airflow", True)): bool,
                vol.Required(
                    "airflow_interval",
                    default=defaults.get("airflow_interval", DEFAULT_AIRFLOW_INTERVAL),
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=1,
                        max=60,
                        step=1,
                        mode=selector.NumberSelectorMode.BOX,
                    )
                ),
                vol.Required(
                    "control_enabled",
                    default=defaults.get("control_enabled", control_enabled(entry)),
                ): bool,
            }
        )
        return self.async_show_form(step_id=step, data_schema=schema, errors=errors)
