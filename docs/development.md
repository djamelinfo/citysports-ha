# Development and hardware checks

[Back to the README](../README.md) | [Contributing](../CONTRIBUTING.md)

Run commands from the repository root. The checklist covers regression checks
for new releases and installations. The initial telemetry captures below are
historical observations from development.

## Automated checks

```bash
python -m unittest discover -s tests -v
python -m compileall -q custom_components
```

Unit tests use fake clients, and deliberately do not connect to any physical device. Before a release, review the Home Assistant runtime and BLE API compatibility checks, HACS and Hassfest results, and firmware behavior on the target hardware.

The documented API of `citysports-efc-ble==0.1.3` matches the current
telemetry fields and opt-in client control constructor. The GitHub Actions test
workflow installs Home Assistant 2026.12.0 and the pinned BLE dependency on
Python 3.14, then runs the existing unit tests and additional import/API
compatibility checks against those real packages. These checks do not require a
treadmill. They are skipped locally if the dependencies are not installed; they
do not replace the hardware acceptance checklist below.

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
- [ ] During a supervised low-speed session, verify Increase speed and Decrease speed change actual speed by 0.1 km/h, respect the minimum and configured maximum, and are unavailable when stopped. Verify Stop during a speed adjustment.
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
`tests/test_probe.py`. At the time of this capture, running-state and nonzero counter readings
had not yet been checked, and Home Assistant setup was still pending.

**Second physical test (2026-12-10):** a complete 120-second capture yielded
605 notifications (304 status, 297 counters, 4 device-info). The treadmill
reported standby, countdown, running, speed changes from 1 to 12 km/h, and
finally status code 23 at zero speed. The tester confirmed that the belt ran
empty throughout and that the magnetic safety key was removed at the end,
matching the upstream interpretation of code 23. The probe and Home Assistant
workout status label it `fault_safety_key_removed`. All workout counters stayed
at zero while the belt was empty; nonzero distance, elapsed time, steps and
energy during an occupied session had not yet been observed. These
observations validate telemetry reads, not remote controls or safety interlocks.

**Third physical test (2026-12-10):** a complete 180-second capture during
walking yielded 906 notifications (451 status, 449 counters, 6 device-info).
The treadmill reported standby, countdown and running, with speeds from 1 to
3 km/h. The final observed sample had 161 seconds, 117 metres, 234 steps and
3.8 device-estimated kcal; all four counters increased during the occupied
session, unlike the empty-belt test. Heart rate remained unknown. The probe
disconnected normally while the last reported workout state was running, so
normal workout completion and counter reset were not observed in this capture.
This capture validated direct PC telemetry; Home Assistant runtime acceptance
and comparison against the treadmill display were still pending at that stage.

## Protocol references

- [citysports-efc-ble](https://github.com/DaanVervacke/citysports-efc-ble) — upstream MIT-licensed Python library, based on the WP9.
- [eqisports_ble_protocol](https://github.com/Trught/eqisports_ble_protocol) — protocol research.
- [Home Assistant Bluetooth integration development](https://contributors.home-assistant.io/core/integrations/bluetooth/)
- [ESPHome Bluetooth Proxy](https://esphome.io/components/bluetooth_proxy/)

Observed service: `ffeeddcc-bbaa-9988-7766-554433221100`. The library subscribes to `...1102` and uses `...1101` for telemetry queries/keepalive, plus explicit enabled control requests.
