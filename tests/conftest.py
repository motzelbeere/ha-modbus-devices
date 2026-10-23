"""Test setup: make custom_components importable from the repo root.

Needs homeassistant, pymodbus and pytest in the Python environment.
No Modbus connection and no running Home Assistant is used.
"""

from pathlib import Path
import sys

import homeassistant  # noqa: F401  first: HA may replace voluptuous on import

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
