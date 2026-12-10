"""Live telemetry, diagnostics and the last observed workout."""
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass, SensorStateClass
from homeassistant.const import EntityCategory, UnitOfSpeed, UnitOfLength, UnitOfTime

from .entity import CitysportsEntity

SENSORS = (
    ("speed", "Speed", SensorDeviceClass.SPEED, UnitOfSpeed.KILOMETERS_PER_HOUR, "mdi:speedometer"),
    ("distance", "Session distance", SensorDeviceClass.DISTANCE, UnitOfLength.METERS, "mdi:map-marker-distance"),
    ("duration", "Session duration", SensorDeviceClass.DURATION, UnitOfTime.SECONDS, "mdi:timer-outline"),
    ("steps", "Session steps", None, "steps", "mdi:shoe-print"),
    ("calories", "Session calories", None, "kcal", "mdi:fire"),
    ("status", "Workout status", None, None, "mdi:run"),
    ("min_speed", "Minimum speed", SensorDeviceClass.SPEED, UnitOfSpeed.KILOMETERS_PER_HOUR, "mdi:speedometer-slow"),
    ("max_speed", "Maximum speed", SensorDeviceClass.SPEED, UnitOfSpeed.KILOMETERS_PER_HOUR, "mdi:speedometer"),
    ("unit_system", "Device unit system", None, None, "mdi:ruler"),
    ("fault", "Fault status", None, None, "mdi:alert-circle-outline"),
    ("average_speed", "Session average speed", SensorDeviceClass.SPEED, UnitOfSpeed.KILOMETERS_PER_HOUR, "mdi:speedometer-medium"),
    ("peak_speed", "Session peak speed", SensorDeviceClass.SPEED, UnitOfSpeed.KILOMETERS_PER_HOUR, "mdi:speedometer"),
    ("average_cadence", "Session average cadence", None, "steps/min", "mdi:shoe-print"),
    ("current_cadence", "Current cadence", None, "steps/min", "mdi:shoe-print"),
    ("step_length", "Session average step length", SensorDeviceClass.DISTANCE, UnitOfLength.CENTIMETERS, "mdi:ruler"),
    ("average_pace", "Session average pace", None, "min/km", "mdi:timer-outline"),
)

DIAGNOSTICS = {"min_speed", "max_speed", "unit_system", "fault"}
MEASUREMENTS = {"speed", "current_cadence"}
LAST_SENSORS = (
    ("completed_at", "Last workout completed", SensorDeviceClass.TIMESTAMP, None, "mdi:calendar-clock"),
    ("distance", "Last workout distance", SensorDeviceClass.DISTANCE, UnitOfLength.METERS, "mdi:map-marker-distance"),
    ("duration", "Last workout duration", SensorDeviceClass.DURATION, UnitOfTime.SECONDS, "mdi:timer-outline"),
    ("steps", "Last workout steps", None, "steps", "mdi:shoe-print"),
    ("calories", "Last workout calories", None, "kcal", "mdi:fire"),
    ("average_speed", "Last workout average speed", SensorDeviceClass.SPEED, UnitOfSpeed.KILOMETERS_PER_HOUR, "mdi:speedometer-medium"),
    ("peak_speed", "Last workout peak speed", SensorDeviceClass.SPEED, UnitOfSpeed.KILOMETERS_PER_HOUR, "mdi:speedometer"),
    ("average_cadence", "Last workout average cadence", None, "steps/min", "mdi:shoe-print"),
    ("step_length", "Last workout average step length", SensorDeviceClass.DISTANCE, UnitOfLength.CENTIMETERS, "mdi:ruler"),
    ("average_pace", "Last workout average pace", None, "min/km", "mdi:timer-outline"),
)

STATISTICS_PERIODS = {"daily": "Daily", "weekly": "Weekly", "monthly": "Monthly", "total": "Total"}
STATISTICS_METRICS = (
    ("distance", "distance", SensorDeviceClass.DISTANCE, UnitOfLength.METERS, "mdi:map-marker-distance"),
    ("duration", "duration", SensorDeviceClass.DURATION, UnitOfTime.SECONDS, "mdi:timer-outline"),
    ("steps", "steps", None, "steps", "mdi:shoe-print"),
    ("calories", "calories", None, "kcal", "mdi:fire"),
    ("workouts", "workouts", None, None, "mdi:counter"),
)


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([
        *(CitysportsSensor(entry, spec) for spec in SENSORS),
        *(LastWorkoutSensor(entry, spec) for spec in LAST_SENSORS),
        *(StatisticsSensor(entry, period, spec) for period in STATISTICS_PERIODS for spec in STATISTICS_METRICS),
    ])


class CitysportsSensor(CitysportsEntity, SensorEntity):
    def __init__(self, entry, spec, *, prefix=""):
        key, name, device_class, unit, icon = spec
        super().__init__(entry, prefix + key)
        self._key = key
        self._attr_name = name
        self._attr_device_class = device_class
        self._attr_native_unit_of_measurement = unit
        self._attr_icon = icon
        if key == "step_length":
            self._attr_suggested_unit_of_measurement = UnitOfLength.CENTIMETERS
        if not prefix:
            if key in MEASUREMENTS:
                self._attr_state_class = SensorStateClass.MEASUREMENT
            if key in DIAGNOSTICS:
                self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def available(self):
        return super().available and self.coordinator.data is not None

    @property
    def native_value(self):
        return getattr(self.coordinator.data, self._key, None)


class LastWorkoutSensor(CitysportsSensor):
    """Historical values remain available when the treadmill is offline."""

    def __init__(self, entry, spec):
        super().__init__(entry, spec, prefix="last_workout_")

    @property
    def available(self):
        return self.coordinator.last_workout is not None

    @property
    def native_value(self):
        return getattr(self.coordinator.last_workout, self._key, None)


class StatisticsSensor(CitysportsSensor):
    """Persistent calendar and all-time aggregates, available offline."""

    def __init__(self, entry, period, spec):
        key, name, device_class, unit, icon = spec
        super().__init__(entry, (key, f"{STATISTICS_PERIODS[period]} {name}", device_class, unit, icon),
                         prefix=f"statistics_{period}_")
        self._period = period
        self._attr_state_class = SensorStateClass.TOTAL if period == "total" else SensorStateClass.TOTAL_INCREASING
        if key == "distance":
            self._attr_suggested_unit_of_measurement = UnitOfLength.KILOMETERS

    @property
    def available(self):
        return True

    @property
    def native_value(self):
        return getattr(self.coordinator.statistics.get(self._period), self._key)
