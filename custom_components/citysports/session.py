"""Transport-independent telemetry, optional stop and retry lifecycle."""
from __future__ import annotations

import asyncio
import logging
from math import floor, isfinite
from time import monotonic
from collections import deque
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from enum import Enum

_LOGGER = logging.getLogger(__name__)


def _field(state, *names):
    for name in names:
        value = getattr(state, name, None)
        if value is not None:
            return value
    return None


def _label(value):
    if isinstance(value, Enum):
        return value.name.lower()
    if isinstance(value, str):
        return value.lower()
    return None


@dataclass(frozen=True)
class Snapshot:
    """A normalized workout sample; absent values remain unknown."""
    speed: float | None = None
    distance: float | None = None
    duration: int | None = None
    steps: int | None = None
    calories: float | None = None
    status: str | None = None
    min_speed: float | None = None
    max_speed: float | None = None
    unit_system: str | None = None
    peak_speed: float | None = None
    current_cadence: float | None = None

    @property
    def fault(self):
        if self.status and self.status.startswith("fault_"):
            return self.status[6:]
        if self.status in {"idle", "countdown", "running", "pausing", "paused", "summary", "standby"}:
            return "none"
        return None

    @property
    def average_speed(self):
        if self.distance is not None and self.duration and self.duration > 0:
            return round(self.distance / self.duration * 3.6, 2)
        return None

    @property
    def average_cadence(self):
        if self.steps is not None and self.duration and self.duration > 0:
            return round(self.steps / self.duration * 60, 1)
        return None

    @property
    def step_length(self):
        if self.distance is not None and self.steps and self.steps > 0:
            return round(self.distance / self.steps * 100, 1)
        return None

    @property
    def average_pace(self):
        if self.duration is not None and self.distance and self.distance > 0:
            return round(self.duration / 60 / (self.distance / 1000), 2)
        return None

    @classmethod
    def from_state(cls, state):
        fault = _label(_field(state, "fault"))
        status = _label(_field(state, "workout_state", "state", "status"))
        imperial = _field(state, "imperial")
        return cls(
            speed=_field(state, "speed_kmh", "current_speed_kmh", "speed"),
            distance=_field(state, "distance_m"),
            duration=_field(state, "elapsed_seconds"),
            steps=_field(state, "steps"),
            calories=_field(state, "energy_kcal"),
            status=f"fault_{fault}" if fault else status,
            min_speed=_field(state, "min_speed_kmh"),
            max_speed=_field(state, "max_speed_kmh"),
            unit_system=("imperial" if imperial else "metric") if isinstance(imperial, bool) else None,
        )


@dataclass(frozen=True)
class WorkoutSummary:
    """Last observed completed workout, not an on-device historical record."""
    completed_at: datetime
    distance: float | None
    duration: int | None
    steps: int | None
    calories: float | None
    average_speed: float | None
    average_cadence: float | None
    average_pace: float | None
    step_length: float | None
    peak_speed: float | None

    @classmethod
    def from_snapshot(cls, sample, completed_at):
        return cls(completed_at, sample.distance, sample.duration, sample.steps,
                   sample.calories, sample.average_speed, sample.average_cadence,
                   sample.average_pace, sample.step_length, sample.peak_speed)

    def as_dict(self):
        return {**asdict(self), "completed_at": self.completed_at.isoformat()}

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            return None
        try:
            completed_at = datetime.fromisoformat(data["completed_at"])
            if completed_at.tzinfo is None:
                return None
            return cls(**{**data, "completed_at": completed_at})
        except (KeyError, TypeError, ValueError):
            return None


