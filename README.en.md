# Ventbox Modbus for Home Assistant

[<img src="docs/flags/cz.svg" width="18" height="12" alt="" /> Česká verze](README.md)

The integration communicates with VENTBOX heat recovery ventilation units on the local network using Modbus TCP over Wi-Fi.

> Support for Modbus RTU over RS-485 could be added if there is interest.

<img src="docs/dashboard-card-en.png" width="300" alt="Ventbox card" />

## Supported units and firmware

The integration is developed and tested on a **VENTBOX 150 Thin** with firmware **2.500** and constant-flow motors. These models use the same Modbus interface and are expected to be compatible:

- VENTBOX 150 Thin
- VENTBOX 200 Thin
- VENTBOX 300
- VENTBOX 400
- VENTBOX 800
- VENTBOX 800 Public

Available features vary by equipment. Some features remain unverified on the listed models.

The latest firmware and unit documentation are available on the [manufacturer's download page](https://licon.cz/rekuperace/ke-stazeni).

## Installation

Requires **Home Assistant 2026.11 or newer**.

### Marketplace

[![Open the Ventbox Modbus Marketplace repository on My Home Assistant](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=luboshl&repository=ha-ventbox-modbus&category=integration)

1. Click the button above, or add the repository manually (Instructions):

   1. Go to **Settings** > **Marketplace** and select **Add from link** in the upper-right corner.
   2. Enter `https://github.com/luboshl/ha-ventbox-modbus` under **GitHub link** and select **Add**.

2. Install.
3. Restart Home Assistant.

### Manual install

1. Download the [latest release](https://github.com/luboshl/ha-ventbox-modbus/releases/latest), extract the archive and copy the `custom_components/ventbox_modbus` folder into the `custom_components` folder in your Home Assistant configuration directory.
2. Restart Home Assistant.

## Connecting the unit

1. In the unit's web interface, open the technician service settings (**Servisní nastavení technika**, `/servissetting`). Set **Ext. komunikace → TCP/IP** and find the unit ID under **MDB Slave ID**. To control ventilation output from Home Assistant, set the service mode to weekly (**Týdenní**) and select **Auto** on the unit's main screen. The [manufacturer's manual](https://licon.cz/getFile/id:474444/type:/CZ_VB_Uvedeni_do_provozu_Software.pdf) covers service settings and systems with sensors.
2. In Home Assistant, go to **Settings → Devices & services → Add integration → Ventbox Modbus**. Enter the IP address, port (default **502**) and **Modbus unit ID** (default **3**). Enable **Constant-flow motors (output in m³/h)** if your unit has constant-flow motors. For 0–10 V motors, leave it off to display output as a percentage.
3. If you only want to monitor the unit, leave **Allow unit control** off. Enabling it allows Home Assistant controls and automations to write to the unit and starts sending the MasterRTU signal regularly. In **Auto** mode, the unit may immediately apply the [stored ventilation request](#external-ventilation-control).
4. Home Assistant verifies the connection by reading the serial number and creates a **Ventbox** device. Repeat these steps to add another unit.
5. To change settings, open the integration entry's menu and select **Reconfigure**. You can turn control off while the unit is offline if you keep the same IP address, port and **Modbus unit ID**. Control stays off when the unit reconnects. For all other changes, Home Assistant verifies the serial number before saving. The same unit keeps its identity and entities.

### Airflow polling interval

Set **Airflow polling interval (s)** for each unit in whole seconds from 1 to 60. The default is **5 seconds**, including for existing units. This setting applies to **Ventilation output**, **M1 output**, **M2 output**, **M1 speed** and **M2 speed** for both motor types.

Home Assistant polls other readings, including optional web data, every 30 seconds. After a control command, it requests a refresh of both groups. Shorter intervals increase the number of requests to the unit. The measured values may stay the same across several polls.

### Minimum airflow when controlled by Home Assistant

Modbus accepts requests from **0 to 100%** in 1% increments. The **VENTBOX 150 Thin** with constant-flow motors has a [normal airflow range](https://licon.cz/getFile/id:474455/type:/CZ_Katalog_VENTBOX_2026_KORADO.pdf#page=8) of **30–150 m³/h** (20–100% of rated output). Other models may have different limits.

To use the full range from Home Assistant, set [time program 1](https://licon.cz/getFile/id:474444/type:/CZ_VB_Uvedeni_do_provozu_Software.pdf#page=14) on the unit to the lowest airflow you want to use.

1. In the unit's web interface, open the weekly schedule (**Rychlé nastavení → Uživatelské nastavení → Týdenní program**, `/weeksetting`).
2. Select **Časový program 1** and **PO–NE** (Monday through Sunday). Set **Zapnout** to **0** and **Vypnout** to **23** to cover the full day.
3. For the VENTBOX 150 Thin, set **Výkon** to **30 m³/h** and select **Uložit** (Save).

## Dashboard card

The card border and background follow the Home Assistant theme.

1. After installing the integration and restarting Home Assistant, refresh the browser page. On your dashboard, select **Edit dashboard → Add card → By card** and choose **Ventbox** under **Community cards**.
2. Select your Ventbox device and save the card. To display another unit, add a second card and select its device.

## Measurements and controls

**Allow unit control** is **off** by default for newly added units. For units added before version 1.3.0, it stays **on** after the update to preserve existing control. Use **Reconfigure** to change the setting for each unit separately.

When control is off, Home Assistant only reads data. Sensors, diagnostics, **Target ventilation level** and the external input values remain available. Neither the interface nor automations can change numeric values. For values within the allowed range, the integration explains how to enable control. Home Assistant rejects out-of-range values first. The **M1 overpressure** switch and the **Synchronize unit clock** and **Restart unit** buttons are unavailable.

- **Read additional data from the unit’s web interface** is enabled by default, including for existing installations. Use **Reconfigure** to change it. The integration normally updates web data every 30 seconds over local HTTP on port 80. At startup it also reads the firmware version from the web interface and shows it in the device information. Turning off this option stops all web requests. Missing web measurements appear as unavailable.
- Each web response is limited to 64 KiB. If a page exceeds this limit, its readings are unavailable for that refresh. Modbus polling intervals remain unchanged.
- With control enabled, you can supply values from another sensor to the external inputs through an automation.
- If the connection drops, the entities become unavailable. The integration reads the state from the unit after reconnection, a Home Assistant restart or an integration reload. It does not replay previous commands automatically.

### Entities and data sources

**Modbus TCP** means the integration reads registers or coils or writes a control command. **Web (HTTP)** means it reads the unit's local web interface. M1 is the supply fan and M2 is the extract fan. Their humidity, temperature and mass flow readings are available when the constant-flow motor option is enabled.

#### Controls

| Home Assistant entity | Source | Description |
| --- | --- | --- |
| Target ventilation level | Modbus TCP `(HR106)` | Reads and writes the requested ventilation level in %. |
| External CO₂ input | Modbus TCP `(HR107)` | Reads and writes the supplied CO₂ concentration in ppm. |
| External humidity input | Modbus TCP `(HR108)` | Reads and writes the supplied relative humidity in %. |
| External TVOC input | Modbus TCP `(HR109)` | Reads and writes the supplied TVOC concentration in ppm. |
| External radon input | Modbus TCP `(HR110)` | Reads and writes the supplied radon concentration in Bq/m³. |
| M1 overpressure | Modbus TCP `(Coil 2)` | Switch that reads and changes the M1 overpressure state. |

#### Sensors

| Home Assistant entity | Source | Description |
| --- | --- | --- |
| Temperature Te1 | Modbus TCP `(IR110)` | Outdoor air temperature at the unit inlet before preheating, in °C. |
| Temperature Te1p | Modbus TCP `(IR111)` | Fresh air temperature after the preheater and before the heat exchanger, in °C. |
| Temperature Te2 | Modbus TCP `(IR112)` | Supply air temperature as it leaves the unit for the rooms, in °C. |
| Temperature Ti1 | Modbus TCP `(IR113)` | Extract air temperature as it enters the unit from the rooms, in °C. |
| Temperature Ti2 | Modbus TCP `(IR114)` | Exhaust air temperature as it leaves the unit for the outdoors, in °C. |
| Efficiency | Modbus TCP `(IR115)` | Efficiency reported by the unit in %. |
| Electrical power | Modbus TCP `(IR116)` | Total electrical power drawn by the unit in W. |
| Ventilation output | Modbus TCP `(IR117)` | Actual ventilation output. |
| M1 output | Modbus TCP `(IR118)` | Supply output. |
| M2 output | Modbus TCP `(IR119)` | Extract output. |
| M1 speed | Modbus TCP `(IR120)` | Supply fan speed in revolutions per minute. |
| M2 speed | Modbus TCP `(IR121)` | Extract fan speed in revolutions per minute. |
| M1 humidity | Modbus TCP `(IR122)` | Relative humidity in %. |
| M2 humidity | Modbus TCP `(IR123)` | Relative humidity in %. |
| M1 temperature | Modbus TCP `(IR124)` | Air temperature in °C. |
| M2 temperature | Modbus TCP `(IR125)` | Air temperature in °C. |
| M1 mass flow | Modbus TCP `(IR126)` | Mass flow in kg/h. |
| M2 mass flow | Modbus TCP `(IR127)` | Mass flow in kg/h. |
| Preheat active | Web (HTTP) | State of the preheat indicator. |
| Preheat output | Web (HTTP) | Preheat output in %. |
| Bypass active | Web (HTTP) | State of the bypass indicator. |
| Filter loading | Web (HTTP) | Filter loading in %. A value of 0% means the filters are clean, and 100% means they need replacing. |
| Filter replacement due | Web (HTTP) | State of the filter replacement warning. |
| Manual mode | Web (HTTP) | Active when the unit is set to Manual. |
| Unit running | Web (HTTP) | Whether the unit is on according to its web interface. |
| Boost active | Web (HTTP) | State of boost ventilation mode. |
| Holiday mode | Web (HTTP) | State of holiday mode. |
| Defrost active | Web (HTTP) | State of the defrost indicator. |
| Supply fan M1 power | Web (HTTP) | Electrical power drawn by the supply fan in W. |
| Extract fan M2 power | Web (HTTP) | Electrical power drawn by the extract fan in W. |
| Heating/cooling outdoor exchanger temperature | Web (HTTP) | Outdoor heating/cooling exchanger temperature in °C. |
| Heating/cooling indoor exchanger temperature | Web (HTTP) | Indoor heating/cooling exchanger temperature in °C. |
| Heating/cooling output | Web (HTTP) | Heating or cooling output in %. |

#### Configuration

| Home Assistant entity | Source | Description |
| --- | --- | --- |
| Synchronize unit clock | Modbus TCP `(HR100–105, coil 0, IR128–133)` | Button that writes the local Home Assistant time, sends a pulse and reads the unit clock back to verify it. |
| Restart unit | Modbus TCP `(Coil 1)` | Button that sends a restart pulse. |

#### Diagnostic

| Home Assistant entity | Source | Description |
| --- | --- | --- |
| Serial number | Modbus TCP `(IR100)` | Serial number used to identify the unit. |
| Fault code | Modbus TCP `(IR134)` | Numeric fault code reported by the unit. |
| Analog input 1 | Modbus TCP `(IR170)` | Voltage at input AI1 in V. |
| Analog input 2 | Modbus TCP `(IR171)` | Voltage at input AI2 in V. |
| Digital input 1 | Modbus TCP `(IR173)` | State of input DI1. |
| Digital input 2 | Modbus TCP `(IR174)` | State of input DI2. |
| Digital input 3 | Modbus TCP `(IR175)` | State of input DI3. |
| Clock command active | Modbus TCP `(Coil 0)` | State of the clock-setting command coil. |
| Restart command active | Modbus TCP `(Coil 1)` | State of the restart command coil. |
| MasterRTU signal | Modbus TCP `(Coil 31)` | State of the external control signal. |
| Latest fault message | Web (HTTP) | The first 255 characters of the active fault, or of the latest recorded fault if the active message is empty or missing. The `history` attribute contains up to eight entries with their full descriptions. |

### External ventilation control

With **Allow unit control** enabled, Home Assistant repeatedly writes 1 to coil 31 (MasterRTU) to tell the unit that external control is active. In **Auto** mode, the unit may immediately apply the ventilation request stored in register HR106, even if you have never set a target in Home Assistant. Home Assistant waits five seconds before the next attempt. Slow Modbus requests can delay the next write beyond the nine-second maximum in the [register reference](docs/MODBUS_V3_2025.md#coils).

Turning the option off stops the signal and blocks writes to the unit. Home Assistant leaves the stored ventilation request unchanged.

Set the output as a percentage using **Target ventilation level**. Monitor the actual output with the **Ventilation output** sensor.

Writing a ventilation request over Modbus TCP with the recurring signal was verified on a **VENTBOX 150 Thin running firmware 2.500**. The percentage is an input to the unit's controller. Actual airflow depends on operating conditions. If airflow is lower than expected, compare the airflow and speed of the **M1** supply fan and **M2** extract fan. [Manufacturer's guide to diagnosing low airflow](https://licon.cz/getFile/id%3A472787/type%3A/CZ_MN_VB_Uvedeni_do_provozu_Software.pdf#page=27)

On a **VENTBOX running firmware 2.500**, switching to **Manual** handed control to the unit's local controls. Returning to **Auto** restored the stored external request. Disabling or removing the integration stops it from sending the signal.

## Documentation

- [Modbus V3 (2025) register reference](docs/MODBUS_V3_2025.md) — searchable transcription of the source workbook.
- [Original MODBUS_V3_2025.xlsx from the manufacturer](docs/MODBUS_V3_2025.xlsx).
- Report an issue: <https://github.com/luboshl/ha-ventbox-modbus/issues>
