"""Connection and motion indication."""
from homeassistant.components.binary_sensor import BinarySensorEntity, BinarySensorDeviceClass
from .entity import CitysportsEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([ConnectionSensor(entry), RunningSensor(entry)])


class ConnectionSensor(CitysportsEntity, BinarySensorEntity):
    _attr_name = "Connected"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, entry):
        super().__init__(entry, "connected")

    @property
    def is_on(self):
        return self.coordinator.data is not None


class RunningSensor(CitysportsEntity, BinarySensorEntity):
    _attr_name = "Running"
    _attr_icon = "mdi:run"

    def __init__(self, entry):
        super().__init__(entry, "running")

    @property
    def available(self):
        return (
            super().available
            and self.coordinator.data is not None
            and self.coordinator.data.speed is not None
        )

    @property
    def is_on(self):
        data = self.coordinator.data
        return bool(data is not None and data.speed is not None and data.speed > 0)
