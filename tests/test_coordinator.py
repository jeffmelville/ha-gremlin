"""Tests for Gremlin polling policy and error mapping."""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest
from gauger import AuthenticationError, GremlinAPIError
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import UpdateFailed
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.gremlin.const import CONF_SCAN_INTERVAL_HOURS, DOMAIN
from custom_components.gremlin.coordinator import (
    GremlinDataUpdateCoordinator,
    scan_interval_hours,
)


@pytest.mark.parametrize(
    ("options", "expected_hours"),
    [
        ({}, 24),
        ({CONF_SCAN_INTERVAL_HOURS: 24}, 24),
        ({CONF_SCAN_INTERVAL_HOURS: 12}, 12),
        ({CONF_SCAN_INTERVAL_HOURS: 6}, 24),
        ({CONF_SCAN_INTERVAL_HOURS: 1}, 24),
        ({CONF_SCAN_INTERVAL_HOURS: "not-a-number"}, 24),
        ({CONF_SCAN_INTERVAL_HOURS: 36}, 24),
    ],
)
def test_polling_interval_is_never_shorter_than_12_hours(options, expected_hours):
    """Misconfiguration cannot cause aggressive polling."""
    entry = MockConfigEntry(domain=DOMAIN, options=options)
    assert scan_interval_hours(entry) == expected_hours


def test_coordinator_uses_configured_interval(hass, mock_client):
    """The coordinator schedules at the configured 12- or 24-hour interval."""
    entry = MockConfigEntry(domain=DOMAIN, options={CONF_SCAN_INTERVAL_HOURS: 12})
    coordinator = GremlinDataUpdateCoordinator(hass, entry, mock_client)
    assert coordinator.update_interval == timedelta(hours=12)


async def test_authentication_failure_triggers_reauth(hass, config_entry):
    """A rejected cached token starts Home Assistant's reauth flow."""
    client = MagicMock()
    client.get_tank_status = AsyncMock(side_effect=AuthenticationError("rejected"))
    coordinator = GremlinDataUpdateCoordinator(hass, config_entry, client)

    with pytest.raises(ConfigEntryAuthFailed):
        await coordinator._async_update_data()


@pytest.mark.parametrize(
    "error",
    [
        GremlinAPIError("service error"),
        OSError("network error"),
        ValueError("bad response"),
    ],
)
async def test_transient_failure_marks_update_failed(hass, config_entry, error):
    """Service, transport, and malformed responses are retryable."""
    client = MagicMock()
    client.get_tank_status = AsyncMock(side_effect=error)
    coordinator = GremlinDataUpdateCoordinator(hass, config_entry, client)

    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()
