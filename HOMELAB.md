# Homelab fork of BMS_BLE-HA (Daly extensions)

This is a fork of [`patman15/BMS_BLE-HA`](https://github.com/patman15/BMS_BLE-HA)
for the two Daly BLE modules in this homelab (garage, shed). It adds exactly the
two things the upstream project deliberately does **not** provide (see the
upstream README section "Can I have control functionality of my BMS
integrated?"):

1. **Readable fault codes.** Upstream returns only a number (`problem_code`,
   e.g. `0xC000000000`) as a sensor attribute. This fork decodes the eight
   `0x98` alarm bytes and exposes a text sensor
   `sensor.<bms>_fehlerdetails` with every active bit, its severity and stable
   keys.
2. **Parameter writing like the DALY app.** Thresholds and switches of the
   "SMART BMS" app (D2/Modbus variant) are available as number/switch/select
   entities – read-only by default, writing has to be enabled in the
   integration options (`allow_write`).

The register and bit tables are **not** guessed: they are taken from the
documented analysis of the official DALY APKs in `fl4p/batmon-ha`,
`doc/dev/DALY_PROTOCOL.md` (decompiled 2026-11-23 from SMART BMS 4.0.52 and
SMART BMS Pro V3.4.0). Only the D2 variant of the `DL-…` / `JHB-…` BLE modules
is implemented; for the newer `0x81` protocol (DALY BMS 4.x) the fault bits are
not decoded (log message only, the code stays a number).

> **Warning:** a BMS is a safety-critical device. Wrong thresholds can damage
> the battery, shorten its life or, in the worst case, cause a fire. Writes are
> therefore executed with read-back verification only, and destructive app
> commands (restart, factory reset, zero-current calibration, lock/unlock) are
> **not** implemented.

## Features

### Fault details (new sensor)

`sensor.<bms>_fehlerdetails`

* State: the active faults, one per line, in the UI language, e.g.
  `Ladestand zu niedrig Stufe 1 [warn]` /
  `Ladestand zu niedrig Stufe 2 [protect]`.
* Attributes: `problem_code` (raw value as hex), `fault_count`, `fault_keys`,
  `fault_texts`, `fault_severities`, `registers` (origin of the bits: D2
  `0x3A`–`0x3D`), `last_write` (result of the last parameter write) and
  `raw_settings` (the complete raw parameter block `0x80`–`0xEF`, for registers
  the DALY app uses but the decompiled table does not name, e.g. the SOC
  protection thresholds).
* The existing `problem` binary sensor is unchanged, so existing automations
  keep working.

Severities: `info` (e.g. battery full), `warn` (level 1), `protect` (level 2,
protection tripped), `fault` (hardware/communication failure).

### Parameters (D2 only, writing after `allow_write`)

Reading always, writing only after enabling the option:

| Group | Entities |
|---|---|
| Capacity | `number.…_nennkapazitaet`, `number.…_wartezeit_bis_schlafmodus` |
| Cell voltage | `…_zell_ueberspannung_stufe_1/2`, `…_zell_unterspannung_stufe_1/2` |
| Pack voltage | `…_pack_ueberspannung_stufe_1/2`, `…_pack_unterspannung_stufe_1/2` |
| Current | `…_ladestrom_zu_hoch_stufe_1/2`, `…_entladestrom_zu_hoch_stufe_1/2` |
| Temperature | charge/discharge over/under-temperature L1/L2, MOS over-temperature, heating on/off |
| Cell deviation | `…_zelldifferenz_stufe_1/2`, `…_temperaturdifferenz_stufe_1/2` |
| Balancing | start voltage, start difference, balance current, active balancer (switch) |
| Switches | charge/discharge MOSFET (disabled by default), heating |
| Chemistry | `select.…_zellchemie` (LiFePO4/NMC/LTO, risky → disabled by default) |
| State of charge | `number.…_ladestand_setzen` (risky → disabled by default) |

All writable entities are in the **configuration** category. Risky entities
(charge/discharge MOSFET, set SOC, cell chemistry) are disabled by default in
the entity registry and have to be enabled explicitly.

**Not implemented (on purpose):** BMS restart (`0xF0`), zero-current
calibration (`0xF2`), factory reset (`0xF3`), lock/unlock (`0xE2`), clock,
password, communication/inverter protocol, board/cell-count configuration,
forced start.

### Known limits / to verify

* **Current thresholds:** scaling is `(raw − 30000) × 0.1 A` and
  `|raw − 30000| × 0.1 A` for charge current, per the app analysis. Compare the
  displayed values with the DALY app before the first write.
* After every write the complete parameter block is read back and the written
  register is compared. On mismatch the entity raises `write_failed` and the
  `homelab_write_result` / `last_write` data shows the details.
* The parameter block is read every 20 update cycles (10 min at a 30 s
  interval) and immediately after each write.
* D2 only (`DL-…`, `JHB-…`). `0x81` modules get neither settings nor fault
  texts.

## Updates (upstream stays wired in)

The repo is a GitHub fork; `upstream` points to `patman15/BMS_BLE-HA` and
`origin` to the local Hearthforge mirror.

```fish
# fetch the newest upstream state and rebase the homelab commits onto it
./scripts/sync-upstream.fish          # fetches upstream/main, rebases `homelab`

# bump the version (scheme: upstream version + incrementing patch counter),
# commit, tag and create the release with the bms_ble.zip asset
./scripts/release.fish 2.20.2 "Daly: ..."
```

Releases are plain (non pre-) releases because the Home Assistant marketplace
only offers pre-releases with "show beta" enabled.

## Installation in Home Assistant (marketplace, HA 2026.12+)

1. Marketplace → repositories → add custom repository
   `dobo290/BMS_BLE-HA`, category `integration`.
2. The official `patman15/BMS_BLE-HA` repository must not stay *installed*:
   both provide the domain `bms_ble`, and the marketplace refuses a second
   repository for the same domain (`integration_owned`). A normal *uninstall*
   is refused as well (`repository_in_use`) as long as config entries for
   `bms_ble` exist – and deleting those would drop the entity history.
   For the switch, clear the `installed` flag of the upstream repository in
   `.storage/marketplace.repositories` (id `766648885`) with Home Assistant
   **stopped**, add `patman15/BMS_BLE-HA` to `ignored_repositories` in
   `.storage/marketplace.common`, start HA and install the fork. Config
   entries, entities and history stay untouched (same domain, same
   `unique_id`s).
3. Reload the integration or restart Home Assistant.

The fork is the only installed owner of `bms_ble` afterwards, so marketplace
updates and update notifications come from this repository.

## Layout of the homelab changes

New files (conflict-free on an upstream rebase):

| File | Purpose |
|---|---|
| `custom_components/bms_ble/daly_protocol.py` | pure tables/decoder (no HA imports), unit tested |
| `custom_components/bms_ble/daly_ext.py` | Daly driver: fault decoding, settings read/write |
| `custom_components/bms_ble/homelab.py` | HA entities (fault sensor, number/switch/select) |
| `custom_components/bms_ble/number.py`, `switch.py`, `select.py` | platforms |
| `scripts/gen_homelab_translations.py` | generates the entity names from the table |

Small hooks in upstream files (marked `homelab fork`): `__init__.py` (platforms
+ Daly driver mapping), `coordinator.py` (`bms` property), `const.py`
(`CONF_ALLOW_WRITE`), `config_flow.py` (Daly detection by manufacturer ID +
`allow_write` option), `sensor.py` (fault detail sensor), `manifest.json` (Daly
matchers, `0x180f` matcher removed).

## Tests

```fish
python3 -m pytest -o addopts="" --noconftest tests/test_daly_protocol.py
python3 scripts/gen_homelab_translations.py     # regenerate strings
```
