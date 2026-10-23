# Modbus Integration with Device Support

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/hacs/integration)
[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)

A custom component for Home Assistant that extends the built-in [Modbus integration](https://github.com/home-assistant/core/tree/dev/homeassistant/components/modbus) with **device registry support** and a clean, file-based configuration structure.

> **Basis:** HA Core `dev` — `homeassistant/components/modbus`

---

## Motivation

The built-in Modbus integration treats all entities as a flat list — there is no concept of a physical device. If you have multiple Modbus devices on the same bus (e.g. a heat pump, a wallbox, and a circulation pump), all their sensors and switches appear mixed together in Home Assistant with no grouping.

This integration adds a `devices:` block to the YAML configuration. Each physical device gets its own entry in the **Home Assistant Device Registry**, with all its entities grouped under it — visible and navigable in the UI under **Settings → Devices & Services → Modbus**.

---

## Was ist neu / What's new

### `devices:` Block

Geräte werden als benannte Blöcke definiert. Alle Entities innerhalb eines Blocks werden automatisch dem Gerät im HA Device Registry zugeordnet.

Devices are defined as named blocks. All entities within a block are automatically linked to the device in the HA Device Registry.

```yaml
modbus:
  - name: my_hub
    type: tcp
    host: 192.168.1.100
    port: 502

    devices:
      - name: "Heat Pump"
        manufacturer: "Vaillant"
        model: "aroTHERM plus"
        sw_version: "3.02"
        device_address: 1
        sensors:
          - name: "Flow Temperature"
            address: 100
            data_type: float32
            unit_of_measurement: "°C"
            device_class: temperature
            state_class: measurement
        switches:
          - name: "Heating Circuit"
            address: 200
            write_type: coil

      - name: "Circulation Pump"
        manufacturer: "Grundfos"
        device_address: 2
        sensors:
          - name: "Power"
            address: 50
            data_type: uint16
            unit_of_measurement: "W"
            device_class: power
```

### Geräteeigenschaften / Device properties

| Key | Pflicht / Required | Beschreibung / Description |
|-----|--------------------|---------------------------|
| `name` | ✅ | Gerätename in der HA-Oberfläche / Device name in HA UI |
| `device_address` | ✅ | Modbus Slave-/Unit-Adresse für alle Entities dieses Geräts / Modbus slave address for all entities in this block |
| `manufacturer` | ❌ | Hersteller / Manufacturer |
| `model` | ❌ | Modellbezeichnung / Model name |
| `sw_version` | ❌ | Softwareversion / Software version |
| `hw_version` | ❌ | Hardwareversion / Hardware version |

Innerhalb eines `devices:` Blocks werden alle Standard-Plattformen unterstützt:

All standard platform sections are supported inside a `devices:` block:

`sensors:` · `switches:` · `binary_sensors:` · `covers:` · `fans:` · `lights:` · `climates:`

### `slave_count` — mehrere Kanäle aus einer Definition / multiple channels from one definition

Für Geräte mit vielen strukturell gleichen Kanälen (z.B. ein Mehrkanal-Energiezähler) kann `slave_count` (oder `virtual_count`, identisch) auf einem `sensor:`/`binary_sensor:`-Eintrag gesetzt werden. Statt jeden Kanal einzeln zu definieren, erzeugt HA `slave_count + 1` Entities, wobei die Registeradresse pro Kanal automatisch um die Registerbreite des Datentyps weitergerückt wird — gelesen wird in **einer einzigen** Modbus-Anfrage statt einer pro Kanal.

For devices with many structurally identical channels (e.g. a multi-channel energy meter), `slave_count` (alias `virtual_count`) can be set on a `sensor:`/`binary_sensor:` entry. Instead of defining every channel separately, HA generates `slave_count + 1` entities, automatically advancing the register address per channel by the data type's register width — read in a **single** Modbus request instead of one per channel.

`slave_count` funktioniert auch innerhalb eines `devices:` Blocks — alle generierten Kanal-Entities werden demselben Gerät zugeordnet:

`slave_count` also works inside a `devices:` block — all generated channel entities are grouped under the same device:

```yaml
devices:
  - name: "Multi-Channel Meter"
    manufacturer: "ACME"
    device_address: 12
    sensors:
      - name: "Channel Power"
        address: 100
        data_type: int32
        slave_count: 3   # -> 4 sensors total: "Channel Power", "Channel Power 1", "Channel Power 2", "Channel Power 3"
        unit_of_measurement: "W"
        device_class: power
```

Alle vier Sensoren erscheinen im HA UI unter dem Gerät „Multi-Channel Meter".

All four sensors appear in the HA UI under the "Multi-Channel Meter" device.

**Auch für `switches:` (Erweiterung gegenüber der nativen Integration):** Bei Sensoren/Binary-Sensoren teilen sich alle generierten Kanäle **eine** gebündelte Leseanfrage. Schalter lesen/schreiben aber grundsätzlich unabhängig voneinander (kein gemeinsamer Read), daher ist `slave_count` bei `switches:` reine Config-Verkürzung: jeder zusätzliche Kanal ist ein normaler, unabhängiger Schalter mit Adresse `address + Index`. Funktioniert genauso innerhalb eines `devices:` Blocks (Geräte-Zuordnung inklusive) und respektiert einen optionalen `verify:`-Block (dessen `address` wird ebenfalls pro Kanal verschoben).

**Also works for `switches:` (extension beyond the native integration):** For sensors/binary_sensors, all generated channels share **one** combined read request. Switches inherently read/write independently (no shared read), so `slave_count` on `switches:` is pure config brevity: each extra channel is a normal, independent switch at `address + index`. Works the same way inside a `devices:` block (including device grouping), and respects an optional `verify:` block (its `address` is shifted per channel too).

Unterstützte Plattformen / Supported platforms: `sensors:`, `binary_sensors:`, `switches:` (die ersten beiden wie in der nativen Integration, `switches:` ist eine Erweiterung dieses Forks / the first two match the native integration, `switches:` is an extension of this fork).

### `map:` — Zahlenwert als Text / numeric value as text (ab / since 1.3.0)

Viele Geräte liefern Statuscodes (z. B. `0` = Standby, `1` = Heizen). Mit dem optionalen Schlüssel `map:` übersetzt ein Sensor den Registerwert direkt in einen Text — ohne zusätzlichen Template-Sensor. Der Sensor wird zum Aufzählungs-Sensor (`device_class: enum`, die Texte sind die `options`), bleibt am Gerät und zeigt den Zahlenwert weiter im Attribut `raw_value`.

Many devices report status codes (e.g. `0` = standby, `1` = heating). With the optional key `map:` a sensor translates the register value into a text directly — no extra template sensor needed. The sensor becomes an enum sensor (`device_class: enum`, the texts are its `options`), stays attached to its device and keeps the number in the attribute `raw_value`.

```yaml
sensors:
  - name: "WP Betriebszustand"
    address: 1003
    data_type: uint16
    unique_id: lambda_wp_betriebszustand
    map:
      0: Standby
      1: Heizen
      10: Sommerbetrieb
    map_default: Unbekannt   # optional
```

| Key | Pflicht / Required | Beschreibung / Description |
|-----|--------------------|---------------------------|
| `map` | ❌ | `Wert: Text`, mindestens ein Eintrag; Schlüssel ganzzahlig oder Hex (`0x10`) / `value: text`, at least one entry; integer or hex keys |
| `map_default` | ❌ | Text für Werte, die nicht in `map` stehen (nur mit `map`) / text for values not in `map` (only with `map`) |

**Unbekannte Werte / Unknown values:** Steht ein Wert nicht in `map`, zeigt der Sensor `map_default` — ohne `map_default` ist der Zustand `unknown`. `raw_value` zeigt in beiden Fällen die Zahl, im Log erscheint pro unbekanntem Wert einmal eine Warnung. Home Assistant lehnt Enum-Zustände außerhalb der `options` ab; deshalb wird ein unbekannter Wert nie als Zustand geschrieben. `nan_value`-Treffer ergeben `unknown` mit `raw_value: null`, Lesefehler wie bisher `unavailable`.

If a value is not in `map`, the sensor shows `map_default` — without `map_default` the state is `unknown`. In both cases `raw_value` shows the number and a warning is logged once per unknown value. Home Assistant rejects enum states outside `options`, so an unknown value is never written as state. A `nan_value` hit gives `unknown` with `raw_value: null`, read errors give `unavailable` as before.

**Erlaubt / Allowed:** nur ganzzahlige Datentypen / integer data types only (`int16`, `uint16`, `int32`, `uint32`, `int64`, `uint64`), zusammen mit / together with `nan_value`, `swap`, `slave_count`/`virtual_count` (alle Kanäle teilen eine `map` / all channels share one `map`), `unique_id`, `scan_interval`, `input_type`, `slave`/`device_address`, `devices:`-Blöcken / blocks, `device_class: enum`.

**Verboten (Config-Fehler) / Illegal (config error):**

| Kombination / Combination | Grund / Reason |
|---|---|
| `data_type`: `float16/32/64`, `string`, `custom` | Kein eindeutiger Ganzzahlwert / no exact integer value |
| `scale`, `offset`, `precision`, `min_value`, `max_value`, `zero_suppress` | Würden den Rohwert vor der Zuordnung verändern / would alter the raw value before mapping |
| `unit_of_measurement`, `state_class` | Von HA für Enum-Sensoren nicht erlaubt / not allowed by HA for enum sensors |
| `device_class` ≠ `enum` | `map` setzt immer `enum` / `map` always sets `enum` |
| `map_default` ohne / without `map` | Wirkungslos / no effect |

Ohne `map:` ändert sich nichts: gleiche Entitäten, Zustände und `unique_id`s, kein zusätzliches Attribut. Wird ein bestehender numerischer Sensor auf `map:` umgestellt, wechselt er zu einem Text-Sensor; bisherige Langzeitstatistiken dieses Sensors werden nicht fortgeführt.

Without `map:` nothing changes: same entities, states and `unique_id`s, no extra attribute. Switching an existing numeric sensor to `map:` turns it into a text sensor; its previous long-term statistics are not continued.

Beispiel / Example: [`example_configs/lambda_heatpump_map.yaml`](example_configs/lambda_heatpump_map.yaml)

### Modulare Konfiguration mit `!include`

Die `configuration.yaml` bleibt kompakt. Jedes Gerät lebt in einer eigenen Datei.

Keep `configuration.yaml` compact. Each device lives in its own file.

```yaml
# configuration.yaml
modbus: !include_dir_merge_list modbus/
```

```
/config/
├── configuration.yaml
└── modbus/
    ├── heat_pump.yaml
    ├── wallbox.yaml
    ├── circulation_pump.yaml
    └── valves.yaml
```

Jede Datei beginnt direkt mit dem Hub-Eintrag (ohne übergeordneten `modbus:` Schlüssel):

Each file starts directly with the hub entry (no top-level `modbus:` key):

```yaml
# modbus/wallbox.yaml
- name: wallbox_hub
  type: tcp
  host: 192.168.1.50
  port: 502
  devices:
    - name: "Wallbox"
      manufacturer: "ACME"
      device_address: 255
      sensors:
        ...
```

---

## Installation

### Manuell / Manual

1. Den Ordner `custom_components/modbus` in das HA-Konfigurationsverzeichnis kopieren:
   Copy the `custom_components/modbus` folder into your HA config directory:
   ```
   /config/custom_components/modbus/
   ```
2. Home Assistant neu starten / Restart Home Assistant.

### HACS (empfohlen / recommended)

1. **HACS → Custom repositories** → diese Repo-URL eintragen, Kategorie **Integration**
   Add this repo URL, category **Integration**
2. „Modbus (with Device Support)" installieren / Install
3. Home Assistant neu starten / Restart Home Assistant

---

## Kompatibilität / Compatibility

| HA Version | Status |
|------------|--------|
| 2024.1+ | ✅ |
| 2026.4 | ✅ Tested |

Alle bestehenden Modbus-YAML-Optionen bleiben unverändert. Der `devices:` Block ist additiv — vorhandene flache `sensors:`, `switches:` etc. auf Hub-Ebene funktionieren weiterhin.

All existing Modbus YAML options remain unchanged. The `devices:` block is additive — existing flat `sensors:`, `switches:` etc. at hub level continue to work.

---

## Funktionsweise / How it works

Die Standard-Modbus-Integration richtet Entities über `async_load_platform` ein — ohne Config Entry. HA's Entity-Platform-Code ignoriert `device_info` in diesem Fall stillschweigend.

Diese Integration verwendet das **`SOURCE_IMPORT`-Pattern**: Die YAML-Konfiguration erzeugt automatisch einen unsichtbaren Config Entry. Dadurch wird `device_info` korrekt verarbeitet und ein Device-Registry-Eintrag angelegt.

The standard Modbus integration sets up entities via `async_load_platform` — without a Config Entry. HA's entity platform code silently ignores `device_info` in this case.

This integration uses the **`SOURCE_IMPORT` pattern**: the YAML configuration automatically creates an invisible Config Entry, which allows `device_info` to be processed correctly and a Device Registry entry to be created.

```
configuration.yaml
    ↓  async_setup() liest YAML, verarbeitet devices: Blöcke
       async_setup() reads YAML, processes devices: blocks
Config Entry (automatisch / created automatically)
    ↓  async_setup_entry() initialisiert Hub + Entities
       async_setup_entry() initialises hub + entities
Device Registry Eintrag pro devices: Block
Device Registry entry per devices: block
```

---

## Beispielkonfigurationen / Example configurations

Fertige Gerätedefinitionen unter / Ready-to-use device definitions in [`example_configs/`](example_configs/).

---

## Tests

Unit-Tests ohne Modbus-Verbindung und ohne laufendes Home Assistant. Benötigt eine Python-Umgebung mit `homeassistant`, `pymodbus` und `pytest`. `test_backward_compat.py` prüft, dass alle Beispielkonfigurationen mit dem aktuellen Code exakt so validiert werden wie mit dem Stand `v1.2.0` (`MODBUS_BASELINE_REF`); eigene Dateien lassen sich über `MODBUS_EXTRA_CONFIGS` (nur lesend) einbeziehen.

Unit tests without a Modbus connection and without a running Home Assistant. Needs a Python environment with `homeassistant`, `pymodbus` and `pytest`. `test_backward_compat.py` checks that all example configs validate exactly as with `v1.2.0` (`MODBUS_BASELINE_REF`); own files can be added read-only via `MODBUS_EXTRA_CONFIGS`.

```
python -m pytest
```

---

## Lizenz / License

Basiert auf der [Home Assistant Core Modbus Integration](https://github.com/home-assistant/core/tree/dev/homeassistant/components/modbus) der Home Assistant Mitwirkenden.
Licensed under the [Apache License 2.0](LICENSE).

Based on the [Home Assistant Core Modbus integration](https://github.com/home-assistant/core/tree/dev/homeassistant/components/modbus) by the Home Assistant contributors.
