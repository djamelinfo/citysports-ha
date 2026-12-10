# CITYSPORTS Treadmill for Home Assistant

Version **0.1.0** — experimental, read-only MVP for CITYSPORTS CS-WP9 1400 W / CITYSPORTS-LINKER.

## Scope

- Local Bluetooth Low Energy (EFC protocol), no cloud or EQiSports.
- Automatic discovery by EFC UUID or CITYSPORTS-LINKER name, plus manual UI selection of discovered connectable devices.
- Uses Home Assistant Bluetooth adapter selection, including ESPHome active Bluetooth proxies.
- Reads session speed, distance, duration, steps, reported energy and workout state.
- Connection and motion indicators. Telemetry becomes unavailable when disconnected; an offline treadmill may remain powered off indefinitely.
- Reconnects with bounded backoff; stops and disconnects on unload.
- No motor controls, services, speed setters, or remotely controlled buttons. The Python client's control capability is explicitly disabled.

This is an experimental first implementation, not a released HACS repository. Only the transport-independent tests have run; mapping to the real dependency and HA runtime still require validation. Sensor values may be unknown if the firmware does not report them.

## Requirements

- Home Assistant 2026.12 or later (targeted; not yet tested on a running HA system).
- Python 3.14+ in the Home Assistant Core environment, required by the pinned `citysports-efc-ble==0.1.3` dependency. HA manages dependency installation.
- Connectable Bluetooth adapter or ESPHome Bluetooth proxy near the treadmill.
- Keep the vendor app and phone BLE scanner disconnected while Home Assistant connects.

## Manual installation

1. Back up your HA configuration.
2. Copy the directory `custom_components/citysports` from this repository into your HA configuration directory, preserving the folder structure:

   `/config/custom_components/citysports/manifest.json`

3. Restart Home Assistant Core.
4. Switch on the treadmill with the belt stopped.
5. In **Settings → Devices & services**, accept the discovered CITYSPORTS device, or select **Add integration → CITYSPORTS Treadmill**.
6. Verify all readings against the treadmill display before using them in automations. Use the physical controls, and never rely on HA to stop the belt.

Do not install the Python library as a HACS repository. The included `hacs.json` is initial metadata for a future GitHub repository; publication is pending.

## ESPHome

If your HA VM cannot directly reach the treadmill, use an existing active BLE proxy or provision an ESP32 with ESPHome. Add these keys to its existing board/network/API configuration:

```yaml
esp32_ble_tracker:

bluetooth_proxy:
  active: true
```

Check the Bluetooth advertisement monitor in HA for CITYSPORTS-LINKER. The audio device is not the workout interface.

## Sensors

All are session values, not lifetime totals. No cumulative statistics are asserted in this MVP.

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
- [ ] Power off and check connected = off and telemetry unavailable.
- [ ] Power back on and confirm the integration reconnects.
- [ ] Reload/unload the integration and confirm the BLE connection is released.

## Development

```bash
python -m unittest discover -s tests -v
python -m compileall -q custom_components
```

Unit tests use fake clients, and deliberately do not connect to any physical device. The real Home Assistant runtime, BLE library API mapping (especially speed and workout status), HACS validation and firmware compatibility must be confirmed before a release.

## Protocol references

- [citysports-efc-ble](https://github.com/DaanVervacke/citysports-efc-ble) — upstream MIT-licensed Python library, based on the WP9.
- [eqisports_ble_protocol](https://github.com/Trught/eqisports_ble_protocol) — protocol research.
- [Home Assistant Bluetooth integration development](https://contributors.home-assistant.io/core/integrations/bluetooth/)
- [ESPHome Bluetooth Proxy](https://esphome.io/components/bluetooth_proxy/)

Observed service: `ffeeddcc-bbaa-9988-7766-554433221100`. The library subscribes to `...1102` and uses `...1101` for telemetry queries/keepalive only with motor controls disabled.

No repository has been published. Proposed project name: `citysports-ha`.