class WorkoutTracker:
    """Track observed workout metrics without treating link loss as completion."""

    ACTIVE = {"running", "pausing", "paused"}
    END = {"summary", "standby", "idle"}

    def __init__(self, last_workout=None):
        self.last_workout = last_workout
        self._reset()

    def _reset(self):
        self._sample = None
        self._peak = None
        self._points = deque()
        self._status = None
        self._completed_at = None

    def _cadence(self, sample):
        """Use elapsed workout time, never elapsed wall clock or duplicate frames."""
        if sample.status != "running" or sample.duration is None or sample.steps is None:
            self._points.clear()
            return None
        point = (sample.duration, sample.steps)
        if self._points:
            previous = self._points[-1]
            if point[0] < previous[0] or point[1] < previous[1] or point[0] - previous[0] > 15:
                self._points.clear()
            elif point[0] == previous[0]:
                self._points.pop()
        self._points.append(point)
        while len(self._points) > 1 and point[0] - self._points[0][0] > 15:
            self._points.popleft()
        elapsed = point[0] - self._points[0][0]
        if elapsed < 5:
            return None
        return round((point[1] - self._points[0][1]) * 60 / elapsed, 1)

    def observe(self, sample, now):
        if sample is None:
            self._reset()
            return None

        status = sample.status
        if status in self.ACTIVE:
            # A counter decrease during activity can indicate a new workout.
            if self._status not in self.ACTIVE or (
                self._sample is not None and sample.duration is not None
                and self._sample.duration is not None and sample.duration < self._sample.duration
            ):
                self._reset()
            if sample.speed is not None:
                self._peak = sample.speed if self._peak is None else max(self._peak, sample.speed)
            sample = replace(sample, peak_speed=self._peak, current_cadence=self._cadence(sample))
            self._sample = sample
        elif status == "summary" and self._sample is not None:
            # Summary counters may arrive after the status frame. Update the same
            # record rather than count it as a new workout.
            self._points.clear()
            sample = replace(sample, peak_speed=self._peak)
            if sample.duration and sample.duration >= (self._sample.duration or 0):
                # Preserve the last known counters if a partial summary update
                # has not reported them yet.
                self._sample = replace(sample, **{
                    key: getattr(self._sample, key) for key in ("distance", "steps", "calories")
                    if getattr(sample, key) is None
                })
            if self._sample.duration and self._sample.duration > 0:
                self._completed_at = self._completed_at or now
                self.last_workout = WorkoutSummary.from_snapshot(self._sample, self._completed_at)
        elif status in self.END:
            # Some firmware may skip summary and immediately reset counters.
            if self._status in self.ACTIVE and self._sample is not None and self._sample.duration:
                self.last_workout = WorkoutSummary.from_snapshot(self._sample, now)
            self._reset()
        else:
            # Do not finalize interrupted/faulted workouts as completed ones.
            self._reset()
        self._status = status
        return sample


class ControlUnavailable(RuntimeError):
    """Control is disabled, disconnected, or not valid in the current state."""


