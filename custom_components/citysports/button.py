"""Explicit experimental workout controls; not safety interlocks."""
from homeassistant.components.button import ButtonEntity
from homeassistant.exceptions import HomeAssistantError
from citysports_efc_ble import EfcError

from .entity import CitysportsEntity
from .session import ControlUnavailable


async def async_setup_entry(hass, entry, async_add_entities):
    # Stable entity IDs, unavailable until explicitly enabled.
    async_add_entities([
        StopButton(entry), StartButton(entry),
        SpeedStepButton(entry, -0.5), SpeedStepButton(entry, 0.5),
    ])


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


class SpeedStepButton(CitysportsEntity, ButtonEntity):
    """Change observed belt speed by one fixed 0.5 km/h step."""

    def __init__(self, entry, step):
        direction = "increase" if step > 0 else "decrease"
        super().__init__(entry, f"{direction}_speed")
        self._step = step
        self._attr_name = f"{direction.capitalize()} speed"
        self._attr_icon = "mdi:plus" if step > 0 else "mdi:minus"

    @property
    def available(self):
        return (super().available
                and self.coordinator.session.speed_step_target(self._step) is not None)

    async def async_press(self):
        try:
            await self.coordinator.session.adjust_speed(self._step)
        except (ControlUnavailable, EfcError) as err:
            raise HomeAssistantError(
                "Speed request unavailable or failed. Check actual speed and use physical controls."
            ) from err
