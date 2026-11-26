"""Tests for Gremlin setup, reauthentication, and options flows."""

from __future__ import annotations

from unittest.mock import patch

from gauger import AuthenticationError
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.gremlin.const import (
    CONF_DEALER_ID,
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL_HOURS,
    CONF_SUBSCRIBER_ID,
    CONF_TOKEN,
    CONF_USERNAME,
    DOMAIN,
)

FLOW_CLIENT = "custom_components.gremlin.config_flow.GremlinClient"


async def test_user_flow_stores_token_not_password(hass, mock_client, sign_in_response):
    """The setup flow caches a token and never the raw password."""
    mock_client.login.return_value = sign_in_response

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    with patch(FLOW_CLIENT, return_value=mock_client):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_USERNAME: "Alice", CONF_PASSWORD: "super-secret"},
        )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Alice"
    entry = result["result"]
    assert entry.unique_id == "alice"
    assert entry.data == {
        CONF_USERNAME: "alice",
        CONF_TOKEN: "fresh-token",
        CONF_SUBSCRIBER_ID: 12345,
        CONF_DEALER_ID: 678,
    }
    assert CONF_PASSWORD not in entry.data
    assert CONF_PASSWORD not in entry.options
    mock_client.login.assert_awaited_once_with("Alice", "super-secret")
    mock_client.get_consumer_data.assert_awaited_once()
    mock_client.close.assert_awaited_once()


async def test_user_flow_invalid_auth(hass, mock_client):
    """A rejected password is reported without creating an entry."""
    mock_client.login.side_effect = AuthenticationError("Invalid username or password")

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    with patch(FLOW_CLIENT, return_value=mock_client):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_USERNAME: "alice", CONF_PASSWORD: "wrong"},
        )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}
    mock_client.close.assert_awaited_once()


async def test_user_flow_cannot_connect(hass, mock_client):
    """Transport and unexpected failures are reported as connection errors."""
    mock_client.login.side_effect = OSError("network down")

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    with patch(FLOW_CLIENT, return_value=mock_client):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_USERNAME: "alice", CONF_PASSWORD: "secret"},
        )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}
    mock_client.close.assert_awaited_once()


async def test_user_flow_rejects_duplicate_account(hass, mock_client, entry_data):
    """A normalized username cannot be configured twice."""
    existing = MockConfigEntry(
        domain=DOMAIN,
        title="alice",
        unique_id="alice",
        data=entry_data,
    )
    existing.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    with patch(FLOW_CLIENT, return_value=mock_client):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_USERNAME: "ALICE", CONF_PASSWORD: "secret"},
        )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reauth_replaces_token_without_persisting_password(
    hass, config_entry, mock_client, sign_in_response
):
    """Reauthentication replaces only the token and account metadata."""
    config_entry.add_to_hass(hass)
    mock_client.login.return_value = sign_in_response

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={
            "source": config_entries.SOURCE_REAUTH,
            "entry_id": config_entry.entry_id,
        },
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"

    with patch(FLOW_CLIENT, return_value=mock_client):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_PASSWORD: "new-password"}
        )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert config_entry.data[CONF_TOKEN] == "fresh-token"
    assert CONF_PASSWORD not in config_entry.data
    assert CONF_PASSWORD not in config_entry.options
    mock_client.login.assert_awaited_once_with("alice", "new-password")
    mock_client.close.assert_awaited_once()


async def test_options_flow_limits_polling_interval(hass, config_entry):
    """Only the two deliberately infrequent intervals are accepted."""
    config_entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "init"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SCAN_INTERVAL_HOURS: "12"}
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_SCAN_INTERVAL_HOURS: 12}
