"""Exercise config flows, services and recovery in a real HA Core instance."""

import asyncio
import os
import shutil
import struct
import tempfile
import unittest
from contextlib import ExitStack, asynccontextmanager
from pathlib import Path
from unittest.mock import patch

import probatio
from aiohttp import web
from aiohttp.test_utils import TestServer
from homeassistant import bootstrap
from homeassistant.const import MAX_LENGTH_STATE_STATE, EntityCategory
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.runner import RuntimeConfig
from simulator import Simulator

DOMAIN = "ventbox_modbus"


class IntegrationTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        config = Path(self.tmp.name)
        shutil.copytree(
            Path(__file__).resolve().parents[1] / "custom_components",
            config / "custom_components",
        )
        (config / "configuration.yaml").write_text("homeassistant:\n  time_zone: UTC\n")
        # Core installs process-wide hooks once per interpreter in production.
        with ExitStack() as hooks:
            for name in ("block_async_io", "block_shared_serial"):
                if module := getattr(bootstrap, name, None):
                    hooks.enter_context(patch.object(module, "enable"))
            self.hass = await bootstrap.async_setup_hass(
                RuntimeConfig(str(config), skip_pip=True)
            )
        self.addAsyncCleanup(self.hass.async_stop)
        await self.hass.async_start()
        self.sim = Simulator()
        port = await self.sim.start()
        self.addCleanup(self.sim.server.close)
        self.data = {"host": "127.0.0.1", "port": port, "unit_id": 3, "airflow": True}

    async def flow(self, source="user", data=None, entry=None):
        ctx = {"source": source}
        if entry:
            ctx["entry_id"] = entry.entry_id
        flows = self.hass.config_entries.flow
        result = await flows.async_init(DOMAIN, context=ctx)
        return await flows.async_configure(result["flow_id"], data or self.data)

    def entity_id(self, key):
        registry = er.async_get(self.hass)
        return registry.async_get_entity_id(
            key[0], DOMAIN, f"{self.entry.unique_id}_{key[1]}"
        )

    def state(self, platform, key):
        return self.hass.states.get(self.entity_id((platform, key))).state

    def command_writes(self):
        return [write for write in self.sim.writes if write != (5, 31)]

    async def service(self, platform, action, key, **fields):
        await self.hass.services.async_call(
            platform,
            action,
            {
                "entity_id": self.entity_id((platform, key)),
                **fields,
            },
            blocking=True,
        )

    async def setup_unit(self):
        result = await self.flow()
        self.assertEqual(result["type"], "create_entry", result)
        self.entry = result["result"]
        await self.hass.async_block_till_done()
        self.assertEqual(self.entry.state.value, "loaded")

    async def test_device_entity_categories(self):
        await self.setup_unit()
        registry = er.async_get(self.hass)
        expected = {
            EntityCategory.CONFIG: {"button": ("sync_clock", "restart")},
            EntityCategory.DIAGNOSTIC: {
                "sensor": ("serial", "error_code", "fault_log", "ai1", "ai2"),
                "binary_sensor": (
                    "di1", "di2", "di3", "clock_pulse", "restart_pulse", "master"
                ),
            },
            None: {
                "number": ("demand", "co2_input", "rh_input", "tvoc_input", "radon_input"),
                "switch": ("overpressure",),
                "sensor": ("output", "m1_speed", "m2_power", "filter_condition"),
                "binary_sensor": ("bypass", "filter_alert", "defrost"),
            },
        }
        for category, platforms in expected.items():
            for platform, keys in platforms.items():
                for key in keys:
                    with self.subTest(platform=platform, key=key):
                        entity = registry.async_get(self.entity_id((platform, key)))
                        self.assertEqual(entity.entity_category, category)

    async def test_entity_id_uses_device_without_area(self):
        # Introduce the demand register only after the device has an area.
        with patch(
            "custom_components.ventbox_modbus.number.SETTINGS",
            {107: ("co2_input", 400, 2000, "ppm")},
        ):
            await self.setup_unit()
        registry = er.async_get(self.hass)
        key = ("number", "demand")
        self.assertIsNone(self.entity_id(key))
        existing = self.entity_id(("number", "co2_input"))
        device_id = registry.async_get(existing).device_id
        area = ar.async_get(self.hass).async_get_or_create("Hallway")
        dr.async_get(self.hass).async_update_device(
            device_id, area_id=area.id, name_by_user="Ventbox Upstairs"
        )
        await self.hass.config_entries.async_reload(self.entry.entry_id)
        await self.hass.async_block_till_done()
        self.assertEqual(
            self.entity_id(key), "number.ventbox_upstairs_target_ventilation_level"
        )
        self.assertEqual(self.entity_id(("number", "co2_input")), existing)
        self.assertEqual(
            registry.async_regenerate_entity_id(registry.async_get(existing)),
            existing.replace("number.ventbox_", "number.ventbox_upstairs_"),
        )

    async def test_lifecycle(self):
        form = await self.hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "user"}
        )
        self.assertEqual(form["type"], "form")
        fields = probatio.to_field_list(
            form["data_schema"], custom_serializer=cv.custom_serializer
        )
        self.assertNotIn("room_probes", {field["name"] for field in fields})
        self.assertNotIn("radon_probes", {field["name"] for field in fields})
        self.assertNotIn("external_control", {field["name"] for field in fields})
        control = next(field for field in fields if field["name"] == "control_enabled")
        self.assertIs(control["default"], False)
        unit_id = next(field for field in fields if field["name"] == "unit_id")
        self.assertEqual(unit_id["selector"]["number"]["mode"], "box")
        interval = next(
            field for field in fields if field["name"] == "airflow_interval"
        )
        self.assertEqual(interval["default"], 5)
        self.assertEqual(interval["selector"]["number"]["mode"], "box")
        for value in (0, 61):
            with self.assertRaises(probatio.Invalid):
                form["data_schema"]({**self.data, "airflow_interval": value})
        invalid = await self.flow(data={**self.data, "airflow_interval": 1.5})
        self.assertEqual(
            invalid["errors"]["airflow_interval"], "invalid_airflow_interval"
        )
        invalid_unit_id = await self.flow(data={**self.data, "unit_id": 3.5})
        self.assertEqual(invalid_unit_id["errors"]["unit_id"], "invalid_unit_id")
        await self.setup_unit()
        self.assertEqual(self.state("sensor", "te1"), "-2.3")
        self.assertEqual(self.state("sensor", "m1_mass"), "0")
        self.assertEqual((await self.flow())["reason"], "already_configured")
        ids = self.entity_id(("sensor", "te1"))
        self.sim.inputs[100] += 1
        self.assertEqual(
            (await self.flow("reconfigure", entry=self.entry))["reason"], "wrong_device"
        )
        self.sim.inputs[100] -= 1
        result = await self.flow("reconfigure", {**self.data, "unit_id": 4}, self.entry)
        self.assertEqual(result["reason"], "reconfigure_successful")
        await self.hass.async_block_till_done()
        self.assertEqual(self.entry.data["unit_id"], 4)
        self.assertEqual(self.entity_id(("sensor", "te1")), ids)
        coordinator = self.entry.runtime_data
        self.sim.missing.add((4, 124))
        await coordinator.async_refresh()
        self.assertEqual(self.state("sensor", "m1_temp"), "unavailable")
        self.assertEqual(self.state("sensor", "power"), "9")
        self.sim.online = False
        await coordinator.async_refresh()
        self.assertEqual(self.state("sensor", "power"), "unavailable")
        self.sim.online = True
        self.sim.missing.clear()
        self.sim.inputs[116] = 21
        await coordinator.async_refresh()
        self.assertEqual(self.state("sensor", "power"), "21")
        self.assertEqual(self.state("sensor", "m1_temp"), "0.0")
        self.assertEqual(self.command_writes(), [])

    async def test_airflow_polling(self):
        self.data.update(airflow_interval=1, airflow=False, control_enabled=True)
        await self.setup_unit()
        await asyncio.wait_for(self.sim.master_signal.wait(), 2)
        coordinator = self.entry.runtime_data
        self.assertEqual(coordinator.update_interval.total_seconds(), 30)
        self.assertEqual(coordinator.airflow.update_interval.total_seconds(), 1)
        keys = ("output", "m1_output", "m2_output", "m1_speed", "m2_speed")
        self.assertEqual([self.state("sensor", key) for key in keys], ["0"] * 5)
        self.sim.reads.clear()
        self.sim.inputs.update({address: address - 100 for address in range(116, 122)})
        with patch("custom_components.ventbox_modbus.async_read_web_data") as web_read:
            async with asyncio.timeout(3):
                while self.state("sensor", "output") != "17":
                    await asyncio.sleep(0.05)
            web_read.assert_not_awaited()
        self.assertEqual(
            [self.state("sensor", key) for key in keys], ["17", "18", "19", "20", "21"]
        )
        self.assertEqual(self.state("sensor", "power"), "9")
        self.assertEqual(self.sim.reads, [(4, 100, 1), (4, 117, 5)])
        self.assertTrue(
            await self.hass.config_entries.async_unload(self.entry.entry_id)
        )
        self.sim.reads.clear()
        await asyncio.sleep(1.2)
        self.assertEqual(self.sim.reads, [])

    async def test_airflow_interval_reconfigure_and_legacy_entry(self):
        self.data["control_enabled"] = True
        await self.setup_unit()
        self.assertEqual(self.entry.data["airflow_interval"], 5)
        original_id = self.entity_id(("sensor", "output"))
        legacy = dict(self.entry.data)
        del legacy["airflow_interval"]
        self.hass.config_entries.async_update_entry(self.entry, data=legacy)
        await self.hass.config_entries.async_reload(self.entry.entry_id)
        self.assertEqual(
            self.entry.runtime_data.airflow.update_interval.total_seconds(), 5
        )
        result = await self.flow(
            "reconfigure", {**self.data, "airflow_interval": 60}, self.entry
        )
        self.assertEqual(result["reason"], "reconfigure_successful")
        await self.hass.async_block_till_done()
        self.assertEqual(self.entity_id(("sensor", "output")), original_id)
        coordinator = self.entry.runtime_data
        self.assertEqual(coordinator.airflow.update_interval.total_seconds(), 60)
        self.sim.inputs.update({116: 22, 117: 42, 122: 45})
        self.sim.reads.clear()
        await coordinator.async_refresh()
        self.assertEqual(self.state("sensor", "power"), "22")
        self.assertEqual(self.state("sensor", "m1_rh"), "45")
        self.assertEqual(self.state("sensor", "output"), "0")
        for fc, address, count in self.sim.reads:
            if fc == 4:
                self.assertTrue(address + count <= 117 or address >= 122)
        await self.service("number", "set_value", "demand", value=35)
        self.assertEqual(self.state("sensor", "output"), "42")

    async def test_airflow_recovery(self):
        await self.setup_unit()
        airflow = self.entry.runtime_data.airflow
        self.sim.inputs[117] = 45
        self.sim.missing.add((4, 120))
        await airflow.async_refresh()
        self.assertEqual(self.state("sensor", "output"), "45")
        self.assertEqual(self.state("sensor", "m1_speed"), "unavailable")
        self.sim.inputs[100] += 1
        await airflow.async_refresh()
        self.assertEqual(self.state("sensor", "output"), "unavailable")
        self.assertEqual(self.state("sensor", "power"), "9")
        self.sim.inputs[100] -= 1
        self.sim.missing.clear()
        await airflow.async_refresh()
        self.assertEqual(self.state("sensor", "output"), "45")
        self.assertEqual(self.state("sensor", "m1_speed"), "0")

    async def test_removed_clock_sensors(self):
        await self.setup_unit()
        registry = er.async_get(self.hass)
        removed_keys = (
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
        for key in removed_keys:
            self.assertIsNone(self.entity_id(("sensor", key)))
            registry.async_get_or_create(
                "sensor",
                DOMAIN,
                f"{self.entry.unique_id}_{key}",
                config_entry=self.entry,
                suggested_object_id=f"renamed_clock_{key}",
                disabled_by=er.RegistryEntryDisabler.USER,
            )

        self.assertTrue(
            await self.hass.config_entries.async_reload(self.entry.entry_id)
        )
        for key in removed_keys:
            self.assertIsNone(self.entity_id(("sensor", key)))
        for table, addresses in (("ir", range(128, 134)), ("hr", range(100, 106))):
            for address in addresses:
                self.assertNotIn((table, address), self.entry.runtime_data.data)

    async def test_read_only(self):
        self.sim.holding.update({106: 42, 107: 600, 108: 50, 109: 2, 110: 100})
        await self.setup_unit()
        self.assertEqual(self.state("sensor", "te1"), "-2.3")
        self.assertEqual(self.state("binary_sensor", "master"), "off")
        numbers = ("demand", "co2_input", "rh_input", "tvoc_input", "radon_input")
        for key, value in zip(numbers, self.sim.holding.values(), strict=True):
            self.assertEqual(self.state("number", key), str(value))
            with self.assertRaises(HomeAssistantError) as error:
                await self.service("number", "set_value", key, value=value + 1)
            self.assertEqual(error.exception.translation_domain, DOMAIN)
            self.assertEqual(error.exception.translation_key, "control_disabled")

        with self.assertRaises(HomeAssistantError) as error:
            await self.service("number", "set_value", "demand", value=19.5)
        self.assertEqual(error.exception.translation_key, "control_disabled")

        for platform, action, key in (
            ("switch", "turn_on", "overpressure"),
            ("button", "press", "sync_clock"),
            ("button", "press", "restart"),
        ):
            self.assertEqual(self.state(platform, key), "unavailable")
            # HA may skip unavailable entities or reject the service call.
            try:
                await self.service(platform, action, key)
            except HomeAssistantError:
                pass
        self.assertEqual(self.sim.writes, [])

    async def test_pending_command_becomes_read_only(self):
        self.data["control_enabled"] = True
        await self.setup_unit()
        await asyncio.wait_for(self.sim.master_signal.wait(), 2)
        device = self.entry.runtime_data.device
        original = device.set_ventilation_demand

        async def disable_before_write(value):
            self.hass.config_entries.async_update_entry(
                self.entry, data={**self.entry.data, "control_enabled": False}
            )
            await original(value)

        with (
            patch.object(device, "set_ventilation_demand", disable_before_write),
            self.assertRaises(HomeAssistantError) as error,
        ):
            await self.service("number", "set_value", "demand", value=35)
        self.assertEqual(error.exception.translation_key, "control_disabled")
        self.assertEqual(self.command_writes(), [])

    async def test_control_waits_for_current_connection(self):
        await self.setup_unit()
        other = Simulator()
        other_port = await other.start()
        self.addCleanup(other.server.close)
        entries = self.hass.config_entries
        unload = entries.async_unload_platforms
        started = asyncio.Event()
        resume = asyncio.Event()

        async def delayed_unload(manager, entry, platforms):
            started.set()
            await asyncio.wait_for(resume.wait(), 3)
            return await unload(entry, platforms)

        # Enable control on the current endpoint, then move the same serial.
        for port in (self.data["port"], other_port):
            started.clear()
            resume.clear()
            with patch.object(type(entries), "async_unload_platforms", delayed_unload):
                result = await self.flow(
                    "reconfigure",
                    {**self.data, "port": port, "control_enabled": True},
                    self.entry,
                )
                self.assertEqual(result["reason"], "reconfigure_successful")
                await asyncio.wait_for(started.wait(), 2)
                try:
                    with self.assertRaises(HomeAssistantError):
                        await self.service("number", "set_value", "demand", value=29)
                finally:
                    resume.set()
                    await self.hass.async_block_till_done()
            self.assertEqual(self.command_writes(), [])
            self.assertNotIn((6, 106), other.writes)

        await self.service("number", "set_value", "demand", value=30)
        self.assertEqual(other.holding[106], 30)
        self.assertEqual(self.command_writes(), [])

    async def test_commands(self):
        self.data["control_enabled"] = True
        await self.setup_unit()
        for value in (10.5, 101):
            with self.assertRaises((HomeAssistantError, ValueError)):
                await self.service("number", "set_value", "demand", value=value)
        self.assertEqual(self.command_writes(), [])
        await self.service("number", "set_value", "demand", value=24)
        self.assertEqual(self.sim.holding[106], 24)
        self.assertEqual(self.command_writes(), [(6, 106)])
        await self.service("number", "set_value", "co2_input", value=900)
        self.assertEqual(self.sim.holding[107], 900)
        self.assertEqual(self.command_writes()[-1], (16, 107))
        await self.service("switch", "turn_on", "overpressure")
        self.assertTrue(self.sim.coils[2])
        await self.service("button", "press", "sync_clock")
        self.assertFalse(self.sim.coils[0])
        await self.service("button", "press", "restart")
        self.sim.drop_write = True
        with self.assertRaises(HomeAssistantError):
            await self.service("button", "press", "restart")
        self.sim.drop_write = False
        self.sim.ignore_write = True
        with self.assertRaises(HomeAssistantError):
            await self.service("number", "set_value", "demand", value=33)
        self.assertEqual(self.command_writes().count((5, 1)), 2)
        writes = self.command_writes()
        await self.hass.config_entries.async_reload(self.entry.entry_id)
        self.assertEqual(writes, self.command_writes())
        self.assertEqual(self.state("number", "demand"), "24")

    async def test_master_rtu_lifecycle(self):
        interval = 0.05
        with patch("custom_components.ventbox_modbus.MASTER_RTU_INTERVAL", interval):
            self.data["control_enabled"] = True
            await self.setup_unit()
            await asyncio.wait_for(self.sim.master_signal.wait(), 2)
            self.sim.master_signal.clear()
            await asyncio.wait_for(self.sim.master_signal.wait(), 2)
            self.assertTrue(self.sim.coils[31])

            self.assertTrue(
                await self.hass.config_entries.async_reload(self.entry.entry_id)
            )
            self.sim.master_signal.clear()
            await asyncio.wait_for(self.sim.master_signal.wait(), 2)
            self.assertEqual(self.command_writes(), [])

            self.assertTrue(
                await self.hass.config_entries.async_unload(self.entry.entry_id)
            )
            writes = list(self.sim.writes)
            await asyncio.sleep(interval * 3)
            self.assertEqual(self.sim.writes, writes)

    async def test_master_rtu_reconfigure(self):
        interval = 0.05
        with patch("custom_components.ventbox_modbus.MASTER_RTU_INTERVAL", interval):
            await self.setup_unit()
            self.assertIs(self.entry.data["control_enabled"], False)
            await asyncio.sleep(interval * 3)
            self.assertEqual(self.sim.writes, [])

            for enabled in (True, False):
                result = await self.flow(
                    "reconfigure", {**self.data, "control_enabled": enabled}, self.entry
                )
                self.assertEqual(result["reason"], "reconfigure_successful")
                await self.hass.async_block_till_done()
                self.assertIs(self.entry.data["control_enabled"], enabled)
                self.assertEqual(
                    self.state("switch", "overpressure"),
                    "off" if enabled else "unavailable",
                )
                if enabled:
                    await asyncio.wait_for(self.sim.master_signal.wait(), 2)
                    await self.service("number", "set_value", "demand", value=35)

            writes = list(self.sim.writes)
            self.assertEqual(self.state("number", "demand"), "35")
            with self.assertRaises(HomeAssistantError):
                await self.service("number", "set_value", "demand", value=36)
            await asyncio.sleep(interval * 3)
            self.assertEqual(self.sim.writes, writes)
            await self.flow("reconfigure", {**self.data, "airflow": False}, self.entry)
            await self.hass.async_block_till_done()
            self.assertIs(self.entry.data["control_enabled"], False)
            await asyncio.sleep(interval * 3)
            self.assertEqual(self.sim.writes, writes)

    async def test_disable_control_offline(self):
        interval = 0.05
        with patch("custom_components.ventbox_modbus.MASTER_RTU_INTERVAL", interval):
            self.data["control_enabled"] = True
            await self.setup_unit()
            await asyncio.wait_for(self.sim.master_signal.wait(), 2)
            self.sim.online = False
            await self.entry.runtime_data.async_refresh()
            self.assertEqual(self.state("sensor", "power"), "unavailable")
            writes = list(self.sim.writes)
            disabled = {**self.data, "control_enabled": False}
            result = await self.flow("reconfigure", disabled, self.entry)
            self.assertEqual(result["reason"], "reconfigure_successful")
            await self.hass.async_block_till_done()
            self.assertIs(self.entry.data["control_enabled"], False)

            # Re-enabling and unrelated edits still require a verified connection.
            for data in (self.data, {**disabled, "airflow": False}):
                result = await self.flow("reconfigure", data, self.entry)
                self.assertEqual(result["errors"]["base"], "cannot_connect")
                self.assertIs(self.entry.data["control_enabled"], False)

            self.sim.online = True
            await self.hass.config_entries.async_reload(self.entry.entry_id)
            self.assertEqual(self.state("sensor", "power"), "9")
            with self.assertRaises(HomeAssistantError):
                await self.service("number", "set_value", "demand", value=35)
            await asyncio.sleep(interval * 3)
            self.assertEqual(self.sim.writes, writes)

    async def test_disable_control_offline_legacy_and_connection_changes(self):
        await self.setup_unit()
        legacy = dict(self.entry.data)
        del legacy["control_enabled"]
        self.hass.config_entries.async_update_entry(self.entry, data=legacy)
        await self.hass.config_entries.async_reload(self.entry.entry_id)
        await asyncio.wait_for(self.sim.master_signal.wait(), 2)
        self.sim.online = False
        disabled = {**self.data, "control_enabled": False}
        for change in ({"host": "127.0.0.2"}, {"port": 1}, {"unit_id": 4}):
            with self.subTest(change=change):
                result = await self.flow(
                    "reconfigure", {**disabled, **change}, self.entry
                )
                self.assertEqual(result["errors"]["base"], "cannot_connect")
                self.assertEqual(self.entry.data, legacy)

        with patch("custom_components.ventbox_modbus.config_flow.client_for") as client:
            result = await self.flow("reconfigure", disabled, self.entry)
            client.assert_not_called()
        self.assertEqual(result["reason"], "reconfigure_successful")
        self.assertIs(self.entry.data["control_enabled"], False)
        await self.hass.async_block_till_done()

    async def test_master_rtu_stops_before_unload_finishes(self):
        self.data["control_enabled"] = True
        with patch("custom_components.ventbox_modbus.MASTER_RTU_INTERVAL", 0.05):
            await self.setup_unit()
            await asyncio.wait_for(self.sim.master_signal.wait(), 2)
            device = self.entry.runtime_data.device
            identified = device.identified
            entries = self.hass.config_entries
            unload = entries.async_unload_platforms
            started = asyncio.Event()
            resume = asyncio.Event()
            finished = asyncio.Event()

            @asynccontextmanager
            async def pending_attempt(expected):
                # Pause before taking the shared lock so reconfigure can save the change.
                started.set()
                await asyncio.wait_for(resume.wait(), 2)
                async with identified(expected):
                    yield
                finished.set()

            async def delayed_unload(manager, entry, platforms):
                resume.set()
                await asyncio.wait_for(finished.wait(), 2)
                return await unload(entry, platforms)

            with (
                patch.object(device, "identified", pending_attempt),
                patch.object(type(entries), "async_unload_platforms", delayed_unload),
            ):
                await asyncio.wait_for(started.wait(), 2)
                writes = list(self.sim.writes)
                result = await self.flow(
                    "reconfigure", {**self.data, "control_enabled": False}, self.entry
                )
                self.assertEqual(result["reason"], "reconfigure_successful")
                await self.hass.async_block_till_done()
                self.assertTrue(finished.is_set())
                self.assertEqual(self.sim.writes, writes)

    async def test_master_rtu_legacy_entry(self):
        await self.setup_unit()
        legacy = dict(self.entry.data)
        del legacy["control_enabled"]
        legacy["external_control"] = False  # Ignored by previous releases.
        self.hass.config_entries.async_update_entry(self.entry, data=legacy)
        await self.hass.config_entries.async_reload(self.entry.entry_id)
        await asyncio.wait_for(self.sim.master_signal.wait(), 2)

        result = await self.flow(
            "reconfigure", {**self.data, "airflow": False}, self.entry
        )
        self.assertEqual(result["reason"], "reconfigure_successful")
        await self.hass.async_block_till_done()
        self.assertIs(self.entry.data["control_enabled"], True)

    async def test_commands_require_the_identified_connection(self):
        self.data["control_enabled"] = True
        await self.setup_unit()
        device = self.entry.runtime_data.device
        from custom_components.ventbox_modbus.protocol import ProtocolError

        async with device.identified(self.entry.unique_id):
            device.client.close()
            with self.assertRaises(ProtocolError):
                await device.set_ventilation_demand(24)
        self.assertEqual(self.command_writes(), [])

        self.sim.inputs[100] += 1
        with self.assertRaises(HomeAssistantError):
            await self.service("number", "set_value", "demand", value=24)
        self.assertEqual(self.command_writes(), [])
        self.sim.inputs[100] -= 1
        await self.entry.runtime_data.async_refresh()
        await self.service("number", "set_value", "demand", value=24)
        self.assertEqual(self.command_writes(), [(6, 106)])

    async def test_read_only_waits_for_pulse_on_previous_endpoint(self):
        self.data["control_enabled"] = True
        await self.setup_unit()
        device = self.entry.runtime_data.device
        pulse_started = asyncio.Event()
        coil = device.coil

        async def record_coil(address, value):
            await coil(address, value)
            if address == 0 and value:
                pulse_started.set()

        other = Simulator()
        port = await other.start()
        self.addCleanup(other.server.close)
        with patch.object(device, "coil", record_coil):
            task = asyncio.create_task(self.service("button", "press", "sync_clock"))
            await asyncio.wait_for(pulse_started.wait(), 2)
            result = await self.flow(
                "reconfigure",
                {**self.data, "port": port, "control_enabled": False},
                self.entry,
            )
            self.assertEqual(result["reason"], "reconfigure_successful")
            self.assertFalse(self.sim.coils[0])
            await task
        await self.hass.async_block_till_done()
        self.assertEqual(other.writes, [])

    async def test_cancel_during_clock_pulse(self):
        self.data["control_enabled"] = True
        await self.setup_unit()
        device = self.entry.runtime_data.device
        acknowledged = asyncio.Event()
        coil = device.coil

        async def record_coil(address, value):
            await coil(address, value)
            if address == 0 and value:
                acknowledged.set()

        with patch.object(device, "coil", record_coil):
            task = asyncio.create_task(self.service("button", "press", "sync_clock"))
            await asyncio.wait_for(acknowledged.wait(), timeout=5)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        self.assertFalse(self.sim.coils[0])

    async def test_web_preheat_and_reconfigure(self):
        requests = []
        payload = {"wwwpred": "1", "wAM": "0", "wFiltr": "1"}
        pages = {
            "/readTitVerIndex": {"oVersion": "V2.500"},
            "/readDataIndex": payload,
            "/readDataInfo": {"wProcPred": " 0", "wFiltr": "42"},
            "/readDataInfohc": {"wTempOut": "-3.5", "wTempExch": "0", "wCPower": "0"},
            "/readDataInfolog": {"wActErr": "", "wNum1": "4", "wDesc1": "Motor fault"},
        }

        async def handler(request):
            requests.append(request.path)
            if request.path not in pages:
                raise web.HTTPNotFound()
            return web.json_response(pages[request.path], content_type="text/html")

        app = web.Application()
        app.router.add_get("/{page}", handler)
        async with TestServer(app) as server:
            with patch("custom_components.ventbox_modbus.firmware.WEB_PORT", server.port):
                await self.setup_unit()
                self.assertEqual(self.state("binary_sensor", "preheat"), "on")
                self.assertEqual(self.state("binary_sensor", "manual_mode"), "off")
                self.assertEqual(self.state("binary_sensor", "filter_alert"), "on")
                for key, expected in {
                    "preheat_output": 0, "filter_condition": 42,
                    "outdoor_exchanger": -3.5, "indoor_exchanger": 0, "hc_output": 0,
                }.items():
                    self.assertEqual(float(self.state("sensor", key)), expected)
                self.assertEqual(self.state("sensor", "m1_power"), "unavailable")
                self.assertEqual(self.state("sensor", "fault_log"), "Motor fault")
                self.assertNotIn("/readDataInfosenz", requests)
                self.assertNotIn("/readDataInforad", requests)
                self.assertEqual(len(requests), len(set(requests)))
                for value, expected in [("0", "off"), ("?", "unavailable"), (1, "on")]:
                    payload["wwwpred"] = value
                    await self.entry.runtime_data.async_refresh()
                    self.assertEqual(self.state("binary_sensor", "preheat"), expected)
                    self.assertEqual(self.state("sensor", "power"), "9")

                requests.clear()
                await self.flow("reconfigure", {**self.data, "read_web": False}, self.entry)
                await self.hass.async_block_till_done()
                await self.entry.runtime_data.async_refresh()
                self.assertEqual(requests, [])
                self.assertEqual(self.state("binary_sensor", "preheat"), "unavailable")
                self.assertEqual(self.state("sensor", "power"), "9")

    async def test_web_response_limit_and_fault_history(self):
        long_message = "A" * (MAX_LENGTH_STATE_STATE + 1)
        fault_log = {"wDesc1": long_message}
        index_body = b'{"wwwpred":"1"}'
        limit = 512

        async def handler(request):
            if request.path == "/readDataInfolog":
                return web.json_response(fault_log)
            if request.path == "/readDataIndex":
                response = web.StreamResponse()
                await response.prepare(request)
                await response.write(index_body)
                await response.write_eof()
                return response
            raise web.HTTPNotFound()

        app = web.Application()
        app.router.add_get("/{page}", handler)
        async with TestServer(app) as server:
            with patch.multiple(
                "custom_components.ventbox_modbus.firmware",
                WEB_PORT=server.port,
                MAX_WEB_RESPONSE_BYTES=limit,
            ):
                index_body = index_body.ljust(limit)
                await self.setup_unit()
                self.assertEqual(self.state("binary_sensor", "preheat"), "on")
                state = self.hass.states.get(self.entity_id(("sensor", "fault_log")))
                self.assertEqual(state.state, long_message[:MAX_LENGTH_STATE_STATE])
                self.assertEqual(state.attributes["history"][0]["description"], long_message)

                index_body += b" "
                await self.entry.runtime_data.async_refresh()
                self.assertEqual(self.state("binary_sensor", "preheat"), "unavailable")
                self.assertEqual(self.state("sensor", "power"), "9")

                index_body = b'{"wwwpred":"0"}'
                fault_log["wActErr"] = "Active fault"
                await self.entry.runtime_data.async_refresh()
                self.assertEqual(self.state("binary_sensor", "preheat"), "off")
                self.assertEqual(self.state("sensor", "fault_log"), "Active fault")

    async def test_device_metadata(self):
        self.sim.inputs[100] = 49
        await self.setup_unit()
        registry = dr.async_get(self.hass)
        entities = er.async_get(self.hass)
        serial_entity = self.entity_id(("sensor", "serial"))
        device_id = entities.async_get(serial_entity).device_id
        registry.async_update_device(device_id, serial_number="00049")

        payload = '{"oVersion": "ver V2.500"}'

        async def version(_request):
            return web.Response(text=payload, content_type="text/html")

        app = web.Application()
        app.router.add_get("/readTitVerIndex", version)
        async with TestServer(app) as server:
            with patch(
                "custom_components.ventbox_modbus.firmware.WEB_PORT", server.port
            ):
                self.assertTrue(
                    await self.hass.config_entries.async_reload(self.entry.entry_id)
                )
                self.assertEqual(self.entity_id(("sensor", "serial")), serial_entity)
                self.assertEqual(entities.async_get(serial_entity).device_id, device_id)
                updated = registry.async_get(device_id)
                self.assertEqual(updated.serial_number, "49")
                self.assertEqual(updated.sw_version, "V2.500")
                self.assertEqual(self.hass.states.get(serial_entity).state, "49")

                payload = "<html>Unavailable</html>"
                self.assertTrue(
                    await self.hass.config_entries.async_reload(self.entry.entry_id)
                )
                self.assertEqual(registry.async_get(device_id).sw_version, "V2.500")
                self.assertEqual(self.state("sensor", "te1"), "-2.3")

    @unittest.skipUnless(
        os.getenv("VENTBOX_TEST_HOST"), "optional read-only hardware test"
    )
    async def test_hardware(self):
        online = True

        async def relay(reader, writer):
            remote = None
            try:
                source, remote = await asyncio.open_connection(
                    os.environ["VENTBOX_TEST_HOST"], 502
                )
                while online:
                    header = await reader.readexactly(7)
                    size = struct.unpack(">H", header[4:6])[0] - 1
                    payload = await reader.readexactly(size)
                    if not online or payload[0] not in (1, 3, 4):
                        break
                    remote.write(header + payload)
                    await remote.drain()
                    header = await source.readexactly(7)
                    response = await source.readexactly(
                        struct.unpack(">H", header[4:6])[0] - 1
                    )
                    writer.write(header + response)
                    await writer.drain()
            except (asyncio.IncompleteReadError, OSError):
                pass
            finally:
                if remote:
                    remote.close()
                writer.close()

        relay_server = await asyncio.start_server(relay, "127.0.0.1", 0)
        self.addCleanup(relay_server.close)
        self.data.update(port=relay_server.sockets[0].getsockname()[1])
        await self.setup_unit()
        for platform, key in [
            ("sensor", "serial"),
            ("sensor", "te1"),
            ("sensor", "output"),
            ("sensor", "m1_speed"),
            ("sensor", "m2_speed"),
            ("number", "demand"),
        ]:
            self.assertNotIn(self.state(platform, key), ("unavailable", "unknown"))
        await self.hass.config_entries.async_reload(self.entry.entry_id)
        self.assertEqual(self.state("sensor", "serial"), self.entry.unique_id)
        online = False
        await self.entry.runtime_data.async_refresh()
        self.assertEqual(self.state("sensor", "te1"), "unavailable")
        online = True
        await self.entry.runtime_data.async_refresh()
        self.assertNotIn(self.state("sensor", "te1"), ("unavailable", "unknown"))
