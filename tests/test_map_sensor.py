"""Sensor tests for map: translation, unknown values, raw_value, slave_count.

The entities are built without hass; the Modbus read is mocked and
async_write_ha_state is replaced. `state` is HA's own SensorEntity.state,
so HA's enum validation (value must be in options) is exercised for real.
"""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.modbus import SENSOR_SCHEMA
from custom_components.modbus.sensor import ModbusRegisterSensor, SlaveSensor
from custom_components.modbus.validators import (
    map_options,
    map_value,
    struct_validator,
)

MAP = {0: "Standby", 1: "Heizen", 10: "Sommerbetrieb"}


def _entry(**extra) -> dict:
    conf = {"name": "WP Betriebszustand", "address": 1003, "data_type": "uint16"}
    return struct_validator(SENSOR_SCHEMA(conf | extra))


def _sensor(entry: dict, registers: list[int] | None) -> ModbusRegisterSensor:
    hub = MagicMock()
    hub.name = "lambda"
    hub.async_pb_call = AsyncMock(
        return_value=None if registers is None else SimpleNamespace(registers=registers)
    )
    slave_count = entry.get("slave_count", 0)
    sensor = ModbusRegisterSensor(None, hub, entry, slave_count)
    sensor.entity_id = "sensor.wp_betriebszustand"
    sensor.async_write_ha_state = MagicMock()
    if slave_count:
        sensor._coordinator = MagicMock()
    asyncio.run(sensor._async_update())
    return sensor


def _slave(entry: dict, data: list | None, idx: int = 0) -> SlaveSensor:
    sensor = SlaveSensor(MagicMock(data=data), idx, entry, "lambda")
    sensor.entity_id = "sensor.wp_betriebszustand_1"
    sensor.async_write_ha_state = MagicMock()
    sensor._handle_coordinator_update()
    return sensor


def test_map_value_and_options() -> None:
    assert map_value(1, MAP, None) == "Heizen"
    assert map_value(99, MAP, None) is None
    assert map_value(99, MAP, "Unbekannt") == "Unbekannt"
    assert map_value(None, MAP, "Unbekannt") is None
    assert map_options({0: "Aus", 1: "An", 2: "Aus"}, "Aus") == ["Aus", "An"]
    assert map_options(MAP, "Unbekannt") == [*MAP.values(), "Unbekannt"]


def test_known_value() -> None:
    sensor = _sensor(_entry(map=MAP), [10])
    assert sensor.state == "Sommerbetrieb"
    assert sensor.device_class == "enum"
    assert sensor.options == ["Standby", "Heizen", "Sommerbetrieb"]
    assert sensor.extra_state_attributes == {"raw_value": 10}
    assert sensor.unique_id is None


def test_unknown_value_without_default(caplog: pytest.LogCaptureFixture) -> None:
    sensor = _sensor(_entry(map=MAP), [99])
    assert sensor.state is None  # HA writes "unknown", no ValueError
    assert sensor.extra_state_attributes == {"raw_value": 99}
    assert "value 99 not in map" in caplog.text
    caplog.clear()
    asyncio.run(sensor._async_update())
    assert "not in map" not in caplog.text  # warned only once per value


def test_ha_enum_check_is_active() -> None:
    """Guard for the tests above: HA raises for a state outside options."""
    sensor = _sensor(_entry(map=MAP), [1])
    sensor._attr_native_value = "99"
    with pytest.raises(ValueError, match="not in the list of options"):
        sensor.state


def test_unknown_value_with_default() -> None:
    sensor = _sensor(_entry(map=MAP, map_default="Unbekannt"), [99])
    assert sensor.state == "Unbekannt"
    assert "Unbekannt" in sensor.options
    assert sensor.extra_state_attributes == {"raw_value": 99}


def test_nan_value() -> None:
    sensor = _sensor(_entry(map=MAP, nan_value="0xFFFF"), [0xFFFF])
    assert sensor.state is None
    assert sensor.extra_state_attributes == {"raw_value": None}


def test_signed_and_swapped() -> None:
    sensor = _sensor(_entry(map={-1: "Fehler"}, data_type="int16"), [0xFFFF])
    assert sensor.state == "Fehler"
    entry = _entry(map={65536: "Hoch"}, data_type="uint32", swap="word")
    assert _sensor(entry, [0, 1]).state == "Hoch"


def test_read_error_unavailable() -> None:
    sensor = _sensor(_entry(map=MAP), None)
    assert sensor.available is False


def test_slave_count() -> None:
    entry = _entry(map=MAP, slave_count=2, unique_id="wp_status")
    sensor = _sensor(entry, [1, 10, 99])
    assert sensor.state == "Heizen"
    data = sensor._coordinator.async_set_updated_data.call_args[0][0]
    assert data == [1, 10, 99]

    first = _slave(entry, data, 0)
    assert first.state == "Sommerbetrieb"
    assert first.unique_id == "wp_status_1"
    assert first.options == sensor.options
    second = _slave(entry, data, 1)
    assert second.state is None
    assert second.extra_state_attributes == {"raw_value": 99}


def test_restore_only_valid_options() -> None:
    sensor = _slave(_entry(map=MAP, slave_count=1), None)
    assert sensor._map_restored_value("Heizen") == "Heizen"
    assert sensor._map_restored_value("unavailable") is None
    assert sensor._map_restored_value("Alter Text") is None


def test_without_map_unchanged() -> None:
    sensor = _sensor(_entry(), [10])
    assert sensor.state == "10"
    assert sensor.device_class is None
    assert sensor.options is None
    assert sensor.extra_state_attributes is None
    assert sensor._map_restored_value("unavailable") == "unavailable"

    entry = _entry(slave_count=1)
    data_sensor = _sensor(entry, [1, 99])
    data = data_sensor._coordinator.async_set_updated_data.call_args[0][0]
    slave = _slave(entry, data, 0)
    assert slave.state == 99
    assert slave.extra_state_attributes is None
