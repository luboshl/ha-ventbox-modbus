"""Exercise config flows, services and recovery in a real HA Core instance."""

import asyncio
import os
import shutil
import struct
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

import probatio
from homeassistant import bootstrap
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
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

    async def test_lifecycle(self):
        form = await self.hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "user"}
        )
        self.assertEqual(form["type"], "form")
        fields = probatio.to_field_list(
            form["data_schema"], custom_serializer=cv.custom_serializer
        )
        unit_id = next(field for field in fields if field["name"] == "unit_id")
        self.assertEqual(unit_id["selector"]["number"]["mode"], "box")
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
        self.assertEqual(self.sim.writes, [])

    async def test_commands(self):
        await self.setup_unit()
        for value in (10.5, 101):
            with self.assertRaises((HomeAssistantError, ValueError)):
                await self.service("number", "set_value", "demand", value=value)
        self.assertEqual(self.sim.writes, [])
        await self.service("number", "set_value", "demand", value=24)
        self.assertEqual(self.sim.holding[106], 24)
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
        self.assertEqual(self.sim.writes.count((5, 1)), 2)
        writes = list(self.sim.writes)
        await self.hass.config_entries.async_reload(self.entry.entry_id)
        self.assertEqual(writes, self.sim.writes)
        self.assertEqual(self.state("number", "demand"), "24")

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
