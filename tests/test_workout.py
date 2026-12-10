"""Tests for derived telemetry and last-workout retention."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import unittest

from test_session import session


NOW = datetime(2026, 12, 10, 12, tzinfo=timezone.utc)
Snapshot = session.Snapshot


def sample(duration=60, steps=100, distance=80, speed=4.8, status="running", calories=5):
    return Snapshot(speed, distance, duration, steps, calories, status)


class DerivedTests(unittest.TestCase):
    def test_metrics_and_unknowns(self):
        data = sample()
        self.assertEqual(data.average_speed, 4.8)
        self.assertEqual(data.average_cadence, 100)
        self.assertEqual(data.step_length, 80)
        self.assertEqual(data.average_pace, 12.5)
        for data in (Snapshot(), sample(duration=0, steps=0, distance=0)):
            self.assertIsNone(data.average_speed)
            self.assertIsNone(data.average_cadence)
            self.assertIsNone(data.step_length)
            self.assertIsNone(data.average_pace)

    def test_direct_diagnostics(self):
        data = Snapshot.from_state(SimpleNamespace(
            min_speed_kmh=1.0, max_speed_kmh=12.0, imperial=False, workout_state="standby"))
        self.assertEqual((data.min_speed, data.max_speed, data.unit_system, data.fault), (1, 12, "metric", "none"))
        self.assertEqual(Snapshot.from_state(SimpleNamespace(imperial=True)).unit_system, "imperial")
        self.assertIsNone(Snapshot().fault)
        self.assertIsNone(Snapshot(status="unknown (9)").fault)
        self.assertEqual(Snapshot(status="fault_safety_key_removed").fault, "safety_key_removed")


class TrackerTests(unittest.TestCase):
    def setUp(self):
        self.tracker = session.WorkoutTracker()

    def observe(self, data, now=NOW):
        return self.tracker.observe(data, now)

    def test_cadence_uses_elapsed_counter_and_ignores_duplicates(self):
        self.assertIsNone(self.observe(sample(10, 15)).current_cadence)
        self.assertIsNone(self.observe(sample(10, 15)).current_cadence)
        self.assertEqual(self.observe(sample(15, 25)).current_cadence, 120)
        self.assertEqual(self.observe(sample(15, 26)).current_cadence, 132)
        self.assertEqual(self.observe(sample(20, 35)).current_cadence, 120)
        self.assertIsNone(self.observe(sample(40, 55)).current_cadence)
        self.assertIsNone(self.observe(sample(42, 60, status="paused")).current_cadence)
        self.assertIsNone(self.observe(sample(43, 61)).current_cadence)

    def test_peak_and_last_workout_survive_reset_and_disconnect(self):
        self.assertEqual(self.observe(sample(speed=6)).peak_speed, 6)
        self.assertEqual(self.observe(sample(duration=70, speed=2)).peak_speed, 6)
        self.assertEqual(self.observe(sample(duration=75, speed=0, status="summary")).peak_speed, 6)
        last = self.tracker.last_workout
        self.assertEqual(last.duration, 75)
        self.assertEqual(last.peak_speed, 6)
        self.assertEqual(last.completed_at, NOW)
        self.observe(sample(duration=75, speed=0, status="summary"), NOW + timedelta(seconds=3))
        self.assertEqual(self.tracker.last_workout, last)
        self.assertIsNone(self.observe(sample(0, 0, 0, 0, "standby", 0)).peak_speed)
        self.assertIsNone(self.observe(None))
        self.assertEqual(self.tracker.last_workout, last)
        self.assertEqual(self.observe(sample(speed=1.5)).peak_speed, 1.5)

    def test_final_summary_counters_can_arrive_after_status(self):
        self.observe(sample(60, 100, 80, 5))
        self.observe(sample(60, 100, 80, 0, "summary"))
        self.observe(sample(62, 104, 85, 0, "summary"), NOW + timedelta(seconds=2))
        self.assertEqual(self.tracker.last_workout.steps, 104)
        self.assertEqual(self.tracker.last_workout.completed_at, NOW)
        self.observe(sample(0, 0, 0, 0, "summary", 0))
        self.assertEqual(self.tracker.last_workout.steps, 104)

    def test_standby_without_summary_preserves_prior_sample(self):
        self.observe(sample())
        self.observe(sample(0, 0, 0, 0, "standby", 0))
        self.assertEqual(self.tracker.last_workout.distance, 80)

    def test_disconnect_fault_or_initial_summary_does_not_invent_completion(self):
        self.observe(sample(status="summary"))
        self.assertIsNone(self.tracker.last_workout)
        self.observe(sample())
        self.observe(None)
        self.observe(sample(0, 0, 0, 0, "standby", 0))
        self.assertIsNone(self.tracker.last_workout)
        self.observe(sample())
        self.observe(sample(status="fault_safety_key_removed"))
        self.observe(sample(0, 0, 0, 0, "standby", 0))
        self.assertIsNone(self.tracker.last_workout)

    def test_serialization_and_restore(self):
        self.observe(sample())
        self.observe(sample(status="summary"))
        last = self.tracker.last_workout
        restored = session.WorkoutSummary.from_dict(last.as_dict())
        self.assertEqual(last, restored)
        tracker = session.WorkoutTracker(restored)
        tracker.observe(None, NOW)
        self.assertEqual(tracker.last_workout, last)
        self.assertIsNone(session.WorkoutSummary.from_dict({}))
        self.assertIsNone(session.WorkoutSummary.from_dict(None))

    def test_counter_reset_clears_peak_and_cadence(self):
        self.observe(sample(speed=9))
        reset = self.observe(sample(duration=1, steps=2, distance=1, speed=1))
        self.assertEqual(reset.peak_speed, 1)
        self.assertIsNone(reset.current_cadence)
