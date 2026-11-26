"""Constants for the Gremlin integration."""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "gremlin"
NAME = "Gremlin"

CONF_USERNAME = "username"
CONF_PASSWORD = "password"
CONF_TOKEN = "token"
CONF_SUBSCRIBER_ID = "subscriber_id"
CONF_DEALER_ID = "dealer_id"
CONF_SCAN_INTERVAL_HOURS = "scan_interval_hours"

DEFAULT_SCAN_INTERVAL_HOURS = 24
MIN_SCAN_INTERVAL_HOURS = 12
SCAN_INTERVAL_OPTIONS = (12, 24)

DEFAULT_SCAN_INTERVAL = timedelta(hours=DEFAULT_SCAN_INTERVAL_HOURS)

# One report fetches the account and then each tank's levels. A 30-day window
# keeps those requests bounded while comfortably covering the daily readings.
LEVELS_WINDOW_DAYS = 30

PLATFORMS = ["sensor"]
