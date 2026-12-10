"""Experimental belt speed control, available only while running."""
from citysports_efc_ble import EfcError
from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import UnitOfSpeed
from homeassistant.exceptions import HomeAssistantError

from .entity import CitysportsEntity
from .session import ControlUnavailable


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([BeltSpeedNumber(entry)])


class BeltSpeedNumber(CitysportsEntity, NumberEntity):
    _attr_name = "Belt speed control"
    _attr_device_class = NumberDeviceClass.SPEED
    _attr_native_unit_of_measurement = UnitOfSpeed.KILOMETERS_PER_HOUR
    _attr_native_step = 0.1
    _attr_mode = NumberMode.SLIDER
    _attr_icon = "mdi:speedometer"

    def __init__(self, entry):
        super().__init__(entry, "belt_speed_control")

    @property
    def available(self):
        return super().available and self.coordinator.session.can_set_speed

    @property
    def native_min_value(self):
        bounds = self.coordinator.session.speed_bounds
        return bounds[0] if bounds else 0.0

    @property
    def native_max_value(self):
        bounds = self.coordinator.session.speed_bounds
        return bounds[1] if bounds else 0.1

    @property
    def native_value(self):
        sample = self.coordinator.session.control_sample
        if sample is not None and sample.speed is not None and self.native_min_value <= sample.speed <= self.native_max_value:
            return sample.speed
        return None

    async def async_set_native_value(self, value):
        try:
            await self.coordinator.session.set_speed(value)
        except (ControlUnavailable, EfcError) as err:
            raise HomeAssistantError(
                "Speed request unavailable or failed. Check actual speed and use physical controls."
            ) from err
