"""Transport-independent, read-only session and retry lifecycle."""
import asyncio
import logging
from dataclasses import dataclass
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

    @classmethod
    def from_state(cls, state):
        fault = _label(_field(state, "fault"))
        status = _label(_field(state, "workout_state", "state", "status"))
        return cls(
            speed=_field(state, "speed_kmh", "current_speed_kmh", "speed"),
            distance=_field(state, "distance_m"),
            duration=_field(state, "elapsed_seconds"),
            steps=_field(state, "steps"),
            calories=_field(state, "energy_kcal"),
            status=f"fault_{fault}" if fault else status,
        )


class Session:
    """Own a single connection, retry after failures, never issue motion commands."""

    def __init__(self, resolve, make_client, publish, *, retry_min=5, retry_max=60):
        self.resolve = resolve
        self.make_client = make_client
        self.publish = publish
        self.retry_min = retry_min
        self.retry_max = retry_max

    async def _attempt(self, device):
        """Keep callback state isolated from subsequent attempts."""
        ready = False
        active = True
        lost = asyncio.Event()
        client = None

        def on_update(_update):
            if active and ready and not lost.is_set() and client is not None:
                self.publish(Snapshot.from_state(client.state))

        def on_lost(_error):
            if active:
                lost.set()
                if ready:
                    self.publish(None)

        try:
            client = self.make_client(device, on_update, on_lost)
            async with client:
                if lost.is_set():
                    return False
                ready = True
                self.publish(Snapshot.from_state(client.state))
                await lost.wait()
                return True
        finally:
            active = False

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
