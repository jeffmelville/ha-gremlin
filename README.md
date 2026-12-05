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

HACS only supports public repositories hosted on GitHub. The canonical source
is currently hosted on Gitea, so use the manual installation below unless a
public GitHub mirror has been configured.

1. Open **HACS → Integrations**.
2. Open the three-dot menu and choose **Custom repositories**.
3. Paste the public GitHub repository URL and select **Integration** as the
   category.
4. Add the repository, then search HACS for **Gremlin Tank Monitor** and
   download it.
5. Restart Home Assistant.

### Manual

1. Locate your Home Assistant configuration directory. It is normally
   `/config` on Home Assistant OS or the directory containing
   `configuration.yaml` for a container installation.
2. Create `custom_components` if it does not already exist.
3. Copy the `custom_components/gremlin` directory from this repository into:
   `/config/custom_components/gremlin`
4. Confirm that the manifest exists at:
   `/config/custom_components/gremlin/manifest.json`
5. Restart Home Assistant from **Settings → System → Restart**.

For an SSH installation, the copy can be performed with:

```bash
cd /config
git clone https://git.hopons.stream/jmelville/ha-gremlin.git /tmp/ha-gremlin
mkdir -p custom_components
cp -R /tmp/ha-gremlin/custom_components/gremlin custom_components/
rm -rf /tmp/ha-gremlin
```

Then restart Home Assistant.

## Adding the integration to Home Assistant

After installing the files and restarting:

1. Open **Settings → Devices & services**.
2. Select **Add integration**.
3. Search for **Gremlin Tank Monitor**.
4. Enter the same username and password you use in the GREMLIN mobile app.
5. Select **Submit**.

Home Assistant signs in, keeps the returned access token in the config entry,
and discards the password. The password is never written to the config entry or
its options.

Each tank in the account appears as a device with its sensors. If a tank is in
a room or building, assign the device to an area from its device page.

### Changing the polling interval

1. Open **Settings → Devices & services**.
2. Select **Gremlin Tank Monitor**.
3. Select **Configure**.
4. Choose **Every 24 hours** or **Every 12 hours**, then submit.

### Reauthentication

If the cached token expires or is rejected, Home Assistant prompts for
reauthentication. Open **Settings → Devices & services**, select
**Gremlin Tank Monitor**, then select **Reauthenticate** and enter the password
once. Home Assistant replaces the cached token; tank devices, entities, and
history are preserved.

### If the integration is not listed

- Confirm the files are under
  `/config/custom_components/gremlin/`, not
  `/config/custom_components/ha-gremlin/gremlin/`.
- Confirm `manifest.json` exists in that directory.
- Restart Home Assistant again after correcting the path.
- Check **Settings → System → Logs** for `custom_components.gremlin` errors.
- Confirm the Home Assistant version meets the requirements above.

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

The repository root is a Python project; the Home Assistant integration lives
under `custom_components/gremlin`, and tests live under `tests`:

```text
ha-gremlin/
├── custom_components/gremlin/
├── tests/
├── pyproject.toml
└── uv.lock
```

Install the project and its development dependencies with `uv` (including the
published `gauger==4.0.0` package), then run the test and lint checks:

```bash
uv sync
uv run pytest
uvx ruff@0.17.6 check custom_components tests
uvx ruff@0.17.6 format --check custom_components tests
```

For manual testing, copy or mount this repository's
`custom_components/gremlin` directory at
`<HA config>/custom_components/gremlin`, then restart Home Assistant. The
integration manifest declares the pinned `gauger` release for Home Assistant
to install.

## License

MIT

## AI usage

This repository was developed with AI coding assistance. AI-generated changes
are reviewed and validated with the automated test suite, linting, and Home
Assistant hassfest before release.
