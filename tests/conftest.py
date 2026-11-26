"""Shared fixtures for Gremlin integration tests."""

from __future__ import annotations

from datetime import date, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest
from gauger.models import ConsumerData, Level, SignInResponse, TankStatus, TankStatusReport, User
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.gremlin.const import (
    CONF_DEALER_ID,
    CONF_SUBSCRIBER_ID,
    CONF_TOKEN,
    CONF_USERNAME,
    DOMAIN,
)

TOKEN = "cached-token"
SUBSCRIBER_ID = 12345
DEALER_ID = 678
USERNAME = "alice"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Enable loading this repository's custom integration."""
    return None


@pytest.fixture
def entry_data() -> dict[str, object]:
    """Return token-only config entry data."""
    return {
        CONF_USERNAME: USERNAME,
        CONF_TOKEN: TOKEN,
        CONF_SUBSCRIBER_ID: SUBSCRIBER_ID,
        CONF_DEALER_ID: DEALER_ID,
    }


@pytest.fixture
def config_entry(entry_data: dict[str, object]) -> MockConfigEntry:
    """Return a Gremlin config entry."""
    return MockConfigEntry(
        domain=DOMAIN,
        title=USERNAME,
        unique_id=USERNAME,
        data=entry_data,
    )


@pytest.fixture
def sign_in_response() -> SignInResponse:
    """Return a successful sign-in response with a fresh token."""
    return SignInResponse(
        token="fresh-token",
        user=User(
            subscriber_id=SUBSCRIBER_ID,
            dealer_id=DEALER_ID,
            username=USERNAME,
            email="alice@example.com",
        ),
    )


@pytest.fixture
def mock_client() -> MagicMock:
    """Return a mock async Gremlin client."""
    client = MagicMock()
    client.use_token = MagicMock()
    client.login = AsyncMock()
    client.get_consumer_data = AsyncMock()
    client.get_tank_status = AsyncMock()
    client.close = AsyncMock()
    return client


@pytest.fixture
def tank_report() -> TankStatusReport:
    """Return a representative report with a full and an empty tank."""
    latest = Level(
        reading_date=date(2026, 11, 20),
        percent=40.0,
        volume=500.0,
    )
    return TankStatusReport(
        customer=ConsumerData(
            customer_name="Jane Doe",
            account_num="A-99",
            phone_number="5551234567",
            tanks=[],
        ),
        tanks=[
            TankStatus(
                key="16618",
                name="1",
                percent=40,
                latest=latest,
                levels=[latest],
                last_delivery=date(2026, 10, 12),
                next_delivery=date.today() + timedelta(days=3),
            ),
            TankStatus(
                key="17001",
                name="Garage",
                percent=None,
                latest=None,
                levels=[],
                last_delivery=None,
                next_delivery=None,
            ),
        ],
    )
