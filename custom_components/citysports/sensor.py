"""Live session telemetry; no lifetime-total claims."""
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass, SensorStateClass
from homeassistant.const import UnitOfSpeed, UnitOfLength, UnitOfTime

from .entity import CitysportsEntity

SENSORS = (
    ("speed", "Speed", SensorDeviceClass.SPEED, UnitOfSpeed.KILOMETERS_PER_HOUR, "mdi:speedometer"),
    ("distance", "Session distance", SensorDeviceClass.DISTANCE, UnitOfLength.METERS, "mdi:map-marker-distance"),
    ("duration", "Session duration", SensorDeviceClass.DURATION, UnitOfTime.SECONDS, "mdi:timer-outline"),
    ("steps", "Session steps", None, "steps", "mdi:shoe-print"),
    ("calories", "Session calories", None, "kcal", "mdi:fire"),
    ("status", "Workout status", None, None, "mdi:run"),
)


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(CitysportsSensor(entry, spec) for spec in SENSORS)


class CitysportsSensor(CitysportsEntity, SensorEntity):
    def __init__(self, entry, spec):
        key, name, device_class, unit, icon = spec
        super().__init__(entry, key)
        self._key = key
        self._attr_name = name
        self._attr_device_class = device_class
        self._attr_native_unit_of_measurement = unit
        self._attr_icon = icon
        if key == "speed":
            self._attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def available(self):
        return super().available and self.coordinator.data is not None

    @property
    def native_value(self):
        return getattr(self.coordinator.data, self._key, None)
