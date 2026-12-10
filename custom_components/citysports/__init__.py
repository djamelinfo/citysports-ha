"""CITYSPORTS EFC custom integration."""
from homeassistant.components import bluetooth
from homeassistant.const import CONF_ADDRESS, Platform
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util
from citysports_efc_ble import BleakTransport, EfcClient, StatusFrame

import logging

from .const import (
    CONF_ENABLE_START, CONF_ENABLE_STOP, CONF_ENABLE_SPEED, CONF_REMOTE_SPEED_LIMIT,
    DEFAULT_REMOTE_SPEED_LIMIT, DOMAIN,
)
from .session import Session, WorkoutSummary, WorkoutTracker
from .workout_statistics import WorkoutStatistics

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.BUTTON]


@callback
def _remove_legacy_speed_control(hass, entry):
    """Retire the old slider when upgrading to speed buttons."""
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id(
        "number", DOMAIN, f"{entry.data[CONF_ADDRESS]}_belt_speed_control",
    )
    if entity_id is not None and registry.async_get(entity_id).config_entry_id == entry.entry_id:
        registry.async_remove(entity_id)


def _summary_store(hass, entry):
    return Store(hass, 1, f"{DOMAIN}.{entry.entry_id}.last_workout")


def _statistics_store(hass, entry):
    # Store summary and aggregates together so a completed workout is atomic.
    return Store(hass, 1, f"{DOMAIN}.{entry.entry_id}.workout_statistics")


class CitysportsCoordinator(DataUpdateCoordinator):
    """Publish live samples and keep the last completed workout separately."""

    def __init__(self, hass, entry, store, restored, statistics):
        super().__init__(hass, _LOGGER, config_entry=entry, name="CITYSPORTS Treadmill")
        self.store = store
        self.tracker = WorkoutTracker(restored)
        self.statistics = statistics
        self.statistics.refresh(dt_util.now().date())

    @property
    def last_workout(self):
        return self.tracker.last_workout

    def stored_data(self):
        return {
            "last_workout": self.last_workout.as_dict() if self.last_workout is not None else None,
            "statistics": self.statistics.as_dict(),
        }

    @callback
    def refresh_statistics(self, now):
        """Reset calendar windows at local midnight even if BLE is offline."""
        if self.statistics.refresh(dt_util.as_local(now).date()):
            self.async_set_updated_data(self.data)

    def publish(self, sample):
        previous = self.last_workout
        now = dt_util.utcnow()
        today = dt_util.as_local(now).date()
        self.statistics.refresh(today)
        sample = self.tracker.observe(sample, now)
        if self.last_workout is not None and self.last_workout != previous:
            self.statistics.record(self.last_workout, dt_util.as_local(self.last_workout.completed_at).date(), today)
            self.store.async_delay_save(self.stored_data, 1)
        self.async_set_updated_data(sample)


async def async_setup_entry(hass, entry):
    """Set up entities even if the treadmill is currently powered off."""
    address = entry.data[CONF_ADDRESS]
    store = _statistics_store(hass, entry)
    payload = await store.async_load()
    if payload is None:
        # Preserve the v0.2 last-workout entity values without counting an old
        # workout as new activity or pretending to know earlier history.
        restored = WorkoutSummary.from_dict(await _summary_store(hass, entry).async_load())
        statistics = WorkoutStatistics()
    else:
        restored = WorkoutSummary.from_dict(payload["last_workout"])
        statistics = WorkoutStatistics.from_dict(payload["statistics"])
    coordinator = CitysportsCoordinator(hass, entry, store, restored, statistics)
    enable_stop = entry.options.get(CONF_ENABLE_STOP, False) is True
    enable_start = entry.options.get(CONF_ENABLE_START, False) is True
    enable_speed = entry.options.get(CONF_ENABLE_SPEED, False) is True
    speed_limit = entry.options.get(CONF_REMOTE_SPEED_LIMIT, DEFAULT_REMOTE_SPEED_LIMIT)

    def resolve():
        return bluetooth.async_ble_device_from_address(hass, address, connectable=True)

    def make_client(device, on_update, on_lost):
        return EfcClient(
            BleakTransport(device),
            allow_control=enable_stop or enable_start or enable_speed,
            update_callback=on_update,
            connection_lost_callback=on_lost,
        )

    session = Session(
        resolve, make_client, coordinator.publish,
        enable_stop=enable_stop, enable_start=enable_start, enable_speed=enable_speed,
        speed_limit=speed_limit, is_status_update=lambda update: isinstance(update.frame, StatusFrame),
        control_changed=coordinator.async_update_listeners,
    )
    coordinator.session = session
    entry.runtime_data = coordinator
    _remove_legacy_speed_control(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(async_track_time_change(
        hass, coordinator.refresh_statistics, hour=0, minute=0, second=0,
    ))
    entry.async_create_background_task(hass, session.run(), "CITYSPORTS BLE session")
    return True


async def async_unload_entry(hass, entry):
    """Unload platforms; Home Assistant cancels entry-owned tasks on unload."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.store.async_save(entry.runtime_data.stored_data())
    return unloaded


async def async_remove_entry(hass, entry):
    """Remove the saved workout and statistics when the entry is deleted."""
    await _statistics_store(hass, entry).async_remove()
    await _summary_store(hass, entry).async_remove()
