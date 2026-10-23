"""Existing configurations must validate exactly as in the baseline release.

Every example config that already exists in the baseline ref (default v1.2.0)
is validated with the baseline code and with the current code, in separate
processes. The validated configs must be identical.

Extra files (e.g. a private config) can be added, read only, with
MODBUS_EXTRA_CONFIGS=<path>[;<path>...] (os.pathsep separated).
"""

import io
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

import pytest

from conftest import REPO_ROOT

BASELINE_REF = os.environ.get("MODBUS_BASELINE_REF", "v1.2.0")
DUMP = Path(__file__).with_name("schema_dump.py")


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args], cwd=REPO_ROOT, capture_output=True, check=False
    )


def _config_files() -> list[Path]:
    files = [
        path
        for path in sorted((REPO_ROOT / "example_configs").glob("*.yaml"))
        if _git("cat-file", "-e", f"{BASELINE_REF}:example_configs/{path.name}")
        .returncode
        == 0
    ]
    extra = os.environ.get("MODBUS_EXTRA_CONFIGS", "")
    files.extend(Path(p) for p in extra.split(os.pathsep) if p)
    return files


def _dump(root: Path, path: Path) -> dict:
    proc = subprocess.run(
        [sys.executable, str(DUMP), str(root), str(path)],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)[str(path)]


@pytest.fixture(scope="session")
def baseline_root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    archive = _git("archive", "--format=zip", BASELINE_REF, "custom_components")
    assert archive.returncode == 0, archive.stderr
    root = tmp_path_factory.mktemp("baseline")
    zipfile.ZipFile(io.BytesIO(archive.stdout)).extractall(root)
    return root


@pytest.mark.parametrize("path", _config_files(), ids=lambda p: p.name)
def test_config_unchanged(baseline_root: Path, path: Path) -> None:
    assert path.is_file(), path
    assert _dump(REPO_ROOT, path) == _dump(baseline_root, path)
