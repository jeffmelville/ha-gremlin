"""Tests for Gremlin config entry setup and teardown."""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import patch

from gauger import AuthenticationError, GremlinAPIError
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.gremlin.const import (
    CONF_DEALER_ID,
    CONF_PASSWORD,
    CONF_SUBSCRIBER_ID,
    CONF_USERNAME,
)

SETUP_CLIENT = "custom_components.gremlin.GremlinClient"


async def test_setup_uses_cached_token_and_closes_client(
    hass, config_entry, mock_client, tank_report
):
    """Normal setup restores the token and never calls login()."""
    mock_client.get_tank_status.return_value = tank_report
    config_entry.add_to_hass(hass)

    with patch(SETUP_CLIENT, return_value=mock_client):
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.LOADED
    mock_client.use_token.assert_called_once_with(
        "cached-token",
        subscriber_id=12345,
        dealer_id=678,
        username="alice",
    )
    mock_client.login.assert_not_awaited()
    mock_client.get_tank_status.assert_awaited_once_with(days=30)
    assert config_entry.runtime_data.update_interval == timedelta(hours=24)
    assert CONF_PASSWORD not in config_entry.data

    assert await hass.config_entries.async_unload(config_entry.entry_id)
    await hass.async_block_till_done()
    mock_client.close.assert_awaited_once()


async def test_entities_use_one_coordinator_refresh(hass, config_entry, mock_client, tank_report):
    """All tanks and sensors share the single account-level report."""
    mock_client.get_tank_status.return_value = tank_report
    config_entry.add_to_hass(hass)

    with patch(SETUP_CLIENT, return_value=mock_client):
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

    state_entity_ids = [
        state.entity_id
        for state in hass.states.async_all("sensor")
        if state.entity_id.startswith("sensor.")
    ]
    assert len(state_entity_ids) == 10
    mock_client.get_tank_status.assert_awaited_once()
    mock_client.login.assert_not_awaited()


async def test_new_tank_is_added_after_later_refresh(hass, config_entry, mock_client, tank_report):
    """A tank added to the account appears without reloading the entry."""
    first_report = tank_report.model_copy(deep=True)
    first_report.tanks = first_report.tanks[:1]
    mock_client.get_tank_status.side_effect = [first_report, tank_report]
    config_entry.add_to_hass(hass)

    with patch(SETUP_CLIENT, return_value=mock_client):
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

    assert len(hass.states.async_all("sensor")) == 5

    await config_entry.runtime_data.async_refresh()
    await hass.async_block_till_done()

    assert len(hass.states.async_all("sensor")) == 10


async def test_no_background_poll_before_24_hours(hass, config_entry, mock_client, tank_report):
    """The coordinator performs one background refresh per day, not more."""
    mock_client.get_tank_status.return_value = tank_report
    config_entry.add_to_hass(hass)
    now = dt_util.utcnow()

    with patch(SETUP_CLIENT, return_value=mock_client):
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

    assert mock_client.get_tank_status.await_count == 1

    async_fire_time_changed(hass, now + timedelta(hours=23, minutes=59))
    await hass.async_block_till_done()
    assert mock_client.get_tank_status.await_count == 1

    async_fire_time_changed(hass, now + timedelta(hours=24, minutes=1))
    await hass.async_block_till_done()
    assert mock_client.get_tank_status.await_count == 2


async def test_missing_values_are_unknown(hass, config_entry, mock_client, tank_report):
    """Missing readings and deliveries are not replaced with zeroes."""
    mock_client.get_tank_status.return_value = tank_report
    config_entry.add_to_hass(hass)

    with patch(SETUP_CLIENT, return_value=mock_client):
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

    empty_tank_states = [
        state
        for state in hass.states.async_all("sensor")
        if state.attributes.get("friendly_name", "").startswith("Garage ")
    ]
    assert len(empty_tank_states) == 5
    assert all(state.state == STATE_UNKNOWN for state in empty_tank_states)


async def test_failed_update_marks_entities_unavailable(
    hass, config_entry, mock_client, tank_report
):
    """A transient cloud error makes entities unavailable without unloading."""
    mock_client.get_tank_status.side_effect = [
        tank_report,
        RuntimeError("cloud unavailable"),
    ]
    config_entry.add_to_hass(hass)

    with patch(SETUP_CLIENT, return_value=mock_client):
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()
        await config_entry.runtime_data.async_refresh()
        await hass.async_block_till_done()

    assert any(state.state == STATE_UNAVAILABLE for state in hass.states.async_all("sensor"))
    assert config_entry.state is ConfigEntryState.LOADED


async def test_options_change_reloads_with_new_interval(
    hass, config_entry, mock_client, tank_report
):
    """Changing the polling option reloads the coordinator at that interval."""
    from custom_components.gremlin.const import CONF_SCAN_INTERVAL_HOURS

    mock_client.get_tank_status.return_value = tank_report
    config_entry.add_to_hass(hass)

    with patch(SETUP_CLIENT, return_value=mock_client):
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()
        assert config_entry.runtime_data.update_interval == timedelta(hours=24)

        result = await hass.config_entries.options.async_init(config_entry.entry_id)
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {CONF_SCAN_INTERVAL_HOURS: "12"}
        )
        assert result["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()

    assert config_entry.options[CONF_SCAN_INTERVAL_HOURS] == 12
    assert config_entry.runtime_data.update_interval == timedelta(hours=12)


async def test_rejected_token_starts_reauth_and_closes_client(hass, config_entry, mock_client):
    """An expired token prompts for a new one instead of retrying forever."""
    mock_client.get_tank_status.side_effect = AuthenticationError("rejected")
    config_entry.add_to_hass(hass)

    with patch(SETUP_CLIENT, return_value=mock_client):
        assert not await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.SETUP_ERROR
    mock_client.login.assert_not_awaited()
    mock_client.close.assert_awaited_once()
    assert any(
        flow["context"].get("source") == "reauth"
        and flow["context"].get("entry_id") == config_entry.entry_id
        for flow in hass.config_entries.flow.async_progress()
    )


async def test_transient_setup_failure_retries_without_leaking_client(
    hass, config_entry, mock_client
):
    """A cloud outage schedules setup retry and closes the failed client."""
    mock_client.get_tank_status.side_effect = GremlinAPIError("service down")
    config_entry.add_to_hass(hass)

    with patch(SETUP_CLIENT, return_value=mock_client):
        assert not await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.SETUP_RETRY
    mock_client.close.assert_awaited_once()


async def test_reauth_starts_when_cached_token_is_missing(hass, config_entry, mock_client):
    """A tokenless entry asks for credentials instead of retrying forever."""
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        config_entry,
        data={
            CONF_USERNAME: "alice",
            CONF_SUBSCRIBER_ID: 12345,
            CONF_DEALER_ID: 678,
        },
    )

    with patch(SETUP_CLIENT, return_value=mock_client):
        assert not await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert any(
        flow["context"].get("source") == "reauth"
        and flow["context"].get("entry_id") == config_entry.entry_id
        for flow in flows
    )
