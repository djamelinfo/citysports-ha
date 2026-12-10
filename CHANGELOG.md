# Changelog

<!-- version list -->

## v1.0.1 (2026-12-10)

### Bug Fixes

- Reduce speed button steps to 0.1 km/h ([#6](https://github.com/djamelinfo/citysports-ha/pull/6),
  [`cde19f4`](https://github.com/djamelinfo/citysports-ha/commit/cde19f43bfdcd1b6493d201bfcd5cc932758f3ee))


## v1.0.0 (2026-12-10)

### Features

- Add speed step buttons and refresh integration docs
  ([#5](https://github.com/djamelinfo/citysports-ha/pull/5),
  [`b18ebf7`](https://github.com/djamelinfo/citysports-ha/commit/b18ebf7056586c2715c91d0750e1caa6a0f48c4c))


## v0.4.0 (2026-12-10)

### Features

- Add experimental treadmill controls ([#4](https://github.com/djamelinfo/citysports-ha/pull/4),
  [`3da8f5d`](https://github.com/djamelinfo/citysports-ha/commit/3da8f5d7540582ac057a53424b6ec7f2bf26b742))


## v0.3.0 (2026-12-10)

### Features

- Add persistent workout statistics ([#3](https://github.com/djamelinfo/citysports-ha/pull/3),
  [`965f0d4`](https://github.com/djamelinfo/citysports-ha/commit/965f0d4d0efe91a2fd734ae4274eb43b5cbcfa6b))


## v0.2.0 (2026-12-10)

### Features

- Add advanced workout telemetry and persistent session summary
  ([#2](https://github.com/djamelinfo/citysports-ha/pull/2),
  [`7dc4482`](https://github.com/djamelinfo/citysports-ha/commit/7dc44820e8a201f7cd939b4fc97430e17cd6846d))


## v0.1.0 (2026-12-10)

### Chores

- Add MIT license to default branch
  ([`8121b83`](https://github.com/djamelinfo/citysports-ha/commit/8121b83883be87b539c88c38bbb59d700242ed1d))

### Features

- Prepare CITYSPORTS integration for Marketplace
  ([#1](https://github.com/djamelinfo/citysports-ha/pull/1),
  [`740550a`](https://github.com/djamelinfo/citysports-ha/commit/740550a28ba0887b86344c7637a13b60b6ab32cb))


## Initial development notes

- Local, read-only CITYSPORTS EFC Bluetooth integration for Home Assistant.
- Config flow and discovery, including ESPHome Bluetooth proxy support.
- Session speed, distance, duration, steps, energy and workout status sensors.
- Connection and running indicators, automatic reconnect attempts and fault labels.
- Desktop BLE diagnostic probe and regression tests based on WP9 observations.
- Marketplace metadata and validation workflows.

Direct Windows Bluetooth telemetry has been exercised on the WP9; full Home
Assistant runtime and ESPHome proxy acceptance remain outstanding. No remote
motor control is included.
