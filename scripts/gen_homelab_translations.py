#!/usr/bin/env python3
"""Generate the translation entries of the Daly homelab fork.

The setting names are part of the protocol table, so they are generated from
``custom_components/bms_ble/daly_protocol.py`` instead of being maintained by
hand in three JSON files.

Usage: python3 scripts/gen_homelab_translations.py
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
COMPONENT = ROOT / "custom_components" / "bms_ble"

EXCEPTIONS = {
    "write_disabled": {
        "message": "Parameter writing is disabled. Enable 'allow_write' in the "
        "integration options first."
    },
    "write_failed": {
        "message": "Could not write {entity}: {reason}",
    },
    "write_range": {
        "message": "Value rejected for {entity}: {reason}",
    },
}

EXCEPTIONS_DE = {
    "write_disabled": {
        "message": "Parametrisieren ist ausgeschaltet. Zuerst in den "
        "Integrationsoptionen „allow_write“ aktivieren."
    },
    "write_failed": {
        "message": "{entity} konnte nicht geschrieben werden: {reason}",
    },
    "write_range": {
        "message": "Wert für {entity} abgelehnt: {reason}",
    },
}

OPTIONS = {
    "allow_write": "Allow writing BMS parameters",
}
OPTIONS_DESC = {
    "allow_write": "Enables the number/switch/select entities of the Daly "
    "parameters (cell and pack voltage limits, current/temperature protections, "
    "balancing, MOS switches). Leave this off to keep the integration read-only.",
}
OPTIONS_DE = {"allow_write": "Schreiben von BMS-Parametern erlauben"}
OPTIONS_DESC_DE = {
    "allow_write": "Schaltet die Number-/Switch-/Select-Entitäten der "
    "Daly-Parameter frei (Zell- und Packspannungsgrenzen, Strom- und "
    "Temperaturschutz, Balancing, MOS-Schalter). Aus lassen = Integration "
    "bleibt rein lesend.",
}

SENSOR_NAMES = {
    "daly_faults": ("Fault details", "Fehlerdetails"),
}


def load_protocol():
    """Import the pure protocol module without the integration package."""
    spec = importlib.util.spec_from_file_location(
        "daly_protocol", COMPONENT / "daly_protocol.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules["daly_protocol"] = module
    spec.loader.exec_module(module)
    return module


def build(protocol, german: bool) -> dict:
    """Return the translation subtree for the homelab entities/options."""
    language = "de" if german else "en"
    entity: dict[str, dict] = {"number": {}, "switch": {}, "select": {}, "sensor": {}}
    for setting in protocol.DALY_SETTINGS:
        entity[setting.kind][f"daly_{setting.key}"] = {"name": setting.text(language)}
    for key, (name_en, name_de) in SENSOR_NAMES.items():
        entity["sensor"][key] = {"name": name_de if german else name_en}

    return {
        "entity": {kind: values for kind, values in entity.items() if values},
        "exceptions": EXCEPTIONS_DE if german else EXCEPTIONS,
        "options": {
            "step": {
                "init": {
                    "data": OPTIONS_DE if german else OPTIONS,
                    "data_description": OPTIONS_DESC_DE if german else OPTIONS_DESC,
                }
            }
        },
    }


def merge(target: dict, source: dict) -> dict:
    """Deep merge source into target (source wins)."""
    for key, value in source.items():
        if isinstance(value, dict) and isinstance(target.get(key), dict):
            merge(target[key], value)
        else:
            target[key] = value
    return target


def main() -> None:
    """Write strings.json and the en/de translations."""
    protocol = load_protocol()
    targets = {
        COMPONENT / "strings.json": build(protocol, german=False),
        COMPONENT / "translations" / "en.json": build(protocol, german=False),
        COMPONENT / "translations" / "de.json": build(protocol, german=True),
    }
    for path, additions in targets.items():
        data = json.loads(path.read_text()) if path.exists() else {}
        merge(data, additions)
        path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False, sort_keys=False) + "\n"
        )
        print(f"updated {path.relative_to(ROOT)}")  # noqa: T201


if __name__ == "__main__":
    main()
