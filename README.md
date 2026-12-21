# Ventbox Modbus pro Home Assistant

[<img src="docs/flags/gb.svg" width="18" height="12" alt="" /> English version](README.en.md)

Integrace komunikuje s rekuperačními jednotkami VENTBOX v místní síti pomocí Modbus TCP přes Wi-Fi.

> Pokud bude zájem, lze doplnit i podporu Modbus RTU přes RS-485.

<img src="docs/dashboard-card-cz.png" width="300" alt="Karta Ventbox" />

## Podporované jednotky a firmware

Integrace je vyvíjena a testována na jednotce **VENTBOX 150 Thin** s firmwarem **2.500** a motory s konstantním průtokem. Tyto modely používají stejné rozhraní Modbus a měly by být kompatibilní:

- VENTBOX 150 Thin
- VENTBOX 200 Thin
- VENTBOX 300
- VENTBOX 400
- VENTBOX 800
- VENTBOX 800 Public

Dostupné funkce se mohou lišit podle výbavy. Na uvedených modelech nebyly všechny funkce ověřeny.

Aktuální firmware a dokumentaci k jednotkám najdete na [stránce ke stažení výrobce](https://licon.cz/rekuperace/ke-stazeni).

## Instalace

Vyžaduje **Home Assistant 2026.11 nebo novější**.

### Marketplace

[![Otevřít repozitář Ventbox Modbus v Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=luboshl&repository=ha-ventbox-modbus&category=integration)

1. Klikněte na tlačítko výše nebo přidejte repozitář ručně podle následujících kroků:

   1. Otevřete **Nastavení** > **Marketplace** a vpravo nahoře vyberte **Přidat z odkazu**.
   2. Do pole **Odkaz na GitHub** zadejte `https://github.com/luboshl/ha-ventbox-modbus` a vyberte **Přidat**.

2. Nainstalujte integraci.
3. Restartujte Home Assistant.

### Ruční instalace

1. Stáhněte [nejnovější vydání](https://github.com/luboshl/ha-ventbox-modbus/releases/latest), rozbalte archiv a zkopírujte složku `custom_components/ventbox_modbus` do složky `custom_components` v konfiguračním adresáři Home Assistantu.
2. Restartujte Home Assistant.

## Připojení jednotky

1. Ve webovém rozhraní jednotky otevřete **Servisní nastavení technika** (`/servissetting`). Nastavte **Ext. komunikace → TCP/IP** a v části **MDB Slave ID** zjistěte identifikátor jednotky. Pro ovládání výkonu z HA nastavte v servisním nastavení režim **Týdenní** a na hlavní obrazovce jednotky zvolte **Auto**. Podrobnosti k servisnímu nastavení a systémům s čidly jsou v [návodu výrobce](https://licon.cz/getFile/id:474444/type:/CZ_VB_Uvedeni_do_provozu_Software.pdf).
2. V HA otevřete **Nastavení → Zařízení a služby → Přidat integraci → Ventbox Modbus**. Zadejte IP adresu, port (výchozí **502**) a **Modbus Slave ID** (výchozí **3**). U motorů s konstantním průtokem zapněte volbu **Motory s konstantním průtokem (výkon v m³/h)**. U motorů řízených napětím 0–10 V ji ponechte vypnutou, aby se výkon zobrazoval v procentech.
3. Pokud chcete jednotku pouze sledovat, nechte volbu **Povolit ovládání jednotky** vypnutou. Zapnutím povolíte zápisy z HA včetně automatizací a spustíte pravidelné odesílání signálu MasterRTU. V režimu **Auto** může jednotka okamžitě použít [uložený požadavek na výkon](#externí-řízení-výkonu).
4. HA ověří spojení načtením výrobního čísla a vytvoří zařízení **Ventbox**. Další jednotku přidáte stejným postupem.
5. Pro změnu nastavení otevřete nabídku položky integrace a zvolte **Znovu nakonfigurovat**. Ovládání můžete vypnout i při výpadku spojení, pokud ponecháte stejnou IP adresu, port a **Modbus Slave ID**. Po obnovení spojení zůstane ovládání vypnuté. Při ostatních změnách HA před uložením znovu ověří výrobní číslo. Stejná jednotka si zachová identitu i entity.

### Interval čtení průtoku

Pro každou jednotku můžete do pole **Interval čtení průtoku (s)** zadat celé číslo od 1 do 60. Výchozí hodnota je **5 sekund** i pro dříve přidané jednotky. Nastavení platí pro snímače **Výkon větrání**, **M1 výkon**, **M2 výkon**, **M1 otáčky** a **M2 otáčky** u obou typů motorů.

Ostatní údaje včetně doplňujících údajů z webového rozhraní se pravidelně načítají každých 30 sekund. Po ovládacím příkazu si HA vyžádá aktualizaci obou skupin. Kratší interval zvyšuje počet dotazů na jednotku a nezaručuje, že se při každém čtení naměřené hodnoty změní.

### Minimální průtok při řízení z HA

Přes Modbus lze zadat požadavek **0–100 %** v krocích po 1 %. U **VENTBOXu 150 Thin** s konstantním průtokem je [běžný rozsah větrání](https://licon.cz/getFile/id:474455/type:/CZ_Katalog_VENTBOX_2026_KORADO.pdf#page=8) **30–150 m³/h** (20–100 % jmenovitého výkonu). U jiných modelů se rozsah může lišit.

Pokud chcete z HA využít celý rozsah, nastavte v jednotce [časový program č. 1](https://licon.cz/getFile/id:474444/type:/CZ_VB_Uvedeni_do_provozu_Software.pdf#page=14) na nejnižší požadovaný průtok.

1. Ve webovém rozhraní jednotky otevřete **Rychlé nastavení → Uživatelské nastavení → Týdenní program** (`/weeksetting`).
2. Zvolte **Časový program 1**, **PO–NE**, **Zapnout 0** a **Vypnout 23** (celý den).
3. Pro VENTBOX 150 Thin nastavte **Výkon** na **30 m³/h** a stiskněte **Uložit**.

## Karta na dashboard

1. Po instalaci integrace a restartu Home Assistantu obnovte stránku v prohlížeči. Na dashboardu zvolte **Upravit dashboard → Přidat kartu**, přepněte na výběr podle karty a v části s komunitními kartami zvolte **Ventbox**.
2. Vyberte zařízení Ventbox a kartu uložte. Pro další jednotku přidejte druhou kartu a vyberte její zařízení.

## Měření a ovládání

Volba **Povolit ovládání jednotky** je u nově přidaných jednotek ve výchozím stavu **vypnutá**. U jednotek přidaných před verzí 1.3.0 zůstane po aktualizaci **zapnutá**, aby dosavadní řízení pokračovalo. Změnit ji můžete pro každou jednotku zvlášť přes **Znovu nakonfigurovat**.

Při vypnutém ovládání HA pouze čte údaje. Senzory, diagnostika, **Požadovaný výkon větrání** a hodnoty externích vstupů zůstávají dostupné. Číselné hodnoty nelze měnit ani automatizací. U hodnot v povoleném rozsahu integrace zobrazí návod, jak ovládání zapnout. Hodnoty mimo rozsah odmítne přímo HA. Přepínač **Přetlak M1** a tlačítka **Synchronizovat čas jednotky** a **Restartovat jednotku** jsou nedostupné.

- Volba **Načítat doplňující údaje z webového rozhraní jednotky** je ve výchozím stavu zapnutá i pro stávající instalace. Změníte ji přes **Znovu nakonfigurovat**. Webové údaje integrace obnovuje běžně každých 30 s přes místní HTTP na portu 80. Při spuštění načte z webu také verzi firmwaru a zobrazí ji v informacích o zařízení. Vypnutím volby se zastaví všechny webové dotazy. Chybějící webová měření se zobrazí jako nedostupná.
- Každá webová odpověď má limit 64 KiB. Pokud jej stránka překročí, její údaje budou do příštího načtení nedostupné. Intervaly čtení přes Modbus se tím nemění.
- Při povoleném ovládání lze do externích vstupů zapisovat například hodnoty z jiného senzoru pomocí automatizace.
- Při výpadku přejdou entity do stavu nedostupnosti. Po obnovení spojení, restartu HA i znovunačtení integrace se stav přečte z jednotky. Předchozí příkazy se automaticky neopakují.

### Přehled entit a zdrojů dat

**Modbus TCP** označuje čtení z registrů a cívek nebo zápis ovládacího příkazu. **Web (HTTP)** označuje čtení z místního webového rozhraní jednotky. M1 je přívodní ventilátor a M2 odtahový ventilátor. Jejich vlhkost, teplota a hmotnostní průtok jsou dostupné při zapnuté volbě motorů s konstantním průtokem.

#### Ovládací prvky (Controls)

| Entita v Home Assistantu | Zdroj | Popis |
| --- | --- | --- |
| Požadovaný výkon větrání | Modbus TCP `(HR106)` | Čtení a zápis požadovaného výkonu v %. |
| Externí vstup CO₂ | Modbus TCP `(HR107)` | Čtení a zápis zadané koncentrace CO₂ v ppm. |
| Externí vstup vlhkosti | Modbus TCP `(HR108)` | Čtení a zápis zadané relativní vlhkosti v %. |
| Externí vstup TVOC | Modbus TCP `(HR109)` | Čtení a zápis zadané koncentrace TVOC v ppm. |
| Externí vstup radonu | Modbus TCP `(HR110)` | Čtení a zápis zadané koncentrace radonu v Bq/m³. |
| Přetlak M1 | Modbus TCP `(Cívka 2)` | Přepínač pro čtení a změnu stavu přetlaku M1. |

#### Senzory (Sensors)

| Entita v Home Assistantu | Zdroj | Popis |
| --- | --- | --- |
| Teplota Te1 | Modbus TCP `(IR110)` | Teplota venkovního vzduchu na vstupu do jednotky před předehřevem v °C. |
| Teplota Te1p | Modbus TCP `(IR111)` | Teplota čerstvého vzduchu za předehřevem před vstupem do výměníku v °C. |
| Teplota Te2 | Modbus TCP `(IR112)` | Teplota čerstvého vzduchu na výstupu z jednotky do místností v °C. |
| Teplota Ti1 | Modbus TCP `(IR113)` | Teplota vzduchu odsávaného z místností na vstupu do jednotky v °C. |
| Teplota Ti2 | Modbus TCP `(IR114)` | Teplota odpadního vzduchu vyfukovaného z jednotky ven v °C. |
| Účinnost | Modbus TCP `(IR115)` | Účinnost hlášená jednotkou v %. |
| Elektrický příkon | Modbus TCP `(IR116)` | Celkový elektrický příkon jednotky ve W. |
| Výkon větrání | Modbus TCP `(IR117)` | Skutečný výkon větrání. |
| M1 výkon | Modbus TCP `(IR118)` | Výkon přívodu. |
| M2 výkon | Modbus TCP `(IR119)` | Výkon odtahu. |
| M1 otáčky | Modbus TCP `(IR120)` | Otáčky přívodního ventilátoru za minutu. |
| M2 otáčky | Modbus TCP `(IR121)` | Otáčky odtahového ventilátoru za minutu. |
| M1 vlhkost | Modbus TCP `(IR122)` | Relativní vlhkost v %. |
| M2 vlhkost | Modbus TCP `(IR123)` | Relativní vlhkost v %. |
| M1 teplota | Modbus TCP `(IR124)` | Teplota vzduchu v °C. |
| M2 teplota | Modbus TCP `(IR125)` | Teplota vzduchu v °C. |
| M1 hmotnostní průtok | Modbus TCP `(IR126)` | Hmotnostní průtok v kg/h. |
| M2 hmotnostní průtok | Modbus TCP `(IR127)` | Hmotnostní průtok v kg/h. |
| Aktivní předehřev | Web (HTTP) | Stav indikátoru předehřevu. |
| Výkon předehřevu | Web (HTTP) | Výkon předehřevu v %. |
| Aktivní bypass | Web (HTTP) | Stav indikátoru bypassu. |
| Stav filtrů | Web (HTTP) | Stav filtrů v %. Hodnota 0 % značí čisté filtry, 100 % výměnu. |
| Výměna filtrů | Web (HTTP) | Stav výstrahy výměny filtrů. |
| Manuální režim | Web (HTTP) | Stav volby Manual/Auto, aktivní při volbě Manual. |
| Jednotka v provozu | Web (HTTP) | Stav zapnutí jednotky podle webového rozhraní. |
| Intenzivní větrání | Web (HTTP) | Stav režimu intenzivního větrání. |
| Režim dovolená | Web (HTTP) | Stav režimu dovolená. |
| Rozmrazování | Web (HTTP) | Stav indikátoru rozmrazování. |
| Příkon přívodního ventilátoru M1 | Web (HTTP) | Elektrický příkon přívodního ventilátoru ve W. |
| Příkon odtahového ventilátoru M2 | Web (HTTP) | Elektrický příkon odtahového ventilátoru ve W. |
| Teplota venkovního výměníku CH/T | Web (HTTP) | Teplota venkovního výměníku chlazení/topení v °C. |
| Teplota vnitřního výměníku CH/T | Web (HTTP) | Teplota vnitřního výměníku chlazení/topení v °C. |
| Výkon chlazení/topení | Web (HTTP) | Výkon chlazení nebo topení v %. |

#### Nastavení (Configuration)

| Entita v Home Assistantu | Zdroj | Popis |
| --- | --- | --- |
| Synchronizovat čas jednotky | Modbus TCP `(HR100–105, cívka 0, IR128–133)` | Tlačítko zapíše místní čas HA, odešle impulz a ověří čas jednotky zpětným čtením. |
| Restartovat jednotku | Modbus TCP `(Cívka 1)` | Tlačítko odešle restartovací impulz. |

#### Diagnostika (Diagnostic)

| Entita v Home Assistantu | Zdroj | Popis |
| --- | --- | --- |
| Výrobní číslo | Modbus TCP `(IR100)` | Výrobní číslo používané k identifikaci jednotky. |
| Kód poruchy | Modbus TCP `(IR134)` | Číselný kód poruchy hlášený jednotkou. |
| Analogový vstup 1 | Modbus TCP `(IR170)` | Napětí na vstupu AI1 ve V. |
| Analogový vstup 2 | Modbus TCP `(IR171)` | Napětí na vstupu AI2 ve V. |
| Digitální vstup 1 | Modbus TCP `(IR173)` | Stav vstupu DI1. |
| Digitální vstup 2 | Modbus TCP `(IR174)` | Stav vstupu DI2. |
| Digitální vstup 3 | Modbus TCP `(IR175)` | Stav vstupu DI3. |
| Aktivní impulz nastavení času | Modbus TCP `(Cívka 0)` | Stav povelové cívky pro nastavení času. |
| Aktivní impulz restartu | Modbus TCP `(Cívka 1)` | Stav povelové cívky pro restart. |
| Signál MasterRTU | Modbus TCP `(Cívka 31)` | Stav signálu pro externí řízení. |
| Poslední hlášení poruchy | Web (HTTP) | Prvních 255 znaků aktivní poruchy. Pokud aktivní hlášení chybí nebo je prázdné, zobrazí se poslední zaznamenaná porucha. Atribut `history` obsahuje až osm záznamů s úplným popisem. |

### Externí řízení výkonu

Po zapnutí volby **Povolit ovládání jednotky** HA pravidelně zapisuje jedničku do cívky 31 (MasterRTU) a tím jednotce oznamuje, že je externí řízení aktivní. V režimu **Auto** může jednotka okamžitě použít požadavek na výkon uložený v registru HR106, i když jste v HA ještě žádný výkon nezadali. HA před dalším pokusem čeká 5 sekund. Pomalé požadavky na Modbus mohou další zápis zpozdit i nad 9 sekund, které jako maximum uvádí [přehled registrů](docs/MODBUS_V3_2025.md#coils).

Vypnutím volby HA ukončí odesílání signálu a zablokuje zápisy do jednotky. Uložený požadavek na výkon přitom nezmění.

Výkon zadávejte v procentech přes entitu **Požadovaný výkon větrání**. Skutečný výkon sledujte na snímači **Výkon větrání**.

Zápis požadavku přes Modbus TCP s pravidelným signálem byl ověřen na **VENTBOXu 150 Thin s firmwarem 2.500**. Zadané procento je požadavek pro regulaci jednotky. Skutečný průtok závisí na jejích provozních podmínkách. Pokud je nižší, porovnejte průtok a otáčky přívodního ventilátoru **M1** a odtahového ventilátoru **M2**. [Návod výrobce k diagnostice nízkého průtoku](https://licon.cz/getFile/id%3A472787/type%3A/CZ_MN_VB_Uvedeni_do_provozu_Software.pdf#page=27)

Na **VENTBOXu s firmwarem 2.500** při přepnutí do režimu **Manual** převzalo řízení místní ovládání a návrat do **Auto** obnovil uložený externí požadavek. Při vypnutí nebo odebrání integrace se signál přestane odesílat.

## Dokumentace

- [Přehled registrů Modbus V3 (2025)](docs/MODBUS_V3_2025.md) — prohledávatelný přepis zdrojového sešitu.
- [Zdrojový MODBUS_V3_2025.xlsx ze stránek výrobce](docs/MODBUS_V3_2025.xlsx).
- Hlášení chyb: <https://github.com/luboshl/ha-ventbox-modbus/issues>
