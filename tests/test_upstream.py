"""Optional compatibility checks against the pinned real dependencies."""
import importlib.util
import inspect
import unittest
from datetime import datetime, timezone
from time import monotonic
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from test_controls import Client
from test_session import session
from test_probe import CAPTURED_STATUS, CAPTURED_COUNTERS, WALKING_COUNTERS


@unittest.skipUnless(
    importlib.util.find_spec("citysports_efc_ble"),
    "Install the pinned BLE dependency on Python 3.14 to run these checks",
)
class UpstreamTests(unittest.TestCase):
    def test_client_constructor_contract(self):
        from citysports_efc_ble import BleakTransport, EfcClient

        inspect.signature(BleakTransport).bind(object())
        inspect.signature(EfcClient).bind(
            object(), allow_control=False, update_callback=lambda update: None,
            connection_lost_callback=lambda error: None,
        )
        self.assertTrue(hasattr(EfcClient, "__aenter__"))
        self.assertTrue(hasattr(EfcClient, "__aexit__"))
        self.assertTrue(hasattr(EfcClient, "ready"))
        for name in ("start", "stop", "set_speed"):
            self.assertTrue(inspect.iscoroutinefunction(getattr(EfcClient, name)))

    def test_real_state_mapping(self):
        from citysports_efc_ble import EfcState, WorkoutState

        state = EfcState(
            speed_kmh=4.2, distance_m=125, elapsed_seconds=120,
            steps=200, energy_kcal=11.2, workout_state=WorkoutState.RUNNING,
        )
        self.assertEqual(
            session.Snapshot.from_state(state),
            session.Snapshot(4.2, 125, 120, 200, 11.2, "running"),
        )
        self.assertEqual(session.Snapshot.from_state(EfcState()), session.Snapshot())

    def test_real_wp9_frames(self):
        from citysports_efc_ble import EfcState, parse_frame

        state = EfcState().with_frame(parse_frame(CAPTURED_STATUS))
        state = state.with_frame(parse_frame(CAPTURED_COUNTERS))
        self.assertEqual(state.min_speed_kmh, 1.0)
        self.assertEqual(state.max_speed_kmh, 12.0)
        self.assertEqual(session.Snapshot.from_state(state), session.Snapshot(
            0, 0, 0, 0, 0, "standby", min_speed=1.0, max_speed=12.0, unit_system="metric"
        ))

    def test_walking_counters_mapping(self):
        from citysports_efc_ble import EfcState, WorkoutState, parse_frame

        state = EfcState(speed_kmh=3.0, imperial=False, workout_state=WorkoutState.RUNNING)
        state = state.with_frame(parse_frame(WALKING_COUNTERS))
        self.assertEqual(session.Snapshot.from_state(state), session.Snapshot(
            3.0, 117, 161, 234, 3.8, "running", unit_system="metric"
        ))


