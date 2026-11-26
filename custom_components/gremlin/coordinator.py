"""Data update coordinator for Gremlin tank readings."""

from __future__ import annotations

import logging
from datetime import timedelta

from gauger import AuthenticationError, GremlinAPIError, GremlinClient
from gauger.models import TankStatusReport
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_SCAN_INTERVAL_HOURS,
    DEFAULT_SCAN_INTERVAL_HOURS,
    DOMAIN,
    LEVELS_WINDOW_DAYS,
)

_LOGGER = logging.getLogger(__name__)


def scan_interval_hours(entry: ConfigEntry) -> int:
    """Return the configured polling interval in hours."""
    value = entry.options.get(CONF_SCAN_INTERVAL_HOURS, DEFAULT_SCAN_INTERVAL_HOURS)
    try:
        hours = int(value)
    except TypeError, ValueError:
        _LOGGER.warning("Invalid Gremlin scan interval %r; using 24 hours", value)
        return DEFAULT_SCAN_INTERVAL_HOURS
    if hours not in (12, 24):
        _LOGGER.warning("Unsupported Gremlin scan interval %s; using 24 hours", hours)
        return DEFAULT_SCAN_INTERVAL_HOURS
    return hours


class GremlinDataUpdateCoordinator(DataUpdateCoordinator[TankStatusReport]):
    """Fetch one account-level report for all tanks and entities."""

    config_entry: ConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: ConfigEntry,
        client: GremlinClient,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name=DOMAIN,
            update_interval=timedelta(hours=scan_interval_hours(config_entry)),
            always_update=False,
        )
        self.client = client

    async def _async_update_data(self) -> TankStatusReport:
        """Fetch the latest tank report."""
        try:
            return await self.client.get_tank_status(days=LEVELS_WINDOW_DAYS)
        except AuthenticationError as err:
            raise ConfigEntryAuthFailed(
                "The Gremlin access token was rejected; reauthentication is required"
            ) from err
        except GremlinAPIError as err:
            raise UpdateFailed(f"Error communicating with Gremlin: {err}") from err
        except Exception as err:
            raise UpdateFailed(f"Unexpected error communicating with Gremlin: {err}") from err
