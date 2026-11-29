# Register coverage and verification

The supplied [manufacturer workbook](MODBUS_V3_2025.xlsx) defines the register names and encoding. Compare the [searchable transcription](MODBUS_V3_2025.md) and the current [commissioning and software manual](https://licon.cz/getFile/id:474444/type:/CZ_VB_Uvedeni_do_provozu_Software.pdf), particularly the technician settings and motor/accessory information screens. The manual documents the network and RTU modes, motor variants and accessory IDs. It does not establish TCP forwarding of the accessory tables.

## Live observations

- VENTBOX 150 Thin, firmware 2.500, constant-flow motors, weekly program, automatic operation, external TCP/IP. The web UI configuration suffix agreed with IR100 across independent connections. The 16-bit serial is the identity for this integration. Uniqueness across all model families is unspecified.
- Wire addresses matched published numbers directly. Clock fields, five temperatures, efficiency, electrical power, motor readings, output unit and fault status were compared with the user interface. Signed temperatures use two's complement; negative decoding was exercised by simulation. The manufacturer gives no general missing-value sentinel. Zero can be a valid stopped-motor reading. Motor variant selection controls which measurements are exposed.
- All eleven holding registers were readable. FC16 followed by FC03 confirmed changes and restoration. Both with and without MasterRTU, the TCP register accepted writes. The CO₂ register initially contained zero, outside its documented user input range. The radon input accepts nonnegative signed 16-bit values; the manufacturer specifies no narrower ceiling. Control limits for the other inputs come from the workbook.
- Commanded ventilation demands of 30 and 65 were echoed while measured output and fan speed stayed at zero. Repeated FC05 writes to MasterRTU were tested at intervals within the documented 1–9 seconds. Its bit cleared after signalling stopped. Physical priority over the local program was not established. No background heartbeat is implemented. M1 overpressure was verified by bit readback only.
- Staged clock fields and pulse were tested. A requested 15-second offset could not be confirmed on the running clock. The final restoration check compared elapsed monotonic time with the device clock and verified the original holding and coil values. The action checks the six running clock fields and reports mismatch. The restart command was exercised only on a simulator, including a lost acknowledgement. No write is automatically retried.
- The air-quality and radon screens showed zero for all slots. A physical multisensor or radon probe could not be identified. The manual assigns multisensors RTU IDs 11–18, a manual controller ID 3 and radon probes IDs 10 and 20–23. A TCP request to ID 11 returned the main unit serial and register layout. No independent accessory address, data or write path could be verified. No accessory entities or speculative register writes are provided. The hourly radon value belongs to the probe's separate table.
- HA Core tests exercise a real config flow and entity platforms with a TCP simulator. A separate read-only hardware test uses a local relay to interrupt and restore the connection without changing ventilation. The tests check fresh readings after reload, surviving entity IDs, isolated missing registers, unavailable states and command error handling.

## Register map

IR denotes input register, HR holding register. Wire is the address sent in a verified request. Access lists observed functions except the explicitly simulated restart. Live verification applies to the unit above. An unspecified field in the workbook remains unspecified.

| Device | Table | Published | Wire | Workbook label | Encoding / scaling | Access | HA entity or action | Verification / limitation |
| --- | --- | ---: | ---: | --- | --- | --- | --- | --- |
| Unit | IR | 100 | 100 | Výrobní číslo jednotky | uint16; 0–65535 | FC04 | sensor | Read |
| Unit | IR | 110 | 110 | Te1 | int16; Te1 / 10 °C | FC04 | sensor | Read |
| Unit | IR | 111 | 111 | Te1p | int16; Te1p / 10 °C | FC04 | sensor | Read |
| Unit | IR | 112 | 112 | Te2 | int16; Te2 / 10 °C | FC04 | sensor | Read |
| Unit | IR | 113 | 113 | Ti1 | int16; Ti1 / 10 °C | FC04 | sensor | Read |
| Unit | IR | 114 | 114 | Ti2 | int16; Ti2 / 10 °C | FC04 | sensor | Read |
| Unit | IR | 115 | 115 | Účinnost | int16; 0–100 % | FC04 | sensor | Read |
| Unit | IR | 116 | 116 | Příkon jednotky | int16; 0–3000 W | FC04 | sensor | Read |
| Unit | IR | 117 | 117 | Výkon jednotka | int16; 0–100% (motor 0/10 V); m³ (motor Konstantní průtok AirFlow) | FC04 | sensor | Read |
| Unit | IR | 118 | 118 | Výkon M1 | int16; 0–100% (motor 0/10 V); m³ (motor Konstantní průtok AirFlow) | FC04 | sensor | Read |
| Unit | IR | 119 | 119 | Výkon M2 | int16; 0–100% (motor 0/10 V); m³ (motor Konstantní průtok AirFlow) | FC04 | sensor | Read |
| Unit | IR | 120 | 120 | ot mot M1 | int16; 0–6000 | FC04 | sensor | Read |
| Unit | IR | 121 | 121 | ot mot M2 | int16; 0–6000 | FC04 | sensor | Read |
| Unit | IR | 122 | 122 | RHAir M1 | int16; 0–100 % (motor Konstantní průtok AirFlow) | FC04 | sensor | Read; constant-flow equipment |
| Unit | IR | 123 | 123 | RHAirM2 | int16; 0–100 % (motor Konstantní průtok AirFlow) | FC04 | sensor | Read; constant-flow equipment |
| Unit | IR | 124 | 124 | TeAir M1 | int16; Te / 10 °C | FC04 | sensor | Read; constant-flow equipment |
| Unit | IR | 125 | 125 | TeAir M2 | int16; Te / 10 °C | FC04 | sensor | Read; constant-flow equipment |
| Unit | IR | 126 | 126 | MassFlowM1 | uint16; 0–65535 kg/h (motor Konstantní průtok) | FC04 | sensor | Read; constant-flow equipment |
| Unit | IR | 127 | 127 | MassFlowM2 | uint16; 0–65535 kg/h (motor Konstantní průtok) | FC04 | sensor | Read; constant-flow equipment |
| Unit | IR | 128 | 128 | Rok | int16; — | FC04 | sensor | Read |
| Unit | IR | 129 | 129 | Mes | int16; — | FC04 | sensor | Read |
| Unit | IR | 130 | 130 | Den | int16; — | FC04 | sensor | Read |
| Unit | IR | 131 | 131 | Hod | int16; — | FC04 | sensor | Read |
| Unit | IR | 132 | 132 | Min | int16; — | FC04 | sensor | Read |
| Unit | IR | 133 | 133 | Sec | int16; — | FC04 | sensor | Read |
| Unit | IR | 134 | 134 | Chyby | int16; — | FC04 | sensor | Read |
| Unit | IR | 135 | — | Unspecified | Unspecified | — | — | Blank function and type in workbook |
| Unit | IR | 136 | — | Unspecified | Unspecified | — | — | Blank function and type in workbook |
| Unit | IR | 170 | 170 | AI1 | int16; 0–10 V / 10 | FC04 | sensor | Read |
| Unit | IR | 171 | 171 | AI2 | int16; 0–10 V / 10 | FC04 | sensor | Read |
| Unit | IR | 173 | 173 | DI1 | int16; 0/1 | FC04 | binary_sensor | Read |
| Unit | IR | 174 | 174 | DI2 | int16; 0/1 | FC04 | binary_sensor | Read |
| Unit | IR | 175 | 175 | DI3 | int16; 0/1 | FC04 | binary_sensor | Read |
| Unit | HR | 100 | 100 | Rok | int16; rok; note: works when `MasterRTU = 1` | FC03 / FC16 | sensor + sync_clock | Staging read/write verified |
| Unit | HR | 101 | 101 | Mes | int16; měsíce | FC03 / FC16 | sensor + sync_clock | Staging read/write verified |
| Unit | HR | 102 | 102 | Den | int16; dny | FC03 / FC16 | sensor + sync_clock | Staging read/write verified |
| Unit | HR | 103 | 103 | Hod | int16; hodiny | FC03 / FC16 | sensor + sync_clock | Staging read/write verified |
| Unit | HR | 104 | 104 | Min | int16; minuty | FC03 / FC16 | sensor + sync_clock | Staging read/write verified |
| Unit | HR | 105 | 105 | Sec | int16; vteřiny | FC03 / FC16 | sensor + sync_clock | Staging read/write verified |
| Unit | HR | 106 | 106 | Výkon jednotky | int16; 0–100 % | FC03 / FC16 | number | Read/write/readback verified |
| Unit | HR | 107 | 107 | CO2 | int16; 400–2000 ppm | FC03 / FC16 | number | Read/write/readback verified |
| Unit | HR | 108 | 108 | RH | int16; 0–100 % | FC03 / FC16 | number | Read/write/readback verified |
| Unit | HR | 109 | 109 | TVOC | int16; 0–10 ppm | FC03 / FC16 | number | Read/write/readback verified |
| Unit | HR | 110 | 110 | Radon | int16; Bq/m³ | FC03 / FC16 | number | Read/write/readback verified |
| Unit | Coil | 0 | 0 | Nastav čas | bit | FC01 / FC05 | binary_sensor + sync_clock | Pulse sent; clock effect unconfirmed |
| Unit | Coil | 1 | 1 | Restart jednotky | bit | FC01 / FC05 | binary_sensor + restart | Read live; restart simulated |
| Unit | Coil | 2 | 2 | Přetlak M1 | bit | FC01 / FC05 | switch | Both bit states verified |
| Unit | Coil | 31 | 31 | MasterRTU (service) | bit | FC01 / FC05 | binary_sensor | Transient signal tested; monitoring only |
| Multisensor | IR | 100 | — | Manual | Unspecified; % | Undetermined | — | No verified accessory TCP route |
| Multisensor | IR | 101 | — | CO2 | Unspecified; ppm | Undetermined | — | No verified accessory TCP route |
| Multisensor | IR | 102 | — | RH | Unspecified; % | Undetermined | — | No verified accessory TCP route |
| Multisensor | IR | 103 | — | Te | Unspecified; °C (Te × 10, as written in source) | Undetermined | — | No verified accessory TCP route |
| Multisensor | IR | 104 | — | TVOC | Unspecified; ppm | Undetermined | — | No verified accessory TCP route |
| Multisensor | IR | 105 | — | HCHO | Unspecified; Unspecified | Undetermined | — | No verified accessory TCP route |
| Multisensor | IR | 106 | — | VOC | Unspecified; Unspecified | Undetermined | — | No verified accessory TCP route |
| Multisensor | HR | 100 | — | Filtry | Unspecified; Unspecified | Undetermined | — | No verified accessory TCP route |
| Multisensor | HR | 101 | — | Chyba | Unspecified; Unspecified | Undetermined | — | No verified accessory TCP route |
| Multisensor | HR | 102 | — | Signalizace | Unspecified; Unspecified | Undetermined | — | No verified accessory TCP route |
| Multisensor | HR | 103 | — | Prah | Unspecified; Unspecified | Undetermined | — | No verified accessory TCP route |
| Multisensor | HR | 104 | — | Int.odtah | Unspecified; minutes | Undetermined | — | No verified accessory TCP route |
| Multisensor | HR | 105 | — | Int.výkon | Unspecified; % | Undetermined | — | No verified accessory TCP route |
| Radon | HR | 2 | — | Radon | Unspecified; Bq/m³; hourly measurement | Undetermined | — | No verified accessory TCP route |
