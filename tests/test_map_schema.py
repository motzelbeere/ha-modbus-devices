"""Schema tests for the optional sensor keys map / map_default."""

from homeassistant.util.yaml import load_yaml
import pytest
import voluptuous as vol

from conftest import REPO_ROOT
from custom_components.modbus import CONFIG_SCHEMA, DOMAIN

MAP = {0: "Standby", 1: "Heizen", 10: "Sommerbetrieb"}


def _hub(sensor: dict, in_device: bool = False) -> dict:
    hub = {"name": "lambda", "type": "tcp", "host": "127.0.0.1", "port": 502}
    if in_device:
        hub["devices"] = [
            {"name": "Lambda EU13L", "device_address": 1, "sensors": [sensor]}
        ]
    else:
        hub["sensors"] = [sensor]
    return hub


def _validate(sensor: dict, in_device: bool = False) -> dict:
    hub = CONFIG_SCHEMA({DOMAIN: [_hub(sensor, in_device)]})[DOMAIN][0]
    if in_device:
        return hub["devices"][0]["sensors"][0]
    return hub["sensors"][0]


def _sensor(**extra) -> dict:
    return {"name": "WP Betriebszustand", "address": 1003, "data_type": "uint16"} | extra


@pytest.mark.parametrize("in_device", [False, True])
def test_map_valid(in_device: bool) -> None:
    conf = _validate(_sensor(map=MAP, map_default="Unbekannt"), in_device)
    assert conf["map"] == MAP
    assert conf["map_default"] == "Unbekannt"


def test_map_keys_coerced() -> None:
    conf = _validate(_sensor(map={"2": "Brauchwasser", "0x10": "EVU-Sperre", -1: "x"}))
    assert conf["map"] == {2: "Brauchwasser", 16: "EVU-Sperre", -1: "x"}


@pytest.mark.parametrize(
    "extra",
    [
        {"map_default": "Unbekannt"},
        {"map": {}},
        {"map": {1.5: "x"}},
        {"map": {"Heizen": 1}},
        {"map": {1: None}},
        {"map": MAP, "data_type": "float32"},
        {"map": MAP, "data_type": "string", "count": 2},
        {"map": MAP, "data_type": "custom", "count": 1, "structure": ">h"},
        {"map": MAP, "scale": 0.1},
        {"map": MAP, "offset": 1},
        {"map": MAP, "precision": 1},
        {"map": MAP, "min_value": 0},
        {"map": MAP, "max_value": 10},
        {"map": MAP, "zero_suppress": 1},
        {"map": MAP, "unit_of_measurement": "°C"},
        {"map": MAP, "state_class": "measurement"},
        {"map": MAP, "device_class": "temperature"},
    ],
    ids=lambda e: ",".join(k for k in e if k != "map") or str(e.get("map")),
)
def test_map_illegal(extra: dict) -> None:
    with pytest.raises(vol.Invalid):
        _validate(_sensor(**extra))


@pytest.mark.parametrize(
    "extra",
    [
        {"device_class": "enum"},
        {"nan_value": "0xFFFF"},
        {"data_type": "int32", "swap": "word"},
        {"slave_count": 3},
        {"unique_id": "lambda_wp_betriebszustand", "scan_interval": 15},
        {"input_type": "input", "slave": 1},
    ],
    ids=lambda e: ",".join(e),
)
def test_map_allowed_combinations(extra: dict) -> None:
    conf = _validate(_sensor(map=MAP, **extra))
    assert conf["map"] == MAP


def test_illegal_message_is_clear() -> None:
    with pytest.raises(vol.Invalid, match="`scale` illegal with `map`"):
        _validate(_sensor(map=MAP, scale=0.1))


@pytest.mark.parametrize(
    "path",
    sorted((REPO_ROOT / "example_configs").glob("*.yaml")),
    ids=lambda p: p.name,
)
def test_example_configs_valid(path) -> None:
    CONFIG_SCHEMA({DOMAIN: load_yaml(path)})


def test_without_map_no_new_keys() -> None:
    conf = _validate(_sensor())
    assert "map" not in conf
    assert "map_default" not in conf
