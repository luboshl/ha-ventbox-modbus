"""Small TCP fixture for the subset of Modbus used by the integration."""

import asyncio
import struct
from contextlib import suppress
from datetime import datetime


class Simulator:
    def __init__(self):
        self.serial = 54321
        self.inputs = {100: self.serial, 110: 65513, 116: 9}
        self.holding = {}
        self.coils = {}
        self.online = True
        self.missing = set()
        self.reads = []
        self.writes = []
        self.master_signal = asyncio.Event()
        self.drop_write = False
        self.ignore_write = False
        self.server = None

    async def start(self):
        self.server = await asyncio.start_server(self.serve, "127.0.0.1", 0)
        return self.server.sockets[0].getsockname()[1]

    async def serve(self, reader, writer):
        try:
            while True:
                transaction, protocol, length, unit = struct.unpack(
                    ">HHHB", await reader.readexactly(7)
                )
                request = await reader.readexactly(length - 1)
                fc, address, count = struct.unpack(">BHH", request[:5])
                if not self.online:
                    break
                if fc in (1, 3, 4):
                    self.reads.append((fc, address, count))
                    if any(
                        (fc, addr) in self.missing
                        for addr in range(address, address + count)
                    ):
                        response = bytes([fc + 128, 2])
                    elif fc == 1:
                        bits = sum(
                            bool(self.coils.get(address + i)) << i for i in range(count)
                        )
                        size = (count + 7) // 8
                        response = bytes([fc, size]) + bits.to_bytes(size, "little")
                    else:
                        table = self.holding if fc == 3 else self.inputs
                        values = [table.get(address + i, 0) for i in range(count)]
                        response = bytes([fc, count * 2]) + struct.pack(
                            f">{count}H", *values
                        )
                else:
                    self.writes.append((fc, address))
                    if fc == 16:
                        values = struct.unpack(f">{count}H", request[6:])
                        if not self.ignore_write:
                            self.holding.update(
                                {address + i: v for i, v in enumerate(values)}
                            )
                        response = request[:5]
                    elif fc == 6:
                        if not self.ignore_write:
                            self.holding[address] = count
                        response = request
                    elif fc == 5:
                        self.coils[address] = bool(count)
                        if address == 31 and count:
                            self.master_signal.set()
                        if address == 0 and count:
                            date = datetime(*(self.holding[i] for i in range(100, 106)))
                            self.inputs.update(
                                dict(enumerate(date.timetuple()[:6], 128))
                            )
                        if address == 1 and count:
                            self.coils[address] = False
                        response = request
                    else:
                        response = bytes([fc + 128, 1])
                    if self.drop_write:
                        break
                writer.write(
                    struct.pack(">HHHB", transaction, protocol, len(response) + 1, unit)
                    + response
                )
                await writer.drain()
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        finally:
            writer.close()
            with suppress(ConnectionResetError):
                await writer.wait_closed()