@unittest.skipUnless(
    importlib.util.find_spec("homeassistant") and importlib.util.find_spec("citysports_efc_ble"),
    "Install Home Assistant and the pinned BLE dependency to run these checks",
)
class HomeAssistantImportTests(unittest.TestCase):
    def test_integration_modules_import(self):
        from custom_components.citysports import PLATFORMS, binary_sensor, button, config_flow, sensor
        from homeassistant.const import Platform

        self.assertEqual(len(sensor.SENSORS), 16)
        self.assertEqual(len(sensor.LAST_SENSORS), 10)
        self.assertEqual(len({spec[0] for spec in sensor.SENSORS}), len(sensor.SENSORS))
        self.assertEqual(len({spec[0] for spec in sensor.LAST_SENSORS}), len(sensor.LAST_SENSORS))
        self.assertEqual(config_flow.CitysportsConfigFlow.VERSION, 1)
        self.assertTrue(hasattr(binary_sensor, "ConnectionSensor"))
        self.assertTrue(hasattr(button, "StartButton"))
        self.assertTrue(hasattr(button, "StopButton"))
        self.assertTrue(hasattr(button, "SpeedStepButton"))
        self.assertNotIn(Platform.NUMBER, PLATFORMS)

    def test_entity_keys_and_offline_summary_availability(self):
        from homeassistant.const import CONF_ADDRESS
        from homeassistant.components.sensor import SensorStateClass
        from custom_components.citysports import binary_sensor, sensor
        from custom_components.citysports.workout_statistics import WorkoutStatistics

        summary = session.WorkoutSummary.from_snapshot(
            session.Snapshot(3.0, 100, 120, 200, 5, "summary", peak_speed=4.0),
            datetime(2026, 12, 10, tzinfo=timezone.utc),
        )
        statistics = WorkoutStatistics()
        statistics.record(summary, summary.completed_at.date(), summary.completed_at.date())
        coordinator = SimpleNamespace(data=None, last_workout=summary, last_update_success=True, statistics=statistics)
        entry = SimpleNamespace(data={CONF_ADDRESS: "AA:BB:CC:DD:EE:FF"}, runtime_data=coordinator)
        entities = [sensor.CitysportsSensor(entry, spec) for spec in sensor.SENSORS]
        historical = [sensor.LastWorkoutSensor(entry, spec) for spec in sensor.LAST_SENSORS]
        entities.extend(historical)
        aggregate = [sensor.StatisticsSensor(entry, period, spec)
                     for period in sensor.STATISTICS_PERIODS for spec in sensor.STATISTICS_METRICS]
        entities.extend(aggregate)
        self.assertEqual(len(aggregate), 20)
        self.assertTrue(all(entity.available for entity in aggregate))
        self.assertEqual(aggregate[0].unique_id, "AA:BB:CC:DD:EE:FF_statistics_daily_distance")
        self.assertEqual(aggregate[0].native_value, 100)
        self.assertEqual(aggregate[0].state_class, SensorStateClass.TOTAL_INCREASING)
        self.assertEqual(aggregate[-1].native_value, 1)
        self.assertEqual(aggregate[-1].state_class, SensorStateClass.TOTAL)
        self.assertEqual(len({entity.unique_id for entity in entities}), len(entities))
        self.assertEqual(entities[0].unique_id, "AA:BB:CC:DD:EE:FF_speed")
        self.assertFalse(entities[0].available)
        self.assertTrue(historical[1].available)
        self.assertEqual(historical[1].native_value, 100)
        fault = binary_sensor.FaultSensor(entry, "safety_key_removed", "Safety key removed", "safety_key_removed")
        self.assertFalse(fault.available)
        coordinator.data = session.Snapshot(status="fault_safety_key_removed")
        self.assertTrue(fault.available)
        self.assertTrue(fault.is_on)
        coordinator.data = session.Snapshot(status="standby")
        self.assertFalse(fault.is_on)

    def test_coordinator_saves_only_changed_completed_workouts(self):
        from custom_components.citysports import CitysportsCoordinator
        from custom_components.citysports.workout_statistics import WorkoutStatistics

        coordinator = object.__new__(CitysportsCoordinator)
        coordinator.tracker = session.WorkoutTracker()
        coordinator.statistics = WorkoutStatistics()
        coordinator.store = Mock()
        coordinator.async_set_updated_data = Mock()
        coordinator.publish(session.Snapshot(3.0, 100, 120, 200, 5, "running"))
        coordinator.store.async_delay_save.assert_not_called()
        summary = session.Snapshot(0, 100, 120, 200, 5, "summary")
        coordinator.publish(summary)
        coordinator.store.async_delay_save.assert_called_once()
        save_callback = coordinator.store.async_delay_save.call_args.args[0]
        self.assertEqual(save_callback()["last_workout"]["distance"], 100)
        restored = WorkoutStatistics.from_dict(save_callback()["statistics"])
        self.assertEqual(restored.total.steps, 200)
        self.assertEqual(restored.total.workouts, 1)
        coordinator.publish(summary)
        coordinator.publish(None)
        coordinator.store.async_delay_save.assert_called_once()
        self.assertEqual(coordinator.last_workout.distance, 100)
        self.assertEqual(coordinator.statistics.total.workouts, 1)

    def test_control_entity_keys_and_default_availability(self):
        from homeassistant.const import CONF_ADDRESS
        from custom_components.citysports import button

        runner = session.Session(lambda: None, None, lambda sample: None)
        coordinator = SimpleNamespace(session=runner, last_update_success=True)
        entry = SimpleNamespace(data={CONF_ADDRESS: "AA:BB:CC:DD:EE:FF"}, runtime_data=coordinator)
        entities = (button.StartButton(entry), button.StopButton(entry),
                    button.SpeedStepButton(entry, -0.1), button.SpeedStepButton(entry, 0.1))
        self.assertEqual([entity.unique_id for entity in entities], [
            "AA:BB:CC:DD:EE:FF_start_workout", "AA:BB:CC:DD:EE:FF_stop_workout",
            "AA:BB:CC:DD:EE:FF_decrease_speed", "AA:BB:CC:DD:EE:FF_increase_speed",
        ])
        self.assertTrue(all(not entity.available for entity in entities))

    def test_upgrade_removes_only_the_entries_legacy_slider(self):
        from homeassistant.const import CONF_ADDRESS
        from custom_components.citysports import _remove_legacy_speed_control

        entry = SimpleNamespace(data={CONF_ADDRESS: "AA:BB:CC:DD:EE:FF"}, entry_id="treadmill")
        registry = Mock()
        registry.async_get_entity_id.return_value = "number.renamed_speed_slider"
        registry.async_get.return_value = SimpleNamespace(config_entry_id=entry.entry_id)
        with patch("custom_components.citysports.er.async_get", return_value=registry):
            _remove_legacy_speed_control(None, entry)
            registry.async_get_entity_id.assert_called_once_with(
                "number", "citysports", "AA:BB:CC:DD:EE:FF_belt_speed_control",
            )
            registry.async_remove.assert_called_once_with("number.renamed_speed_slider")
            registry.async_remove.reset_mock()
            registry.async_get.return_value.config_entry_id = "other_treadmill"
            _remove_legacy_speed_control(None, entry)
            registry.async_remove.assert_not_called()
            registry.async_get_entity_id.return_value = None
            _remove_legacy_speed_control(None, entry)
            registry.async_remove.assert_not_called()


