"""Validate modbus YAML files with CONFIG_SCHEMA of a given code root.

Usage: python schema_dump.py <code_root> <file.yaml> [...]
Prints {file: validated hub list} as sorted JSON. Runs in its own process so
two versions of custom_components.modbus can be compared.
"""

import json
import sys

root, *files = sys.argv[1:]
sys.path.insert(0, root)

from homeassistant.util.yaml import load_yaml  # noqa: E402

from custom_components.modbus import CONFIG_SCHEMA, DOMAIN  # noqa: E402

result = {path: CONFIG_SCHEMA({DOMAIN: load_yaml(path)})[DOMAIN] for path in files}
print(json.dumps(result, sort_keys=True, default=repr))
