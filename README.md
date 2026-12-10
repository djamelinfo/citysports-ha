# CITYSPORTS Treadmill for Home Assistant

Experimental integration for CITYSPORTS CS-WP9 1400 W / CITYSPORTS-LINKER, read-only by default.

[![GitHub release](https://img.shields.io/github/v/release/djamelinfo/citysports-ha)](https://github.com/djamelinfo/citysports-ha/releases)

## Scope

- Local Bluetooth Low Energy (EFC protocol), no cloud or EQiSports.
- Automatic discovery by EFC UUID or CITYSPORTS-LINKER name, plus manual UI selection of discovered connectable devices.
- Uses Home Assistant Bluetooth adapter selection, including ESPHome active Bluetooth proxies.
- Reads session speed, distance, duration, steps, reported energy and workout state.
- Calculates average and peak speed, cadence, pace and step length from session telemetry.
- Exposes reported speed limits, unit system and fault diagnostics, including safety-key removal.
- Retains the last observed completed workout across standby, disconnection and Home Assistant restarts.
- Accumulates completed-workout distance, duration, steps, reported energy and workout count for today, this week, this month and all time since statistics were enabled.
- Connection and motion indicators. Live telemetry becomes unavailable when disconnected; the last completed workout remains available.
- Reconnects with bounded backoff; stops and disconnects on unload.
- Optional experimental Start, Stop and belt speed controls, individually disabled by default. No Pause, Resume or incline commands.

This is an experimental, unofficial integration, not affiliated with CITYSPORTS or Home Assistant. Direct PC Bluetooth telemetry and the initial Home Assistant installation have been validated by the maintainer on one WP9. New features require hardware validation. Sensor values may be unknown if the firmware does not report them.

## Requirements

- Home Assistant 2026.12 or later.
- Python 3.14+ in the Home Assistant Core environment, required by the pinned `citysports-efc-ble==0.1.3` dependency. HA manages dependency installation.
- Connectable Bluetooth adapter or ESPHome Bluetooth proxy near the treadmill.
- Keep the vendor app and phone BLE scanner disconnected while Home Assistant connects.

<!-- ha-marketplace:exclude-start -->

## Installation through Home Assistant Marketplace

The repository is prepared for the built-in Marketplace (Home Assistant 2026.11+), which uses the HACS catalog. This integration specifically requires Home Assistant 2026.12 or later. Installation from the custom repository becomes available after it is published on GitHub; inclusion in the default catalog is a separate review process.

[![Add CITYSPORTS to Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=djamelinfo&repository=citysports-ha&category=integration)

1. Back up your HA configuration.
2. Open **Settings > Marketplace** and add the repository through the button above or **Custom repositories**: `https://github.com/djamelinfo/citysports-ha` (category: Integration).
3. Install CITYSPORTS Treadmill and restart Home Assistant.
4. Switch on the treadmill with the belt stopped and close any other Bluetooth client.
5. Open **Settings > Devices & services** and accept the discovered CITYSPORTS device, or select **Add integration > CITYSPORTS Treadmill**.
6. Verify readings against the treadmill before using them in automations. Use the physical controls; never rely on Home Assistant to stop the belt.

An active ESPHome Bluetooth proxy in the same room is supported; see below.

## Manual installation

1. Back up your HA configuration.
2. Copy the directory `custom_components/citysports` from this repository into your HA configuration directory, preserving the folder structure:

   `/config/custom_components/citysports/manifest.json`

3. Restart Home Assistant Core.
4. Switch on the treadmill with the belt stopped.
5. In **Settings → Devices & services**, accept the discovered CITYSPORTS device, or select **Add integration → CITYSPORTS Treadmill**.
6. Verify all readings against the treadmill display before using them in automations. Use the physical controls, and never rely on HA to stop the belt.

Do not install the upstream Python library as a Marketplace repository; Home Assistant installs that dependency automatically.

<!-- ha-marketplace:exclude-end -->

## ESPHome

For an existing ESPHome proxy in the same room, no new firmware or proxy is
needed if active GATT connections are already enabled. Home Assistant chooses
the available connectable adapter; the integration does not need the proxy's
IP address. Allow one free active connection slot. Close the Windows probe and
the mobile app before adding the integration so they do not hold the treadmill
connection. Check Bluetooth discovery and add the integration from Devices &
services once the custom component is installed and Home Assistant restarted.

If your HA VM cannot directly reach the treadmill, use an existing active BLE proxy or provision an ESP32 with ESPHome. Add these keys to its existing board/network/API configuration:

```yaml
esp32_ble_tracker:

bluetooth_proxy:
  active: true
```

Check the Bluetooth advertisement monitor in HA for CITYSPORTS-LINKER. The audio device is not the workout interface.

## Sensors

Live metrics are session values, separate from the persistent aggregates below.

| Sensor | Unit or meaning |
| --- | --- |
| Speed | km/h |
| Session distance | m |
| Session duration | s |
| Session steps | steps |
| Session calories | kcal, device estimate |
| Workout status | reported state |
| Connected | BLE session ready |
| Running | reported speed greater than zero; not a safety interlock |
| Minimum / maximum speed | reported speed limits (km/h) |
| Device unit system | metric or imperial; speed and distance are normalized by the library |
| Fault status | reported fault name, `none` or unknown |
| Fault detected / Safety key removed | diagnostic binary sensors; not safety interlocks |
| Session average speed | distance / elapsed workout time (km/h) |
| Session peak speed | highest speed observed during the current connection and workout (km/h) |
| Session average cadence | steps / elapsed workout time (steps/min) |
| Current cadence | step delta over 5–15 seconds of reported workout time (steps/min) |
| Session average step length | distance / steps (cm) |
| Session average pace | minutes per kilometre (decimal minutes) |

Derived values are unknown until the required counters are present and the denominator is nonzero.
Current cadence is unknown when paused, after a counter reset or after a connection loss until sufficient samples arrive again.

### Last completed workout

The integration records the last workout observed entering the summary state (or
returning to standby/idle directly from activity). It exposes completion time,
distance, duration, steps, reported calories, average/peak speed, average cadence,
step length and pace as separate historical sensors. The summary is stored locally
in Home Assistant, remains available while the treadmill is disconnected or in
standby, and is restored after a restart. Removing the integration removes the
stored summary. The timestamp is when Home Assistant observed completion, not a
treadmill clock value. Activity missed while disconnected, including peak speed,
cannot be reconstructed; a link loss, a fault, or an initial summary after
reconnection does not by itself create a completed-workout record.

### Persistent workout statistics

Twenty additional sensors expose the following totals for observed completed workouts:

| Metric | Daily | Weekly | Monthly | Total |
| --- | --- | --- | --- | --- |
| Distance | Daily distance | Weekly distance | Monthly distance | Total distance |
| Duration | Daily duration | Weekly duration | Monthly duration | Total duration |
| Steps | Daily steps | Weekly steps | Monthly steps | Total steps |
| Reported energy | Daily calories | Weekly calories | Monthly calories | Total calories |
| Workout count | Daily workouts | Weekly workouts | Monthly workouts | Total workouts |

Statistics update on completion, not while the belt is running. Repeated summary
frames do not count as additional workouts; late final counters add only previously
unrecorded increments. A workout is attributed to the local date of its observed
completion. Daily totals reset at midnight, weekly totals on Monday, and monthly
totals on the first day of the month, using Home Assistant's configured time zone.
The sensors remain available when the treadmill is offline. All-time totals do not
reset at calendar boundaries. Aggregates survive HA restarts without requiring
Recorder history, and are removed when the integration entry is deleted.

On upgrade from v0.2.0 the existing last-workout summary is preserved, but the
aggregate counters start at zero. Past workouts, unobserved completions and unknown
counters cannot be reconstructed from available device data. These are integration
statistics, not lifetime counters read from the treadmill itself.

Heart rate, firmware revision, and incline are not exposed because useful WP9
readings have not been verified.

## Experimental treadmill controls

The integration remains read-only unless you explicitly enable controls in
**Settings > Devices & services > CITYSPORTS Treadmill > Configure**. Each control
has a separate opt-in. The integration reloads when the options change.

| Entity | Availability when enabled |
| --- | --- |
| Start workout (button) | Fresh metric status, stationary idle/standby, reported minimum speed within the configured limit |
| Stop workout (button) | Ready connection, countdown/running/pausing/paused |
| Decrease speed (button) | Fresh metric status, running, reported speed range known; reduces speed by 0.5 km/h |
| Increase speed (button) | Fresh metric status, running, reported speed range known; increases speed by 0.5 km/h |

Start and speed require a status frame received within five seconds, not just a
counter or keepalive notification. The default remote speed limit is 3 km/h,
adjustable in Configure, and is clipped to the reported hardware maximum. This
limit applies to Home Assistant requests only, not the physical remote or belt.
Speed control and Start are unavailable in imperial mode in this release.
Start cannot resume a paused workout. The two speed buttons share the existing
speed-control opt-in. Each press uses the latest observed speed; no target or
extra speed controls are exposed. A button is unavailable if its full 0.5 km/h
step would cross the reported minimum or the effective maximum. The existing
Speed sensor continues to show actual belt speed.

On upgrade, the old Belt speed control number entity (slider) is removed from
the entity registry. The speed-control option and configured limit are retained.
Replace any dashboard or automation references to the old number entity with
the new speed buttons; absolute `number.set_value` calls are no longer supported.

An explicit command is sent only in the permitted state; a successful service
call does not confirm the requested physical motion. Observe actual telemetry.
The treadmill may decelerate before reaching zero speed after a stop request.
Stop is not blocked by a speed ramp. The integration cancels a pending speed
request on Stop, stale status, non-running state or disconnect; the library
also handles ramp cancellation. An interruption does not confirm belt speed.
Commands are not queued or replayed after reconnection. No command is sent on
setup, reconnect, shutdown or option changes. The upstream library reports Stop
as tested on a WP9, as well as Start and Set speed. These Home Assistant controls
still require supervised hardware validation. Anyone with access to the enabled
entities in Home Assistant can invoke them, including automations. Home Assistant
cannot verify physical presence, occupancy, or clearance around the treadmill.

**This is not an emergency stop.** Use the physical controls and safety key.
Keep the area clear, keep children and pets away, and use Start or speed control
only under direct physical supervision. Never start or increase speed via an
unattended automation, schedule, voice command, or from another room. Disable
controls when not needed. Pause, Resume and incline are not exposed.

HA creates actual entity IDs according to its naming rules; inspect the device before creating dashboards.

## Debugging

Add to your existing HA logger configuration (merge instead of duplicating the logger section):

```yaml
logger:
  logs:
    custom_components.citysports: debug
    citysports_efc_ble: debug
```

If no discovery occurs, verify the treadmill is on, the phone app is closed, the active proxy is reachable and the Bluetooth advertisement appears. If connection succeeds but some telemetry is missing, collect which entities update and the log errors. Redact Bluetooth addresses, system IDs, and other private identifiers before sharing logs.

## Hardware acceptance checklist

- [ ] Discover the treadmill with no app connected.
- [ ] Confirm connection and stationary reading.
- [ ] Use local physical controls only to start a supervised session.
- [ ] Compare HA values against the display (speed, distance, time, steps).
- [ ] Stop via physical controls and verify the status.
- [ ] Confirm derived readings and last workout summary before and after standby.
- [ ] Verify last workout data survives HA reload/restart and treadmill power-off.
- [ ] Complete two workouts and verify all four statistics periods count both exactly once.
- [ ] Restart HA and confirm the totals remain unchanged while the treadmill is offline.
- [ ] Verify the daily/weekly/monthly reset at the corresponding local calendar boundary.
- [ ] With the belt stationary, verify fault reporting when removing and replacing the safety key.
- [ ] Power off and check connected = off and telemetry unavailable.
- [ ] Power back on and confirm the integration reconnects.
- [ ] Reload/unload the integration and confirm the BLE connection is released.
- [ ] Confirm Start, Stop and both speed buttons are unavailable with the default options off.
- [ ] With the belt stationary and the area clear, enable the option and verify Stop is unavailable in standby.
- [ ] Under direct physical supervision, test Stop during a workout started locally; confirm the actual belt stops and the workout summary/statistics update correctly. Keep the physical stop controls immediately accessible.
- [ ] Disable the option again; confirm the button becomes unavailable and no command is sent on reload or reconnect.
- [ ] Under direct physical supervision with the belt clear and physical stop immediately accessible, verify Start is available only in stationary standby/idle and the observed countdown begins. Verify a repeated Start request is rejected.
- [ ] During a supervised low-speed session, verify Increase speed and Decrease speed change actual speed by 0.5 km/h, respect the minimum and configured maximum, and are unavailable when stopped. Verify Stop during a speed adjustment.
- [ ] Upgrade from the slider release; confirm the old number entity is removed and the two speed buttons use the retained speed-control option.
- [ ] Verify fault, lost connection and stale status prevent Start/speed changes; confirm no pending command replays after reconnect.

## Direct Bluetooth test from a Windows PC

Before deploying to Home Assistant, use `scripts/probe_citysports.py` with
Python 3.11 or newer and Bleak. It discovers the EFC workout interface, connects,
lists GATT services, and listens for notifications. Its only application-level
write is a device-info query; it never sends belt movement or speed commands.

```powershell
python -m pip install bleak
python scripts/probe_citysports.py
```

Switch the treadmill on with the belt stopped and close the phone app first.
Use `--scan-only` for discovery without connecting, `--address ADDRESS` if
multiple treadmills are found, or `--listen-seconds 120` for a longer capture.
By default the probe decodes telemetry and reports changed values only. Add
`--raw` to print every hexadecimal notification for protocol debugging.
Diagnostic counters are raw session readings, without rollover correction.
The probe reports success when it has received both a valid device-info and
status frame. Bluetooth addresses and workout data in the console output are
local; redact them before sharing if necessary.

**First physical test (2026-12-10):** Windows discovered and connected to the
WP9 at approximately -57 dBm. The EFC service and both expected characteristics
were present. Device-info, status and counter notifications were received for
about 42 seconds until manual interruption. The captured standby status reports
a 1–12 km/h speed range, zero current speed and zero workout counters. The
non-identifying status and counter frames are regression fixtures in
`tests/test_probe.py`. Running-state and nonzero counter readings still need
physical validation, as does the full Home Assistant integration.

**Second physical test (2026-12-10):** a complete 120-second capture yielded
605 notifications (304 status, 297 counters, 4 device-info). The treadmill
reported standby, countdown, running, speed changes from 1 to 12 km/h, and
finally status code 23 at zero speed. The tester confirmed that the belt ran
empty throughout and that the magnetic safety key was removed at the end,
matching the upstream interpretation of code 23. The probe and Home Assistant
workout status label it `fault_safety_key_removed`. All workout counters stayed
at zero while the belt was empty; nonzero distance, elapsed time, steps and
energy during an occupied session remain unverified. These
observations validate telemetry reads, not remote controls or safety interlocks.

**Third physical test (2026-12-10):** a complete 180-second capture during
walking yielded 906 notifications (451 status, 449 counters, 6 device-info).
The treadmill reported standby, countdown and running, with speeds from 1 to
3 km/h. The final observed sample had 161 seconds, 117 metres, 234 steps and
3.8 device-estimated kcal; all four counters increased during the occupied
session, unlike the empty-belt test. Heart rate remained unknown. The probe
disconnected normally while the last reported workout state was running, so
normal workout completion and counter reset were not observed in this capture.
Direct PC telemetry is now validated; Home Assistant runtime acceptance and
comparison against the treadmill display remain outstanding.

## Development

```bash
python -m unittest discover -s tests -v
python -m compileall -q custom_components
```

Unit tests use fake clients, and deliberately do not connect to any physical device. The real Home Assistant runtime, BLE library API mapping (especially speed and workout status), HACS validation and firmware compatibility must be confirmed before a release.

The documented API of `citysports-efc-ble==0.1.3` matches the current
telemetry fields and opt-in client control constructor. The GitHub Actions test
workflow installs Home Assistant 2026.12.0 and the pinned BLE dependency on
Python 3.14, then runs the existing unit tests and additional import/API
compatibility checks against those real packages. These checks do not require a
treadmill. They are skipped locally if the dependencies are not installed; they
do not replace the hardware acceptance checklist above.

## Protocol references

- [citysports-efc-ble](https://github.com/DaanVervacke/citysports-efc-ble) — upstream MIT-licensed Python library, based on the WP9.
- [eqisports_ble_protocol](https://github.com/Trught/eqisports_ble_protocol) — protocol research.
- [Home Assistant Bluetooth integration development](https://contributors.home-assistant.io/core/integrations/bluetooth/)
- [ESPHome Bluetooth Proxy](https://esphome.io/components/bluetooth_proxy/)

Observed service: `ffeeddcc-bbaa-9988-7766-554433221100`. The library subscribes to `...1102` and uses `...1101` for telemetry queries/keepalive, plus explicit enabled control requests.

## Project information

- [Changelog](CHANGELOG.md)
- [Contributing and reporting issues](CONTRIBUTING.md)
- [Publishing and Marketplace catalog submission](docs/publishing.md)
- [MIT License](LICENSE)
- [GitHub issues](https://github.com/djamelinfo/citysports-ha/issues)

The CITYSPORTS name identifies compatible hardware. Brand artwork in this repository is an original pictogram, not the manufacturer's logo.
