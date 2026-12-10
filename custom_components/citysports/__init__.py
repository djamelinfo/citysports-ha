"""CITYSPORTS EFC custom integration."""
from homeassistant.components import bluetooth
from homeassistant.const import CONF_ADDRESS, Platform
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util
from citysports_efc_ble import BleakTransport, EfcClient

import logging

from .const import DOMAIN
from .session import Session, WorkoutSummary, WorkoutTracker

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR]


def _summary_store(hass, entry):
    return Store(hass, 1, f"{DOMAIN}.{entry.entry_id}.last_workout")


class CitysportsCoordinator(DataUpdateCoordinator):
    """Publish live samples and keep the last completed workout separately."""

    def __init__(self, hass, entry, store, restored):
        super().__init__(hass, _LOGGER, config_entry=entry, name="CITYSPORTS Treadmill")
        self.store = store
        self.tracker = WorkoutTracker(restored)

    @property
    def last_workout(self):
        return self.tracker.last_workout

    def publish(self, sample):
        previous = self.last_workout
        sample = self.tracker.observe(sample, dt_util.utcnow())
        if self.last_workout is not None and self.last_workout != previous:
            self.store.async_delay_save(lambda: self.last_workout.as_dict(), 1)
        self.async_set_updated_data(sample)


async def async_setup_entry(hass, entry):
    """Set up entities even if the treadmill is currently powered off."""
    address = entry.data[CONF_ADDRESS]
    store = _summary_store(hass, entry)
    restored = WorkoutSummary.from_dict(await store.async_load())
    coordinator = CitysportsCoordinator(hass, entry, store, restored)

    def resolve():
        return bluetooth.async_ble_device_from_address(hass, address, connectable=True)

    def make_client(device, on_update, on_lost):
        return EfcClient(
            BleakTransport(device),
            allow_control=False,
            update_callback=on_update,
            connection_lost_callback=on_lost,
        )

    session = Session(resolve, make_client, coordinator.publish)
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_create_background_task(hass, session.run(), "CITYSPORTS BLE session")
    return True


async def async_unload_entry(hass, entry):
    """Unload platforms; Home Assistant cancels entry-owned tasks on unload."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded and entry.runtime_data.last_workout is not None:
        await entry.runtime_data.store.async_save(entry.runtime_data.last_workout.as_dict())
    return unloaded


async def async_remove_entry(hass, entry):
    """Remove the saved workout when the integration entry is deleted."""
    await _summary_store(hass, entry).async_remove()
