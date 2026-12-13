# Homelab fork of BMS_BLE-HA (Daly extensions)

Dies ist ein Fork von [`patman15/BMS_BLE-HA`](https://github.com/patman15/BMS_BLE-HA)
für die beiden Daly-BLE-Module im Homelab (Garage, Schuppen). Er ergänzt genau
zwei Dinge, die das Original aus Sicherheitsgründen bewusst **nicht** anbietet
(siehe README-Abschnitt „Can I have control functionality of my BMS
integrated?“ im Upstream-Projekt):

1. **Fehlercodes werden lesbar.** Das Original liefert nur eine Zahl
   (`problem_code`, z. B. `0xC000000000`) als Attribut. Der Fork dekodiert die
   acht `0x98`-Alarmbytes und liefert einen Text‑Sensor
   `sensor.<bms>_fehlerdetails` mit allen aktiven Bits, Schweregrad und stabilen
   Schlüsseln (siehe unten).
2. **Parameter schreiben wie in der DALY-App.** Die Schwellwerte und Schalter
   der „SMART BMS“-App (D2/Modbus-Variante) stehen als Number-/Switch-/Select-
   Entitäten bereit – standardmäßig **schreibgeschützt**, Schreiben muss in den
   Integrationsoptionen (`allow_write`) freigeschaltet werden.

Grundlage für die Register- und Bit-Tabellen ist **nicht** Reverse Engineering
durch Raten, sondern die dokumentierte Auswertung der offiziellen DALY-APKs:
`fl4p/batmon-ha`, `doc/dev/DALY_PROTOCOL.md` (dekompiliert am 2026-11-23 aus
SMART BMS 4.0.52 / SMART BMS Pro V3.4.0). Nur die D2-Variante der BLE-Module
`DL-…` / `JHB-…` ist implementiert; für das neuere `0x81`-Protokoll (DALY BMS
4.x) werden nur die Fehlerbits **nicht** dekodiert (Log-Hinweis, Code bleibt
Zahl).

> **Warnung:** Ein BMS ist ein sicherheitsrelevantes Gerät. Falsche Schwellwerte
> können die Batterie schädigen, die Lebensdauer verkürzen oder im Extremfall
> zu Brand führen. Schreibzugriffe werden deshalb nur mit
> Lese-Verifikation (Read-back) ausgeführt, und destruktive App-Befehle
> (Neustart, Werksreset, Strom-Null-Kalibrierung, Lock/Unlock) sind **nicht**
> implementiert.

## Was der Fork kann

### Fehlerdetails (neuer Sensor)

`sensor.<bms>_fehlerdetails`

* Zustand: zeilenweise die aktiven Fehler in der UI-Sprache, z. B.
  `Ladestand zu niedrig Stufe 1 [warn]` / `Ladestand zu niedrig Stufe 2 [protect]`
* Attribute:
  * `problem_code` – Rohwert als Hex,
  * `fault_count`, `fault_keys`, `fault_texts`, `fault_severities`,
  * `registers` – Herkunft der Bits (D2 `0x3A`–`0x3D`).
* Der bisherige Binärsensor `problem` bleibt unverändert, damit bestehende
  Automationen weiterlaufen.

Schweregrade: `info` (z. B. Batterie voll), `warn` (Stufe 1),
`protect` (Stufe 2, Schutz ausgelöst), `fault` (Hardware-/Kommunikationsfehler).

### Parameter (nur D2, nur nach `allow_write`)

Lesezugriff immer, Schreiben erst nach Aktivierung in den Optionen:

| Bereich | Entitäten |
|---|---|
| Kapazität | `number.…_nennkapazitaet`, `number.…_wartezeit_bis_schlafmodus` |
| Zellspannung | `…_zell_ueberspannung_stufe_1/2`, `…_zell_unterspannung_stufe_1/2` |
| Packspannung | `…_pack_ueberspannung_stufe_1/2`, `…_pack_unterspannung_stufe_1/2` |
| Strom | `…_ladestrom_zu_hoch_stufe_1/2`, `…_entladestrom_zu_hoch_stufe_1/2` |
| Temperatur | Laden/Entladen Über-/Untertemperatur je Stufe 1/2, MOS-Übertemperatur, Heizung Ein/Aus |
| Zellabweichung | `…_zelldifferenz_stufe_1/2`, `…_temperaturdifferenz_stufe_1/2` |
| Balancing | Startspannung, Startdifferenz, Balancing-Strom, aktiver Balancer (switch) |
| Schalter | Laden/Entladen über MOS (switch, standardmäßig deaktiviert), Heizung (switch) |
| Chemie | `select.…_zellchemie` (LiFePO4/NMC/LTO, riskant → standardmäßig deaktiviert) |
| Ladestand | `number.…_ladestand_setzen` (riskant → standardmäßig deaktiviert) |

Alle schreibenden Entitäten liegen in der Kategorie **Konfiguration**.
Risikoreiche Entitäten (`Laden/Entladen über MOS`, `Ladestand setzen`,
`Zellchemie`) sind in der Registry standardmäßig **deaktiviert** und müssen
bewusst freigeschaltet werden.

**Nicht implementiert (bewusst):** BMS-Neustart (`0xF0`), Strom-Null-
Kalibrierung (`0xF2`), Werksreset (`0xF3`), Lock/Unlock (`0xE2`), Uhrzeit,
Passwort, Kommunikations-/Inverter-Protokoll, Board-/Zellzahl-Konfiguration,
Forced Start.

### Bekannte Grenzen / zu prüfen

* **Stromschwellen:** Die Skalierung ist laut App-Doku `(raw − 30000) × 0,1 A`
  bzw. `|raw − 30000| × 0,1 A` beim Ladestrom. Vor dem ersten Schreiben die
  angezeigten Werte mit der DALY-App vergleichen.
* Nach jedem Schreiben wird das komplette Parameterblock gelesen und der
  geschriebene Registerwert verglichen. Weicht er ab, meldet die Entität einen
  Fehler (`write_failed`) und das Attribut `homelab_write_result` zeigt Details.
* Die Parameter werden alle 20 Abfragezyklen (bei 30 s Intervall: 10 min)
  gelesen, zusätzlich sofort nach jedem Schreibvorgang.
* Nur D2 (`DL-…`, `JHB-…`). Bei `0x81`-Modulen bleiben Settings/Fehlertexte aus.

## Updates (Upstream bleibt eingebunden)

Das Repo ist ein GitHub-Fork; `upstream` zeigt auf `patman15/BMS_BLE-HA`.

```fish
# neuen Upstream-Stand holen und die Homelab-Commits darauf rebasen
./scripts/sync-upstream.fish          # holt upstream/main, rebased `homelab`

# danach Version erhöhen (Schema: Upstream-Version + Patch-Zähler),
# committen, taggen, Release anlegen -> CI baut bms_ble.zip
./scripts/release.fish 2.20.2 "Daly: ..."
```

Der Fork veröffentlicht normale (keine Pre-)Releases, weil das HA-Marketplace
Vorabversionen nur mit aktiviertem „Beta anzeigen“ anbietet.

## Installation im eigenen HA (Marketplace, ab HA 2026.12)

1. Marketplace → Repositories → Custom Repository hinzufügen:
   `dobo290/BMS_BLE-HA`, Kategorie `integration`.
2. Das offizielle `patman15/BMS_BLE-HA` vorher **entfernen**, sonst
   überschreibt dessen Update die Fork-Dateien. Die Config-Einträge, Entitäten
   und die Historie bleiben dabei erhalten (gleiche Domain `bms_ble`, gleiche
   `unique_id`s).
3. Nach dem Install: Integration neu laden bzw. HA neu starten.

## Struktur der Homelab-Änderungen

Neue Dateien (bei einem Upstream-Rebase konfliktfrei):

| Datei | Zweck |
|---|---|
| `custom_components/bms_ble/daly_protocol.py` | reine Tabellen/Dekoder (ohne HA-Importe), testbar |
| `custom_components/bms_ble/daly_ext.py` | Daly-Treiber: Fehlerdekodierung, Settings lesen/schreiben |
| `custom_components/bms_ble/homelab.py` | HA-Entitäten (Fault-Sensor, Number/Switch/Select) |
| `custom_components/bms_ble/number.py`, `switch.py`, `select.py` | Plattformen |
| `scripts/gen_homelab_translations.py` | erzeugt die Entitätsnamen aus der Tabelle |

Kleine Haken in Upstream-Dateien (mit `homelab fork` kommentiert):
`__init__.py` (Plattformen + Daly-Treiber-Mapping), `coordinator.py`
(`bms`-Property), `const.py` (`CONF_ALLOW_WRITE`), `config_flow.py`
(Daly-Erkennung per Hersteller-ID + Option `allow_write`), `sensor.py`
(Fehlerdetail-Sensor), `manifest.json` (Daly-Matcher, `0x180f` entfernt).

## Tests

```fish
python3 -m pytest tests/test_daly_protocol.py   # braucht kein HA
python3 scripts/gen_homelab_translations.py     # Strings neu erzeugen
```
