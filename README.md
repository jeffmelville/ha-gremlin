# Gremlin Tank Monitor for Home Assistant

An unofficial Home Assistant integration for **GREMLIN heating-oil tank
monitors** made by Angus Energy. It uses the reverse-engineered consumer API
through the [`gauger`](https://pypi.org/project/gauger/) Python library.

> This project is not affiliated with or endorsed by Angus Energy. It only
> reads tank data from your own GREMLIN account.

## Features

- One Home Assistant device per tank, under one account config entry
- Fill level, remaining oil, last reading, last delivery, and next delivery
  sensors
- Native Home Assistant units: percent and gallons, with automatic conversion
  to litres for users on the metric unit system
- Token-only authentication: your password is used once during setup or
  reauthentication and is never stored
- Deliberately infrequent polling: **24 hours by default**, with an optional
  **12-hour** interval for sooner discovery of the daily reading
- Automatic reauthentication when the cached token is rejected
- New tanks are discovered on later refreshes without restarting HA

## Requirements

- Home Assistant **2026.10** or newer
- Python 3.14.2 or newer, as required by that Home Assistant release
- A GREMLIN app account with at least one tank
- `gauger==4.0.0` available to Home Assistant from PyPI

## Installation

### HACS

1. Add this repository as a custom HACS integration repository.
2. Install **Gremlin**.
3. Restart Home Assistant.
4. Go to **Settings → Devices & services → Add integration → Gremlin**.

### Manual

Copy `custom_components/gremlin` into your Home Assistant
`config/custom_components/` directory and restart Home Assistant.

## Configuration

Enter the same username and password you use in the GREMLIN mobile app. The
integration signs in, keeps the returned access token in the config entry, and
discards the password. The password is never written to the config entry or
its options.

If the token expires or is rejected, Home Assistant asks for the password again
and replaces the token. Tank devices and entity history are preserved.

## Polling behavior

GREMLIN readings normally arrive once a day. The integration fetches **one
account report per polling interval**, shared by every tank and entity:

| Interval | Account reports per day |
| --- | --- |
| 24 hours (default) | 1 |
| 12 hours (optional) | 2 |

For an account with N tanks, each report costs one customer/tank-list request
plus one levels request per tank. No entity polls independently.

A newly published reading can therefore take up to the configured interval to
appear. Use Home Assistant's manual refresh when you need an immediate check.
The close-to-daily cadence is intentional: this integration will not poll more
often than every 12 hours, even if a stored option is malformed.

## Entities

Each tank becomes a device with these entities:

| Entity | Description |
| --- | --- |
| Fill level | Current fill percentage |
| Remaining oil | Estimated oil volume in gallons, converted by HA if needed |
| Last reading | Date of the latest level report |
| Last delivery | Most recent delivery date |
| Next delivery | Upcoming delivery date, hidden when the supplier date is stale |

Customer name, address, phone number, reading history, credentials, and tokens
are never exposed as entity attributes.

## Data and privacy

The integration talks only to the GREMLIN cloud API via `gauger`. It does not
use the OS keyring, so the cached token lives in the Home Assistant config
entry. That token is still sensitive and should be protected like any other
Home Assistant credential. It is omitted from logs and diagnostics by the
integration.

The config entry stores only the token, username, subscriber ID, and dealer ID.
The password exists only in memory for the duration of setup or
reauthentication. `gauger`'s debug HTTP logging records request metadata but
redacts request and response bodies, so passwords, tokens, and tank data do not
appear in logs.

## Development

The integration currently expects the `gauger` checkout next to this repository:

```text
dev/
├── gremlin/       # gauger 4.0.0
└── ha-gremlin/    # this repository
```

```bash
uv sync
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

For manual testing in a Home Assistant development instance, install the local
library without replacing it, then run HA with pip package installation
skipped:

```bash
uv pip install -e ../gremlin
hass --skip-pip-packages gauger
```

Until `gauger==4.0.0` is published, Home Assistant cannot install the
integration's declared requirement automatically.

## License

MIT
