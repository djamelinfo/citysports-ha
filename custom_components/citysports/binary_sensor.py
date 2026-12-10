"""Connection and motion indication."""
from homeassistant.components.binary_sensor import BinarySensorEntity, BinarySensorDeviceClass
from homeassistant.const import EntityCategory
from .entity import CitysportsEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([
        ConnectionSensor(entry), RunningSensor(entry),
        FaultSensor(entry, "fault_detected", "Fault detected"),
        FaultSensor(entry, "safety_key_removed", "Safety key removed", "safety_key_removed"),
    ])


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


class FaultSensor(CitysportsEntity, BinarySensorEntity):
    """Diagnostic indication of a reported fault, not a safety interlock."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, entry, key, name, fault_code=None):
        super().__init__(entry, key)
        self._attr_name = name
        self._fault_code = fault_code

    @property
    def available(self):
        data = self.coordinator.data
        return super().available and data is not None and data.fault is not None

    @property
    def is_on(self):
        fault = getattr(self.coordinator.data, "fault", None)
        if fault is None:
            return None
        return fault == self._fault_code if self._fault_code else fault != "none"
