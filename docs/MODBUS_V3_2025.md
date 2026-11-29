# Ventbox Modbus V3 (2025) register reference

Agent-readable transcription of [`MODBUS_V3_2025.xlsx`](MODBUS_V3_2025.xlsx). The workbook is the source; this Markdown file makes its register tables searchable and easier to use during implementation. Register names and notes are retained in Czech where that is how the source labels them.

## Communication

| Setting | Source value |
| --- | --- |
| Serial settings | `19200, 8, 1, E` |
| Workbook status note | `ve výhledu` (planned / in view; exact status is not clarified) |

The workbook does not further define the abbreviations or identify a specific serial interface in this cell.

## Unit registers

Addresses below are copied as shown in the workbook. Register numbering convention (zero-based versus one-based) is not stated; do not adjust addresses without confirmation from device documentation or testing.

### Input registers

| Address | Name | Data type | Value, unit, or scaling in source |
| ---: | --- | --- | --- |
| 100 | Výrobní číslo jednotky | uint | 0–65535 |
| 110 | Te1 | int | Te1 / 10 °C |
| 111 | Te1p | int | Te1p / 10 °C |
| 112 | Te2 | int | Te2 / 10 °C |
| 113 | Ti1 | int | Ti1 / 10 °C |
| 114 | Ti2 | int | Ti2 / 10 °C |
| 115 | Účinnost | int | 0–100 % |
| 116 | Příkon jednotky | int | 0–3000 W |
| 117 | Výkon jednotka | int | 0–100% (motor 0/10 V); m³ (motor Konstantní průtok AirFlow) |
| 118 | Výkon M1 | int | 0–100% (motor 0/10 V); m³ (motor Konstantní průtok AirFlow) |
| 119 | Výkon M2 | int | 0–100% (motor 0/10 V); m³ (motor Konstantní průtok AirFlow) |
| 120 | ot mot M1 | int | 0–6000 |
| 121 | ot mot M2 | int | 0–6000 |
| 122 | RHAir M1 | int | 0–100 % (motor Konstantní průtok AirFlow) |
| 123 | RHAirM2 | int | 0–100 % (motor Konstantní průtok AirFlow) |
| 124 | TeAir M1 | int | Te / 10 °C |
| 125 | TeAir M2 | int | Te / 10 °C |
| 126 | MassFlowM1 | uint | 0–65535 kg/h (motor Konstantní průtok) |
| 127 | MassFlowM2 | uint | 0–65535 kg/h (motor Konstantní průtok) |
| 128 | Rok | int | — |
| 129 | Mes | int | — |
| 130 | Den | int | — |
| 131 | Hod | int | — |
| 132 | Min | int | — |
| 133 | Sec | int | — |
| 134 | Chyby | int | — |
| 135 | Unspecified | — | Address appears without a name or type |
| 136 | Unspecified | — | Address appears without a name or type |
| 170 | AI1 | int | 0–10 V / 10 |
| 171 | AI2 | int | 0–10 V / 10 |
| 173 | DI1 | int | 0/1 |
| 174 | DI2 | int | 0/1 |
| 175 | DI3 | int | 0/1 |

### Holding registers

| Address | Name | Data type | Value, unit, or notes in source |
| ---: | --- | --- | --- |
| 100 | Rok | int | rok; note: works when `MasterRTU = 1` |
| 101 | Mes | int | měsíce |
| 102 | Den | int | dny |
| 103 | Hod | int | hodiny |
| 104 | Min | int | minuty |
| 105 | Sec | int | vteřiny |
| 106 | Výkon jednotky | int | 0–100 % |
| 107 | CO2 | int | 400–2000 ppm |
| 108 | RH | int | 0–100 % |
| 109 | TVOC | int | 0–10 ppm |
| 110 | Radon | int | Bq/m³ |

### Coils

| Address | Name | Source value / behavior |
| ---: | --- | --- |
| 0 | Nastav čas | Send pulse `log1` |
| 1 | Restart jednotky | Send pulse `log1` |
| 2 | Přetlak M1 | 0/1, off/on |
| 31 | MasterRTU (service) | Repeated write of logical 1 at an interval of 1–9 s |

### Holding-register write note

The workbook says holding-register writes are accepted when logical 1 is cyclically written to the `MasterRTU` coil, so the controller knows the master is alive. It gives an example where unit power is set by the supervisory system as a signed 16-bit integer, using Modbus function 16 (Preset Multiple Registers), with the ventilation unit in weekly mode, external RTU communication enabled, and automatic operation active. The note does not specify the exact target register for the example power write or resolve all operating prerequisites.

## Multisensor registers

### Input registers

| Address | Name | Unit, scaling, or note |
| ---: | --- | --- |
| 100 | Manual | % |
| 101 | CO2 | ppm |
| 102 | RH | % |
| 103 | Te | °C (Te × 10, as written in source) |
| 104 | TVOC | ppm |
| 105 | HCHO | Unspecified |
| 106 | VOC | Unspecified |

### Holding registers

| Address | Name | Unit, scaling, or note |
| ---: | --- | --- |
| 100 | Filtry | Unspecified |
| 101 | Chyba | Unspecified |
| 102 | Signalizace | Unspecified |
| 103 | Prah | Unspecified |
| 104 | Int.odtah | minutes |
| 105 | Int.výkon | % |

## Radon

| Register type | Address | Name | Unit / note |
| --- | ---: | --- | --- |
| Holding register | 2 | Radon | Bq/m³; hourly measurement |

## Source limitations and implementation cautions

- A dash or “Unspecified” means the workbook leaves the field blank; it is not a protocol value.
- Several labels and descriptions are ambiguous or contain apparent source typos. This transcription does not silently resolve them.
- The workbook does not define byte/word order, register addressing base, supported Modbus function codes for reads, or precise signed-value encoding beyond labeling fields `int`/`uint`.
- The workbook does not state whether the sensor and radon tables share an address space with the unit, nor does it fully identify device variants/firmware applicability.
- Verify uncertain behavior against device documentation or a device before exposing controls or relying on scaling in the integration.

## Provenance and maintenance

Source: `MODBUS_V3_2025.xlsx`, sheets `Jednotky` and `Senzory`. This file is a manual transcription prepared for repository use. If the workbook changes, update this file from the source and review all affected integration entities and README claims. Keep the workbook as supplied unless a newer source is provided.
