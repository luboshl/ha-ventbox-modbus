# Ventbox Modbus pro Home Assistant

Lokální integrace pro rekuperační jednotky VENTBOX. Ověřený model je **VENTBOX 150 Thin, firmware 2.500**, s motory s konstantním průtokem. Výrobce uvádí také modely 200 Thin, 300, 400, 800 a 800 Public. Kompatibilitu těchto modelů a jejich výbavy jsme zatím fyzicky neověřili. [Dokumentace a firmware výrobce](https://licon.cz/rekuperace/ke-stazeni).

Ventbox Modbus connects Home Assistant to a ventilation unit over local Modbus TCP. The integration includes Czech and English UI translations. An English README can be added on request.

## Instalace

Minimální podporovaná verze je **Home Assistant 2026.10.0**. Integrace vyžaduje pymodbus od verze 3.13.1, kterou obsahují oba testované obrazy HA.

<!-- hacs:hide -->
[Otevřít repozitář v Marketplace nebo HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=luboshl&repository=ha-ventbox-modbus&category=integration)

Po zveřejnění integrace v hlavní větvi otevřete odkaz, stáhněte integraci a postupujte podle pokynů k restartu. Pro ruční instalaci z větve PR zkopírujte celý adresář `custom_components/ventbox_modbus` do stejné cesty v konfiguraci HA a restartujte HA.
<!-- hacs:end -->

## Připojení jednotky

1. Ve webovém rozhraní jednotky otevřete **Servisní nastavení technika** (`/servissetting`). Nastavte **Ext. komunikace → TCP/IP**. V části **MDB Slave ID** zjistíte identifikátor jednotky. Testovaná konfigurace používala týdenní režim. Podrobnosti k servisnímu nastavení a systémům s čidly jsou v [návodu výrobce](https://licon.cz/getFile/id:474444/type:/CZ_VB_Uvedeni_do_provozu_Software.pdf).
2. V HA otevřete **Nastavení → Zařízení a služby → Přidat integraci → Ventbox Modbus**. Zadejte IP adresu, port (výchozí **502**) a Slave ID (výchozí **3**). Volbu motorů s konstantním průtokem nastavte podle výbavy. Rozhraní jednotky zobrazuje výkon v m³/h nebo v %.
3. HA ověří spojení načtením výrobního čísla a vytvoří zařízení **Ventbox**. Další jednotku přidáte stejným postupem.
4. Po změně adresy, portu nebo výbavy otevřete nabídku položky integrace a zvolte **Znovu nakonfigurovat**. HA znovu přečte výrobní číslo. Stejná jednotka si zachová identitu i entity.

## Měření a ovládání

- Každých 30 s se načítají teploty, účinnost, elektrický příkon, výkon, otáčky, analogové a digitální vstupy, čas a původní kód poruchy. Varianta s konstantním průtokem navíc nabízí vlhkost, teplotu a hmotnostní průtok pro oba motory.
- Číselné entity zapisují požadavek větrání, CO₂, RH, TVOC a radon do holding registrů. HA kontroluje hodnotu zpětným čtením. **Při živé zkoušce se požadavek uložil, ale průtok zůstal nulový.** Pro posouzení skutečného větrání sledujte výkon a otáčky. Externí vstupy vyjadřují zadané hodnoty, nikoli měření připojených sond.
- Přepínač přetlaku M1 ověřuje stav cívky. Tlačítko synchronizace zapíše místní čas HA a kontroluje čas načtený z jednotky. Na testovaném firmwaru se nepodařilo prokázat posun skutečných hodin. Restart má samostatné tlačítko, které bylo vyzkoušeno na simulátoru. Po chybě může být výsledek příkazu nejistý.
- Při výpadku přejdou entity do stavu nedostupnosti. Po obnovení spojení, restartu HA i znovunačtení integrace se stav přečte z jednotky. Předchozí příkazy se automaticky neopakují.
- Čidla kvality vzduchu a radonové sondy mají samostatné mapy RTU. Předávání požadavků přes TCP se na zkoušené jednotce nepotvrdilo. Jejich entity se proto nevytvářejí. Signál MasterRTU lze sledovat v diagnostice. Integrace jej automaticky neaktivuje.

[Pokrytí registrů a výsledky zkoušek](docs/COVERAGE.md) · [Přepis registrů výrobce](docs/MODBUS_V3_2025.md) · [Zdrojový sešit](docs/MODBUS_V3_2025.xlsx) · [Hlášení chyb](https://github.com/luboshl/ha-ventbox-modbus/issues)
