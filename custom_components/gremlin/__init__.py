"""Set up the Gremlin integration."""

from __future__ import annotations

from gauger import GremlinClient
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady

from .const import (
    CONF_DEALER_ID,
    CONF_SUBSCRIBER_ID,
    CONF_TOKEN,
    CONF_USERNAME,
    PLATFORMS,
)
from .coordinator import GremlinDataUpdateCoordinator

type GremlinConfigEntry = ConfigEntry[GremlinDataUpdateCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: GremlinConfigEntry) -> bool:
    """Set up Gremlin from a config entry."""
    token = entry.data.get(CONF_TOKEN)
    if not token:
        raise ConfigEntryAuthFailed("The cached Gremlin access token is missing")

    client = GremlinClient(use_keyring=False)
    client.use_token(
        token,
        subscriber_id=entry.data.get(CONF_SUBSCRIBER_ID),
        dealer_id=entry.data.get(CONF_DEALER_ID),
        username=entry.data.get(CONF_USERNAME),
    )
    coordinator = GremlinDataUpdateCoordinator(hass, entry, client)

    try:
        await coordinator.async_config_entry_first_refresh()
        entry.runtime_data = coordinator
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except ConfigEntryAuthFailed:
        await client.close()
        raise
    except ConfigEntryNotReady:
        await client.close()
        raise
    except Exception:
        await client.close()
        raise

    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: GremlinConfigEntry) -> bool:
    """Unload a Gremlin config entry."""
    if unloaded := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        await entry.runtime_data.client.close()
    return unloaded


async def _async_reload_entry(hass: HomeAssistant, entry: GremlinConfigEntry) -> None:
    """Reload the entry after options or credentials change."""
    await hass.config_entries.async_reload(entry.entry_id)
