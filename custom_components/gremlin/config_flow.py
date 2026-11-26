"""Config, reauthentication, and options flows for Gremlin."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from gauger import AuthenticationError, GremlinAPIError, GremlinClient
from gauger.models import SignInResponse
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_DEALER_ID,
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL_HOURS,
    CONF_SUBSCRIBER_ID,
    CONF_TOKEN,
    CONF_USERNAME,
    DEFAULT_SCAN_INTERVAL_HOURS,
    DOMAIN,
    SCAN_INTERVAL_OPTIONS,
)
from .coordinator import scan_interval_hours

_LOGGER = logging.getLogger(__name__)

USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_USERNAME): selector.TextSelector(),
        vol.Required(CONF_PASSWORD): selector.TextSelector(
            selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
        ),
    }
)

REAUTH_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_PASSWORD): selector.TextSelector(
            selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
        ),
    }
)


class GremlinConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the Gremlin account setup flow."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the flow."""
        self._reauth_entry: ConfigEntry | None = None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle account setup started by the user."""
        errors: dict[str, str] = {}

        if user_input is not None:
            username: str = user_input[CONF_USERNAME].strip()
            password: str = user_input[CONF_PASSWORD]
            try:
                session = await self._async_validate(username, password)
            except AuthenticationError:
                errors["base"] = "invalid_auth"
            except GremlinAPIError:
                errors["base"] = "api_error"
            except Exception:
                _LOGGER.exception("Unexpected error validating Gremlin credentials")
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(username.casefold())
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=username,
                    data=self._entry_data(username, session),
                )

        suggested = {CONF_USERNAME: user_input[CONF_USERNAME]} if user_input is not None else None
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, suggested),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """Handle reauthentication after the cached token is rejected."""
        self._reauth_entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the password and replace the cached token."""
        errors: dict[str, str] = {}
        entry = self._reauth_entry
        if entry is None:
            return self.async_abort(reason="reauth_failed")

        username: str = entry.data[CONF_USERNAME]

        if user_input is not None:
            try:
                session = await self._async_validate(username, user_input[CONF_PASSWORD])
            except AuthenticationError:
                errors["base"] = "invalid_auth"
            except GremlinAPIError:
                errors["base"] = "api_error"
            except Exception:
                _LOGGER.exception("Unexpected error during Gremlin reauthentication")
                errors["base"] = "cannot_connect"
            else:
                return self.async_update_reload_and_abort(
                    entry,
                    data=self._entry_data(username, session),
                    reason="reauth_successful",
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=REAUTH_SCHEMA,
            errors=errors,
            description_placeholders={"username": username},
        )

    async def _async_validate(self, username: str, password: str) -> SignInResponse:
        """Sign in once and return the session details, never persisting the password."""
        client = GremlinClient(use_keyring=False)
        try:
            session = await client.login(username, password)
            # Verify that the account data this integration needs is accessible.
            await client.get_consumer_data()
            return session
        finally:
            await client.close()

    @staticmethod
    def _entry_data(username: str, session: SignInResponse) -> dict[str, Any]:
        """Build token-only config entry data."""
        data: dict[str, Any] = {
            CONF_USERNAME: session.user.username or username,
            CONF_TOKEN: session.token,
        }
        if session.user.subscriber_id is not None:
            data[CONF_SUBSCRIBER_ID] = session.user.subscriber_id
        if session.user.dealer_id is not None:
            data[CONF_DEALER_ID] = session.user.dealer_id
        return data

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> GremlinOptionsFlow:
        """Return the options flow."""
        return GremlinOptionsFlow()


class GremlinOptionsFlow(OptionsFlow):
    """Configure the deliberately infrequent polling interval."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Manage Gremlin options."""
        if user_input is not None:
            return self.async_create_entry(
                data={CONF_SCAN_INTERVAL_HOURS: int(user_input[CONF_SCAN_INTERVAL_HOURS])}
            )

        current_hours = scan_interval_hours(self.config_entry)
        if current_hours not in SCAN_INTERVAL_OPTIONS:
            current_hours = DEFAULT_SCAN_INTERVAL_HOURS

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_SCAN_INTERVAL_HOURS, default=str(current_hours)
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[str(value) for value in SCAN_INTERVAL_OPTIONS],
                        mode=selector.SelectSelectorMode.DROPDOWN,
                        translation_key=CONF_SCAN_INTERVAL_HOURS,
                    )
                )
            }
        )
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
        )
