"""Explicit experimental start and stop controls; not safety interlocks."""
from homeassistant.components.button import ButtonEntity
from homeassistant.exceptions import HomeAssistantError
from citysports_efc_ble import EfcError

from .entity import CitysportsEntity
from .session import ControlUnavailable


async def async_setup_entry(hass, entry, async_add_entities):
    # Stable entity IDs, unavailable until explicitly enabled.
    async_add_entities([StopButton(entry), StartButton(entry)])


class StopButton(CitysportsEntity, ButtonEntity):
    _attr_name = "Stop workout"
    _attr_icon = "mdi:stop-circle-outline"

    def __init__(self, entry):
        super().__init__(entry, "stop_workout")

    @property
    def available(self):
        return super().available and self.coordinator.session.can_stop

    async def async_press(self):
        try:
            await self.coordinator.session.stop()
        except (ControlUnavailable, EfcError) as err:
            raise HomeAssistantError(
                "Stop request unavailable or failed. Check treadmill speed and use the physical controls."
            ) from err


class StartButton(CitysportsEntity, ButtonEntity):
    _attr_name = "Start workout"
    _attr_icon = "mdi:play-circle-outline"

    def __init__(self, entry):
        super().__init__(entry, "start_workout")

    @property
    def available(self):
        return super().available and self.coordinator.session.can_start

    async def async_press(self):
        try:
            await self.coordinator.session.start()
        except (ControlUnavailable, EfcError) as err:
            raise HomeAssistantError(
                "Start request unavailable or failed. Check the treadmill locally; do not retry blindly."
            ) from err