class Session:
    """Own one connection; never queue or replay a control across reconnects."""

    def __init__(self, resolve, make_client, publish, *, retry_min=5, retry_max=60,
                 enable_stop=False, enable_start=False, enable_speed=False, speed_limit=3.0,
                 is_status_update=lambda update: False, control_changed=lambda: None):
        self.resolve = resolve
        self.make_client = make_client
        self.publish = publish
        self.retry_min = retry_min
        self.retry_max = retry_max
        self.enable_stop = enable_stop
        self.enable_start = enable_start
        self.enable_speed = enable_speed
        self.speed_limit = speed_limit
        self.is_status_update = is_status_update
        self.control_changed = control_changed
        self._client = None
        self._stop_in_progress = False
        self._motion_in_progress = False
        self._start_requested = False
        self._status_at = None
        self._status_timer = None
        self._speed_task = None

    def _cancel_speed(self):
        # Never leave a pending ramp running after loss of fresh status or a
        # Stop request. The upstream client also cancels its internal ramp.
        if self._speed_task is not None and not self._speed_task.done():
            self._speed_task.cancel()

    def _clear_control_state(self):
        self._cancel_speed()
        self._client = None
        self._status_at = None
        self._start_requested = False
        if self._status_timer is not None:
            self._status_timer.cancel()
            self._status_timer = None

    def _status_expired(self):
        self._status_timer = None
        self._cancel_speed()
        self.control_changed()

    def _observe_control_status(self, client):
        self._status_at = monotonic()
        status = Snapshot.from_state(client.state).status
        if status not in {"idle", "standby"}:
            self._start_requested = False
        if status != "running":
            self._cancel_speed()
        if self._status_timer is not None:
            self._status_timer.cancel()
        self._status_timer = asyncio.get_running_loop().call_later(5.0, self._status_expired)

    @property
    def control_sample(self):
        client = self._client
        return Snapshot.from_state(client.state) if client is not None and client.ready else None

    @property
    def status_fresh(self):
        return self._status_at is not None and monotonic() - self._status_at < 5.0

    @property
    def speed_bounds(self):
        """Use metric reported limits, never an assumed hardware speed range."""
        sample = self.control_sample
        if sample is None or sample.unit_system != "metric":
            return None
        values = (sample.min_speed, sample.max_speed, self.speed_limit)
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not isfinite(v) for v in values):
            return None
        lower = sample.min_speed
        upper = floor(min(sample.max_speed, self.speed_limit) * 10 + 1e-8) / 10
        return (lower, upper) if 0 < lower <= upper else None

    @property
    def can_start(self):
        sample = self.control_sample
        return bool(self.enable_start and self.status_fresh and self.speed_bounds is not None
                    and sample is not None and sample.status in {"idle", "standby"}
                    and sample.speed == 0 and not self._start_requested
                    and not self._stop_in_progress and not self._motion_in_progress)

    @property
    def can_set_speed(self):
        sample = self.control_sample
        return bool(self.enable_speed and self.status_fresh and self.speed_bounds is not None
                    and sample is not None and sample.status == "running"
                    and not isinstance(sample.speed, bool) and isinstance(sample.speed, (int, float))
                    and isfinite(sample.speed) and sample.speed > 0
                    and not self._stop_in_progress and not self._motion_in_progress)

    def speed_step_target(self, step):
        """Return a full 0.5 km/h step from telemetry, or no permitted target."""
        if step not in (-0.5, 0.5) or not self.can_set_speed:
            return None
        speed = self.control_sample.speed
        # Protocol speeds use tenths; reject malformed telemetry rather than
        # rounding it into an unintended step.
        if abs(speed * 10 - round(speed * 10)) > 1e-7:
            return None
        target = round(speed + step, 1)
        lower, upper = self.speed_bounds
        return target if lower <= target <= upper else None

    async def adjust_speed(self, step):
        """Recheck a button press against the latest observed speed and limits."""
        target = self.speed_step_target(step)
        if target is None:
            raise ControlUnavailable("A full 0.5 km/h speed step is unavailable")
        await self.set_speed(target)

    @property
    def can_stop(self):
        """Expose stop only for an active workout on the current ready client."""
        sample = self.control_sample
        return bool(self.enable_stop and sample is not None and not self._stop_in_progress
                    and sample.status in {"countdown", "running", "pausing", "paused"})

    async def stop(self):
        """Send one explicit stop request; no success or safety guarantee."""
        if not self.can_stop or self._stop_in_progress:
            raise ControlUnavailable("Stop is unavailable or a stop request is already in progress")
        client = self._client
        self._stop_in_progress = True
        try:
            self._cancel_speed()
            self.control_changed()
            await client.stop()
        finally:
            self._stop_in_progress = False
            self.control_changed()

    async def start(self):
        """Start once from fresh, stationary standby/idle; never resume."""
        if not self.can_start:
            raise ControlUnavailable("Start requires fresh stationary standby telemetry and explicit enablement")
        client = self._client
        self._start_requested = True
        self._motion_in_progress = True
        try:
            self.control_changed()
            await client.start()
        finally:
            self._motion_in_progress = False
            self.control_changed()

    async def set_speed(self, speed):
        """Adjust a running belt within the reported and configured metric limits."""
        if not self.can_set_speed:
            raise ControlUnavailable("Speed changes require fresh running telemetry and explicit enablement")
        lower, upper = self.speed_bounds
        if (isinstance(speed, bool) or not isinstance(speed, (int, float)) or not isfinite(speed)
                or not lower <= speed <= upper or abs(speed * 10 - round(speed * 10)) > 1e-7):
            raise ControlUnavailable("Requested speed is outside the permitted range or 0.1 km/h steps")
        client = self._client
        self._motion_in_progress = True
        try:
            self.control_changed()
            self._speed_task = asyncio.create_task(client.set_speed(speed))
            await self._speed_task
        except asyncio.CancelledError:
            # A user/HA cancellation still propagates. An internally cancelled
            # ramp is reported as an interrupted request, not as success.
            if asyncio.current_task().cancelling():
                raise
            raise ControlUnavailable("Speed request interrupted; check actual belt speed") from None
        finally:
            self._speed_task = None
            self._motion_in_progress = False
            self.control_changed()

    async def _attempt(self, device):
        """Keep callback state isolated from subsequent attempts."""
        ready = False
        active = True
        lost = asyncio.Event()
        client = None

        def on_update(update):
            if (active and not lost.is_set() and client is not None
                    and (self.enable_start or self.enable_speed) and self.is_status_update(update)):
                self._observe_control_status(client)
            if active and ready and not lost.is_set() and client is not None:
                self.publish(Snapshot.from_state(client.state))

        def on_lost(_error):
            if active:
                lost.set()
                if self._client is client:
                    self._clear_control_state()
                if ready:
                    self.publish(None)

        try:
            client = self.make_client(device, on_update, on_lost)
            async with client:
                if lost.is_set():
                    return False
                ready = True
                self._client = client
                try:
                    self.publish(Snapshot.from_state(client.state))
                    await lost.wait()
                    return True
                finally:
                    if self._client is client:
                        self._clear_control_state()
        finally:
            active = False
            self._clear_control_state()

    async def run(self):
        delay = self.retry_min
        try:
            while True:
                was_connected = False
                try:
                    device = self.resolve()
                    if device is not None:
                        was_connected = await self._attempt(device)
                except asyncio.CancelledError:
                    raise
                except Exception:
                    _LOGGER.debug("CITYSPORTS connection attempt failed", exc_info=True)
                finally:
                    self.publish(None)

                if was_connected:
                    delay = self.retry_min
                await asyncio.sleep(delay)
                delay = min(delay * 2, self.retry_max)
        finally:
            self.publish(None)
