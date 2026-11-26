"""Tests for Gremlin sensor and device mapping."""

from __future__ import annotations

from datetime import date, timedelta
from unittest.mock import patch

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import PERCENTAGE
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from custom_components.gremlin.const import DOMAIN

SETUP_CLIENT = "custom_components.gremlin.GremlinClient"


def _entities_by_key(hass, entry, tank_key="16618"):
    registry = er.async_get(hass)
    entries = er.async_entries_for_config_entry(registry, entry.entry_id)
    return {
        item.unique_id.rsplit(":", 1)[-1]: item
        for item in entries
        if f":{tank_key}:" in item.unique_id
    }


async def test_sensor_mapping(hass, config_entry, mock_client, tank_report):
    """Tank values, native units, dates, and diagnostics map correctly."""
    mock_client.get_tank_status.return_value = tank_report
    config_entry.add_to_hass(hass)

    with patch(SETUP_CLIENT, return_value=mock_client):
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

    entities = _entities_by_key(hass, config_entry)
    fill = hass.states.get(entities["fill_level"].entity_id)
    assert fill is not None
    assert fill.state == "40"
    assert fill.attributes["unit_of_measurement"] == PERCENTAGE
    assert fill.attributes["state_class"] == "measurement"
    assert "Jane Doe" not in str(fill.attributes)
    assert "levels" not in fill.attributes

    last_reading = hass.states.get(entities["last_reading"].entity_id)
    assert last_reading is not None
    assert last_reading.state == "2026-11-20"
    assert last_reading.attributes["device_class"] == SensorDeviceClass.DATE
    assert entities["last_reading"].entity_category == "diagnostic"

    last_delivery = hass.states.get(entities["last_delivery"].entity_id)
    assert last_delivery is not None
    assert last_delivery.state == "2026-10-12"

    next_delivery = hass.states.get(entities["next_delivery"].entity_id)
    assert next_delivery is not None
    assert next_delivery.state == (date.today() + timedelta(days=3)).isoformat()


async def test_remaining_oil_uses_volume_storage(hass, config_entry, mock_client, tank_report):
    """Remaining oil is exposed as a volume-storage measurement."""
    mock_client.get_tank_status.return_value = tank_report
    config_entry.add_to_hass(hass)

    with patch(SETUP_CLIENT, return_value=mock_client):
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

    entity = _entities_by_key(hass, config_entry)["remaining_oil"]
    state = hass.states.get(entity.entity_id)
    assert state is not None
    assert state.attributes["device_class"] == SensorDeviceClass.VOLUME_STORAGE
    assert state.attributes["state_class"] == "measurement"
    # Home Assistant may convert gallons to the configured display unit.
    assert float(state.state) > 0


async def test_devices_are_grouped_per_tank(hass, config_entry, mock_client, tank_report):
    """Each tank becomes its own device with stable identifiers."""
    mock_client.get_tank_status.return_value = tank_report
    config_entry.add_to_hass(hass)

    with patch(SETUP_CLIENT, return_value=mock_client):
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

    registry = dr.async_get(hass)
    devices = dr.async_entries_for_config_entry(registry, config_entry.entry_id)
    assert len(devices) == 2
    assert {device.name for device in devices} == {"Tank #1", "Garage"}
    assert all(device.manufacturer == "Angus Energy" for device in devices)
    assert all(device.model == "GREMLIN Tank Monitor" for device in devices)
    assert {(DOMAIN, "alice:16618"), (DOMAIN, "alice:17001")} == {
        identifier for device in devices for identifier in device.identifiers
    }