@unittest.skipUnless(
    importlib.util.find_spec("homeassistant") and importlib.util.find_spec("citysports_efc_ble"),
    "Install Home Assistant and the pinned BLE dependency to run these checks",
)
class HomeAssistantButtonTests(unittest.IsolatedAsyncioTestCase):
    async def test_speed_button_setup_availability_and_presses(self):
        from homeassistant.const import CONF_ADDRESS
        from homeassistant.exceptions import HomeAssistantError
        from custom_components.citysports import button
        from custom_components.citysports.session import Session

        runner = Session(lambda: None, None, lambda sample: None, enable_speed=True)
        runner._client = Client()
        runner._client.state.workout_state = "running"
        runner._client.state.speed_kmh = 2.0
        runner._status_at = monotonic()
        coordinator = SimpleNamespace(session=runner, last_update_success=True)
        entry = SimpleNamespace(data={CONF_ADDRESS: "AA:BB:CC:DD:EE:FF"}, runtime_data=coordinator)
        entities = []
        await button.async_setup_entry(None, entry, entities.extend)
        self.assertEqual(len(entities), 4)
        decrease, increase = entities[-2:]
        self.assertEqual([decrease.name, increase.name], ["Decrease speed", "Increase speed"])
        self.assertTrue(decrease.available)
        self.assertTrue(increase.available)
        coordinator.last_update_success = False
        self.assertFalse(decrease.available)
        self.assertFalse(increase.available)
        coordinator.last_update_success = True
        await increase.async_press()
        self.assertEqual(runner._client.calls, [("speed", 2.1)])
        runner._client.state.speed_kmh = 2.9
        self.assertTrue(increase.available)
        await increase.async_press()
        self.assertEqual(runner._client.calls[-1], ("speed", 3.0))
        runner._client.state.speed_kmh = 3.0
        self.assertFalse(increase.available)
        self.assertTrue(decrease.available)
        with self.assertRaises(HomeAssistantError):
            await increase.async_press()
        await decrease.async_press()
        self.assertEqual(runner._client.calls[-1], ("speed", 2.9))
        runner._client.state.speed_kmh = 1.0
        self.assertFalse(decrease.available)
        self.assertTrue(increase.available)
        runner._client.state.workout_state = "paused"
        self.assertFalse(decrease.available)
        self.assertFalse(increase.available)
        with self.assertRaises(HomeAssistantError):
            await decrease.async_press()

    async def test_speed_buttons_wrap_bluetooth_failures(self):
        from citysports_efc_ble import EfcError
        from homeassistant.const import CONF_ADDRESS
        from homeassistant.exceptions import HomeAssistantError
        from custom_components.citysports import button

        runner = SimpleNamespace(adjust_speed=AsyncMock(side_effect=EfcError("write failed")))
        entry = SimpleNamespace(data={CONF_ADDRESS: "AA:BB:CC:DD:EE:FF"},
                                runtime_data=SimpleNamespace(session=runner))
        for step in (-0.1, 0.1):
            with self.assertRaises(HomeAssistantError):
                await button.SpeedStepButton(entry, step).async_press()
        self.assertEqual(runner.adjust_speed.await_count, 2)

