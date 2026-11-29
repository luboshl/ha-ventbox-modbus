# Ventbox Modbus pro Home Assistant

> 🚧 **Work in progress:** Integrace zatím není připravená k instalaci do Home Assistantu přes HACS ani nový Home Assistant Marketplace.

<img src="docs/flags/cz.svg" width="18" height="12" alt="CZ"> Integrace Home Assistantu pro komunikaci s rekuperačními jednotkami VENTBOX přes Modbus.

<img src="docs/flags/gb.svg" width="18" height="12" alt="GB"> A Home Assistant integration for communicating with VENTBOX ventilation units over Modbus.

## Jazyk a cíloví uživatelé

<img src="docs/flags/cz.svg" width="18" height="12" alt="CZ"> Integrace je určena především českým uživatelům. VENTBOX je český výrobek a dokumentace výrobce je dostupná v češtině. Pokud bude zájem, je možné připravit také anglickou lokalizaci.

<img src="docs/flags/gb.svg" width="18" height="12" alt="GB"> This integration is primarily intended for Czech users. VENTBOX is a Czech product, and the manufacturer's documentation is available in Czech. An English localization can also be created if there is interest.

## Podporované jednotky

Integrace je vyvíjena a testována na jednotce **VENTBOX 150 Thin**. Podpora by měla být možná také pro tyto modely uvedené v [dokumentaci výrobce](https://licon.cz/rekuperace/ke-stazeni):

- VENTBOX 150 Thin
- VENTBOX 200 Thin
- VENTBOX 300
- VENTBOX 400
- VENTBOX 800
- VENTBOX 800 Public

Jednotky používají stejné rozhraní Modbus. Dostupné funkce se ale mohou lišit podle výbavy konkrétní jednotky. Uvedení modelu v seznamu proto samo o sobě nepotvrzuje, že na něm byly všechny funkce integrace ověřeny.

## Firmware

Vývoj a testování probíhá s firmwarem **2.500**. Aktuální firmware i dokumentace k jednotkám jsou dostupné na [stránce ke stažení výrobce](https://licon.cz/rekuperace/ke-stazeni).

## Dokumentace

- [Přehled registrů Modbus V3 (2025)](docs/MODBUS_V3_2025.md) — prohledávatelný přepis zdrojového sešitu.
- [Zdrojový MODBUS_V3_2025.xlsx ze stránek výrobce](docs/MODBUS_V3_2025.xlsx).

Přehled registrů vychází z dodaného sešitu a označuje údaje, které v něm nejsou specifikovány. Nejasné chování ověřte podle dokumentace výrobce nebo přímo na cílové jednotce.
