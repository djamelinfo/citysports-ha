# CITYSPORTS Treadmill for Home Assistant

[![Release](https://img.shields.io/github/v/release/djamelinfo/citysports-ha)](https://github.com/djamelinfo/citysports-ha/releases)
[![Tests](https://img.shields.io/github/actions/workflow/status/djamelinfo/citysports-ha/tests.yml?label=tests)](https://github.com/djamelinfo/citysports-ha/actions/workflows/tests.yml)
[![Validation](https://img.shields.io/github/actions/workflow/status/djamelinfo/citysports-ha/validate.yml?label=HACS%20%2F%20Hassfest)](https://github.com/djamelinfo/citysports-ha/actions/workflows/validate.yml)
[![License](https://img.shields.io/github/license/djamelinfo/citysports-ha)](LICENSE)

Connect your CITYSPORTS treadmill to Home Assistant over local Bluetooth. View
live workout data, keep workout history and totals, and change belt speed with
dedicated buttons in **0.1 km/h** steps. No cloud account or EQiSports app is needed.

[Features](#features) · [Installation](#installation) · [Configuration](#configuration) · [Controls](#treadmill-controls) · [Sensors](#sensors-and-statistics) · [Troubleshooting](#troubleshooting)

## Features

- Live speed, distance, duration, steps, reported calories and workout status.
- Average and peak speed, pace, cadence and average step length.
- Last completed workout with a summary that survives Home Assistant restarts.
- Daily, weekly, monthly and all-time totals for distance, duration, steps, calories and completed workouts.
- Start, Stop, Increase speed and Decrease speed buttons, with controls off by default.
- Local Bluetooth adapters and ESPHome active Bluetooth proxies, with automatic discovery and reconnection.
- Connection, unit system, speed limits and fault diagnostics, including safety-key status.

## Screenshots

Home Assistant device views with the treadmill in standby.

| Session sensors and totals | Last workout and monthly totals |
| :---: | :---: |
| <img src="docs/images/session-and-totals.jpg" alt="Home Assistant session sensors and weekly and all-time workout totals" width="280"> | <img src="docs/images/last-workout.jpg" alt="Home Assistant last completed workout summary and monthly totals" width="280"> |

## Installation

You need:

- **Home Assistant 2026.12 or newer.** Home Assistant installs the Python dependencies automatically.
- A **CITYSPORTS CS-WP9 1400 W / CITYSPORTS-LINKER** treadmill. Support for other models has not been established.
- A connectable Bluetooth adapter or an ESPHome active Bluetooth proxy near the treadmill.

<!-- ha-marketplace:exclude-start -->

### Marketplace

[![Add CITYSPORTS to Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=djamelinfo&repository=citysports-ha&category=integration)

1. Back up your Home Assistant configuration.
2. Open the badge above, or go to **Settings > Marketplace > Custom repositories**.
3. Add `https://github.com/djamelinfo/citysports-ha` with the category **Integration**.
4. Install **CITYSPORTS Treadmill** and restart Home Assistant.

If you use HACS, add the same URL through **HACS > ⋮ > Custom repositories**,
choose **Integration**, download it and restart Home Assistant. See the
[HACS custom repository instructions](https://www.hacs.xyz/docs/faq/custom_repositories/).

### Manual

1. Download the [latest release](https://github.com/djamelinfo/citysports-ha/releases/latest).
2. Copy `custom_components/citysports` into your Home Assistant configuration folder.
3. Check that `/config/custom_components/citysports/manifest.json` exists.
4. Restart Home Assistant.

<!-- ha-marketplace:exclude-end -->

## Configuration

[![Add CITYSPORTS Treadmill](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=citysports)

1. Switch on the treadmill with the belt stopped.
2. Close the vendor app, BLE scanners and the Windows probe so they release the Bluetooth connection.
3. Open **Settings > Devices & services** and accept the discovered treadmill.
4. If it is not discovered automatically, choose **Add integration > CITYSPORTS Treadmill** and select the device.
5. Open the device page to see its sensors and compare the readings with the treadmill display.

No Bluetooth address, proxy IP or YAML configuration is needed in the integration.
The workout interface advertises as **CITYSPORTS-LINKER**; the audio device is a
separate interface.

### ESPHome Bluetooth proxy

An existing proxy works if it supports active Bluetooth connections and has a
free connection slot. Home Assistant selects the adapter automatically. Keep the
proxy near the treadmill and add these keys to its existing ESPHome configuration
if active connections are not already enabled:

```yaml
esp32_ble_tracker:

bluetooth_proxy:
  active: true
```

See the [ESPHome Bluetooth proxy documentation](https://esphome.io/components/bluetooth_proxy/).

## Treadmill controls

Open **Settings > Devices & services > CITYSPORTS Treadmill > Configure** to
enable the controls you want. Start, Stop and speed control each have their own
option; both speed buttons share one option. Saving changes reloads the integration.

| Button | Action | Available when enabled |
| --- | --- | --- |
| Start workout | Starts a new workout | Stationary idle or standby |
| Stop workout | Sends a stop request | Countdown, running, pausing or paused |
| Increase speed | Adds 0.1 km/h to the observed speed | Running, with a full step within the limits |
| Decrease speed | Subtracts 0.1 km/h from the observed speed | Running, with a full step within the limits |

Start and speed changes require fresh status received within five seconds,
metric mode and known hardware speed limits. The **Maximum remote speed** option
defaults to **3 km/h** and is also bounded by the treadmill's reported maximum.
It limits Home Assistant requests; the physical remote can set a different speed.
Start cannot resume a paused workout. Pause, Resume and incline controls are not exposed.

**Use controls only under direct physical supervision.** Keep the area clear and
the physical controls and safety key accessible. Bluetooth Stop is not an
emergency stop. Never start or increase speed through unattended automations,
schedules, voice commands or from another room. Anyone with access to the enabled
entities can invoke them.

See [control behavior and availability](docs/reference.md#treadmill-controls) for
request cancellation, connection handling and full availability rules.

### Upgrading from the speed slider

The old **Belt speed control** number entity is removed on upgrade. Existing
speed-control options and the configured maximum are retained. Update dashboard
and automation references to use the two buttons; `number.set_value` is no longer
available for belt speed. The **Speed** sensor still shows actual speed.

## Sensors and statistics

| Group | Included values |
| --- | --- |
| Live workout | Speed, distance, duration, steps, reported calories and workout status |
| Derived metrics | Average and peak speed, current and average cadence, average pace and step length |
| Last workout | Completion time, distance, duration, steps, calories, average/peak speed, average cadence, pace and step length |
| Workout totals | Distance, duration, steps, calories and workout count for today, this week, this month and all time |
| Diagnostics | Connection and running indicators, minimum/maximum speed, unit system, fault status and safety-key status |

Totals update when a workout completes. Daily, weekly and monthly periods follow
Home Assistant's local time zone; all-time totals continue across calendar
boundaries. Last-workout data and totals survive restarts and remain available
when the treadmill is offline. Removing the integration removes this stored data.

Live readings become unavailable when disconnected. Derived values can be unknown
until enough workout data is available. Calories are the treadmill's estimate.
Heart rate, firmware revision and incline are not exposed.

See the [entity reference](docs/reference.md#sensors) for units, calculation
rules, storage behavior and upgrade notes.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| No treadmill discovered | Power, Bluetooth range and a connectable adapter or active proxy. Look for CITYSPORTS-LINKER in the Bluetooth advertisement monitor. |
| Disconnected or unavailable readings | Close other Bluetooth clients and check that the proxy has a free active connection slot. The integration reconnects automatically. |
| Buttons unavailable | Enable their options in Configure. Check the connection, workout state, speed limits, metric mode and fault diagnostics. |
| A speed button is unavailable while running | A full 0.1 km/h step must fit between the reported minimum and effective maximum. Fresh status is also required. |
| Pace or cadence is unknown | Start a workout and allow enough data to arrive. Current cadence needs 5 to 15 seconds of reported workout time. |
| Totals did not increase | Totals count completed workouts observed by Home Assistant. Activity missed while disconnected cannot be reconstructed. |

### Debug logging

Merge these entries into the existing `logger` section in `configuration.yaml`,
then restart Home Assistant:

```yaml
logger:
  logs:
    custom_components.citysports: debug
    citysports_efc_ble: debug
```

For help, [open an issue](https://github.com/djamelinfo/citysports-ha/issues) with
your treadmill model, Home Assistant version, Bluetooth adapter/proxy and relevant
logs. Remove Bluetooth addresses, system IDs and private workout information
before sharing.

## Development and credits

- [Contributing and local checks](CONTRIBUTING.md)
- [Hardware checklist, Windows probe and protocol notes](docs/development.md)
- [Publishing and release workflow](docs/publishing.md)
- [Changelog](CHANGELOG.md)

Bluetooth communication uses [citysports-efc-ble](https://github.com/DaanVervacke/citysports-efc-ble),
with protocol research from [eqisports_ble_protocol](https://github.com/Trught/eqisports_ble_protocol).

Licensed under [MIT](LICENSE). This is an unofficial integration, with no
affiliation with CITYSPORTS or Home Assistant. The original brand artwork in this
repository identifies compatible hardware and is not the manufacturer's logo.
