"""Ventbox Modbus integration."""

import asyncio
import logging
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from weakref import WeakValueDictionary

from homeassistant.components import frontend
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import Platform
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.setup import async_when_setup

from .firmware import async_read_firmware, async_read_web_data
from .protocol import MASTER_RTU_COIL, ProtocolError, Ventbox

DOMAIN = "ventbox_modbus"
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
CARD_PATH = "/ventbox_modbus/frontend"
MASTER_RTU_INTERVAL = 5
DEFAULT_AIRFLOW_INTERVAL = 5
_LOGGER = logging.getLogger(__name__)
PLATFORMS = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.NUMBER,
    Platform.BUTTON,
    Platform.SWITCH,
]


async def async_setup(hass, config):
    """Make the dashboard card available once, across all configured units."""
    async_when_setup(hass, "frontend", _async_register_card)
    return True


def _card_revision(directory):
    digest = sha256()
    for name in ("ventbox-card.js", "ventbox.webp"):
        digest.update(sha256((directory / name).read_bytes()).digest())
    return digest.hexdigest()[:16]


async def _async_register_card(hass, _domain):
    directory = Path(__file__).parent / "frontend"
    revision = await hass.async_add_executor_job(_card_revision, directory)
    path = f"{CARD_PATH}/{revision}"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(path, str(directory), True)]
    )
    frontend.add_extra_js_url(hass, f"{path}/ventbox-card.js")


def control_enabled(entry):
    """Keep automatic control for legacy units and honor the earlier preview option."""
    return entry is not None and entry.data.get(
        "control_enabled", entry.data.get("master_rtu", True)
    )


def connection_lock(hass, data):
    endpoint = (data["host"], data["port"])
    locks = hass.data.setdefault(DOMAIN, WeakValueDictionary())
    return locks.setdefault(endpoint, asyncio.Lock())


def client_for(hass, data, *, write_guard=None):
    return Ventbox(
        data["host"],
        data["port"],
        data["unit_id"],
        connection_lock(hass, data),
        write_guard=write_guard,
    )


class Coordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(seconds=30),
        )
        # A reconfiguration must never grant new permissions to the old connection.
        self._configured_data = dict(entry.data)
        self.device = client_for(hass, entry.data, write_guard=self.require_control)
        self.read_web = entry.data.get("read_web", True)
        self.firmware_version = None
        self.airflow = DataUpdateCoordinator(
            hass,
            _LOGGER,
            name=f"{DOMAIN} airflow",
            config_entry=entry,
            update_interval=timedelta(
                seconds=entry.data.get("airflow_interval", DEFAULT_AIRFLOW_INTERVAL)
            ),
            update_method=self._async_update_airflow,
        )

    @property
    def can_control(self):
        entry = self.config_entry
        return (
            control_enabled(entry)
            and entry.data == self._configured_data
            and getattr(entry, "runtime_data", None) is self
        )

    def require_control(self):
        if not self.can_control:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key=(
                    "connection_changed"
                    if control_enabled(self.config_entry)
                    else "control_disabled"
                ),
            )

    async def _async_update_airflow(self):
        try:
            return await self.device.airflow_snapshot(self.config_entry.unique_id)
        except ProtocolError as exc:
            raise UpdateFailed(str(exc)) from exc

    async def _async_update_data(self):
        try:
            data = await self.device.snapshot(self.config_entry.unique_id)
        except ProtocolError as exc:
            raise UpdateFailed(str(exc)) from exc

        if self.read_web:
            data.update(await async_read_web_data(self.hass, self.config_entry.data))
        return data

    async def async_maintain_master_rtu(self):
        failed = False
        while True:
            try:
                async with self.device.identified(self.config_entry.unique_id):
                    # Reconfigure updates the entry before HA cancels this task.
                    if not self.can_control:
                        return
                    await self.device.coil(MASTER_RTU_COIL, True)
            except ProtocolError as exc:
                if not failed:
                    _LOGGER.warning(
                        "Cannot send MasterRTU for %s: %s", self.config_entry.title, exc
                    )
                failed = True
            else:
                failed = False
            await asyncio.sleep(MASTER_RTU_INTERVAL)


async def async_setup_entry(hass, entry):
    coordinator = Coordinator(hass, entry)
    entry.async_on_unload(coordinator.device.client.close)
    await coordinator.async_config_entry_first_refresh()
    if coordinator.read_web:
        coordinator.firmware_version = await async_read_firmware(
            hass, entry.data["host"]
        )
    await coordinator.airflow.async_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    if coordinator.can_control:
        entry.async_create_background_task(
            hass, coordinator.async_maintain_master_rtu(), f"{DOMAIN} MasterRTU"
        )
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
