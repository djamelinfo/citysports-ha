# Entity and control reference

[Back to the README](../README.md)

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

## Treadmill controls

The integration remains read-only unless you explicitly enable controls in
**Settings > Devices & services > CITYSPORTS Treadmill > Configure**. Each control
has a separate opt-in. The integration reloads when the options change.

| Entity | Availability when enabled |
| --- | --- |
| Start workout (button) | Fresh metric status, stationary idle/standby, reported minimum speed within the configured limit |
| Stop workout (button) | Ready connection, countdown/running/pausing/paused |
| Decrease speed (button) | Fresh metric status, running, reported speed range known; reduces speed by 0.1 km/h |
| Increase speed (button) | Fresh metric status, running, reported speed range known; increases speed by 0.1 km/h |

Start and speed require a status frame received within five seconds, not just a
counter or keepalive notification. The default remote speed limit is 3 km/h,
adjustable in Configure, and is clipped to the reported hardware maximum. This
limit applies to Home Assistant requests only, not the physical remote or belt.
Speed control and Start are unavailable in imperial mode in this release.
Start cannot resume a paused workout. The two speed buttons share the existing
speed-control opt-in. Each press uses the latest observed speed; no target or
extra speed controls are exposed. A button is unavailable if its full 0.1 km/h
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
setup, reconnect, shutdown or option changes. Anyone with access to the enabled
entities in Home Assistant can invoke them, including automations. Home Assistant
cannot verify physical presence, occupancy, or clearance around the treadmill.

**This is not an emergency stop.** Use the physical controls and safety key.
Keep the area clear, keep children and pets away, and use Start or speed control
only under direct physical supervision. Never start or increase speed via an
unattended automation, schedule, voice command, or from another room. Disable
controls when not needed. Pause, Resume and incline are not exposed.

HA creates actual entity IDs according to its naming rules; inspect the device before creating dashboards.
