"""Modbus TCP transport for the Ventbox V3 register map."""

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime
from time import monotonic

from pymodbus.client import AsyncModbusTcpClient
from pymodbus.exceptions import ModbusException

MASTER_RTU_COIL = 31
VENTILATION_DEMAND_REGISTER = 106
AIRFLOW_REGISTERS = range(117, 122)


class ProtocolError(Exception):
    """Communication failed or the device returned an unexpected response."""


class RegisterError(ProtocolError):
    """An address or function is unsupported."""


class Ventbox:
    def __init__(self, host, port, unit_id, lock, *, write_guard=None):
        self.client = AsyncModbusTcpClient(
            host, port=port, timeout=3, retries=0, reconnect_delay=0
        )
        self.unit_id = unit_id
        self.lock = lock
        self._write_guard = write_guard
        self._allow_reconnect = True

    async def request(self, method, address, **kwargs):
        try:
            if not self.client.connected:
                if not self._allow_reconnect:
                    raise ProtocolError("Connection to identified unit was lost")
                if not await self.client.connect():
                    raise ProtocolError("Connection failed")
            # Check each write, including later steps of a command queued before reload.
            if not method.startswith("read_"):
                if self._write_guard is None:
                    raise ProtocolError("This connection is read-only")
                self._write_guard()
            reply = await getattr(self.client, method)(
                address, device_id=self.unit_id, **kwargs
            )
        except (OSError, ModbusException, TimeoutError) as exc:
            self.client.close()
            # pymodbus can wrap task cancellation as a transport error.
            if asyncio.current_task().cancelling():
                raise asyncio.CancelledError from exc
            raise ProtocolError(str(exc)) from exc
        if reply.isError():
            if getattr(reply, "exception_code", None) in (1, 2):
                raise RegisterError(f"Unsupported {method} at {address}")
            raise ProtocolError(f"{method} at {address}: {reply}")
        return reply

    async def read(self, table, address, count):
        method = {
            "ir": "read_input_registers",
            "hr": "read_holding_registers",
            "co": "read_coils",
        }[table]
        for attempt in range(2):
            try:
                reply = await self.request(method, address, count=count)
                values = reply.bits[:count] if table == "co" else reply.registers
                if len(values) != count:
                    raise ProtocolError("Incomplete read")
                return values
            except RegisterError:
                raise
            except ProtocolError:
                if attempt:
                    raise
        raise AssertionError("Unreachable")

    async def identify(self):
        (serial,) = await self.read("ir", 100, 1)
        return str(serial)

    @asynccontextmanager
    async def identified(self, expected):
        """Keep a sequence of requests on the connection that supplied the serial."""
        async with self.lock:
            if await self.identify() != expected:
                raise ProtocolError("Unexpected Ventbox serial number")
            self._allow_reconnect = False
            try:
                yield
            finally:
                self._allow_reconnect = True

    async def group(self, result, table, start, count):
        try:
            values = await self.read(table, start, count)
        except RegisterError:
            if count > 1:
                mid = count // 2
                await self.group(result, table, start, mid)
                await self.group(result, table, start + mid, count - mid)
            return
        for offset, value in enumerate(values):
            result[table, start + offset] = value

    async def airflow_snapshot(self, expected):
        async with self.identified(expected):
            result = {}
            await self.group(
                result, "ir", AIRFLOW_REGISTERS.start, len(AIRFLOW_REGISTERS)
            )
            return result

    async def snapshot(self, expected):
        async with self.identified(expected):
            result = {("ir", 100): int(expected)}
            for table, start, count in (
                ("ir", 110, 7),
                ("ir", 122, 6),
                ("ir", 134, 1),
                ("ir", 170, 2),
                ("ir", 173, 3),
                ("hr", 106, 5),
                ("co", 0, 3),
                ("co", MASTER_RTU_COIL, 1),
            ):
                await self.group(result, table, start, count)
            return result

    async def coil(self, address, value):
        reply = await self.request("write_coil", address, value=value)
        if reply.address != address or reply.bits[:1] != [value]:
            raise ProtocolError("Unexpected coil acknowledgement")

    async def registers(self, address, values):
        reply = await self.request("write_registers", address, values=values)
        if reply.address != address or reply.count != len(values):
            raise ProtocolError("Unexpected register acknowledgement")
        if await self.read("hr", address, len(values)) != values:
            raise ProtocolError("Register readback mismatch")

    async def set_ventilation_demand(self, value):
        address = VENTILATION_DEMAND_REGISTER
        reply = await self.request("write_register", address, value=value)
        if reply.address != address or reply.registers != [value]:
            raise ProtocolError("Unexpected register acknowledgement")
        if await self.read("hr", address, 1) != [value]:
            raise ProtocolError("Register readback mismatch")

    async def pulse(self, address):
        if (await self.read("co", address, 1))[0]:
            raise ProtocolError("Command coil is already active")
        await self.coil(address, True)
        try:
            await asyncio.sleep(1)
        finally:
            if (await self.read("co", address, 1))[0]:
                await self.coil(address, False)

    async def set_clock(self, value):
        start = monotonic()
        await self.registers(
            100,
            [
                value.year,
                value.month,
                value.day,
                value.hour,
                value.minute,
                value.second,
            ],
        )
        await self.pulse(0)
        try:
            current = datetime(*await self.read("ir", 128, 6))
        except ValueError as exc:
            raise ProtocolError("Invalid clock readback") from exc
        if abs((current - value).total_seconds() - (monotonic() - start)) > 3:
            raise ProtocolError("Clock readback mismatch")
