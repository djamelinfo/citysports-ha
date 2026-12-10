"""Optional compatibility checks against the pinned real dependencies."""
import importlib.util
import inspect
import unittest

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
        self.assertEqual(session.Snapshot.from_state(state), session.Snapshot(0, 0, 0, 0, 0, "standby"))

    def test_walking_counters_mapping(self):
        from citysports_efc_ble import EfcState, WorkoutState, parse_frame

        state = EfcState(speed_kmh=3.0, imperial=False, workout_state=WorkoutState.RUNNING)
        state = state.with_frame(parse_frame(WALKING_COUNTERS))
        self.assertEqual(session.Snapshot.from_state(state), session.Snapshot(3.0, 117, 161, 234, 3.8, "running"))


@unittest.skipUnless(
    importlib.util.find_spec("homeassistant") and importlib.util.find_spec("citysports_efc_ble"),
    "Install Home Assistant and the pinned BLE dependency to run these checks",
)
class HomeAssistantImportTests(unittest.TestCase):
    def test_integration_modules_import(self):
        from custom_components.citysports import binary_sensor, config_flow, sensor

        self.assertEqual(len(sensor.SENSORS), 6)
        self.assertEqual(config_flow.CitysportsConfigFlow.VERSION, 1)
        self.assertTrue(hasattr(binary_sensor, "ConnectionSensor"))

