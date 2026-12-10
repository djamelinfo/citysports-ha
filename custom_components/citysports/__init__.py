"""CITYSPORTS EFC custom integration."""
from homeassistant.components import bluetooth
from homeassistant.const import CONF_ADDRESS, Platform
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from citysports_efc_ble import BleakTransport, EfcClient

import logging

from .session import Session

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR]


async def async_setup_entry(hass, entry):
    """Set up entities even if the treadmill is currently powered off."""
    address = entry.data[CONF_ADDRESS]
    coordinator = DataUpdateCoordinator(
        hass, _LOGGER, config_entry=entry, name="CITYSPORTS Treadmill"
    )

    def resolve():
        return bluetooth.async_ble_device_from_address(hass, address, connectable=True)

    def make_client(device, on_update, on_lost):
        return EfcClient(
            BleakTransport(device),
            allow_control=False,
            update_callback=on_update,
            connection_lost_callback=on_lost,
        )

    session = Session(resolve, make_client, coordinator.async_set_updated_data)
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_create_background_task(hass, session.run(), "CITYSPORTS BLE session")
    return True


async def async_unload_entry(hass, entry):
    """Unload platforms; Home Assistant cancels entry-owned tasks on unload."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
