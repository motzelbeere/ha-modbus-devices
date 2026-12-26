"""Climate temperature attributes, on HA before and after the native_* rename.

The entity is built without a running hass; the Modbus read is mocked. The
assertions go through HA's own state and capability attributes, so the same
tests are meant to pass on both sides of the rename.
"""

import asyncio
import logging
import struct
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from homeassistant.components.climate import ClimateEntity
from homeassistant.const import UnitOfTemperature

from custom_components.modbus import CLIMATE_SCHEMA
from custom_components.modbus.climate import ModbusThermostat
from custom_components.modbus.validators import struct_validator


def _thermostat(**extra) -> ModbusThermostat:
    conf = {
        "name": "WP Heizkreis",
        "address": 5004,
        "target_temp_register": 5005,
        "data_type": "int16",
        "precision": 1,
        "target_temp_scale": 0.1,
        "current_temp_scale": 0.1,
        "min_temp": 18,
        "max_temp": 28,
        "temp_step": 0.5,
    }
    hub = MagicMock()
    hub.name = "lambda"

    async def _read(_slave, address, _count, _type):
        value = 225 if address == 5005 else 213
        return SimpleNamespace(registers=list(struct.unpack(">H", struct.pack(">h", value))))

    hub.async_pb_call = AsyncMock(side_effect=_read)
    hass = MagicMock()
    hass.config.units.temperature_unit = UnitOfTemperature.CELSIUS
    entity = ModbusThermostat(hass, hub, struct_validator(CLIMATE_SCHEMA(conf | extra)))
    entity.hass = hass
    entity.entity_id = "climate.wp_heizkreis"
    return entity


@pytest.mark.parametrize(
    ("unit", "expected"),
    [("C", UnitOfTemperature.CELSIUS), ("F", UnitOfTemperature.FAHRENHEIT)],
)
def test_temperatures_and_unit(unit, expected, caplog) -> None:
    caplog.set_level(logging.WARNING)
    entity = _thermostat(temperature_unit=unit)
    asyncio.run(entity._async_update())

    native = hasattr(ClimateEntity, "native_temperature_unit")
    prefix = "native_" if native else ""
    assert getattr(entity, f"{prefix}temperature_unit") == expected
    assert getattr(entity, f"{prefix}current_temperature") == pytest.approx(21.3)
    assert getattr(entity, f"{prefix}target_temperature") == pytest.approx(22.5)

    # HA converts to the installation unit (Celsius here) and rounds
    convert = (lambda t: (t - 32) / 1.8) if unit == "F" else (lambda t: t)
    state = entity.state_attributes
    assert state["current_temperature"] == pytest.approx(convert(21.3), abs=0.5)
    assert state["temperature"] == pytest.approx(convert(22.5), abs=0.5)
    capabilities = entity.capability_attributes
    assert capabilities["min_temp"] == pytest.approx(convert(18), abs=0.5)
    assert capabilities["max_temp"] == pytest.approx(convert(28), abs=0.5)
    assert capabilities["target_temp_step"] == 0.5

    assert "deprecated" not in caplog.text.lower()
    assert "native_" not in caplog.text
