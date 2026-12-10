"""Dependency-free tests for persistent completed-workout statistics."""
from datetime import date, datetime, timedelta, timezone
from dataclasses import replace
import json
import unittest

from test_session import load, session

statistics = load("workout_statistics")
Totals = statistics.Totals
WorkoutStatistics = statistics.WorkoutStatistics
NOW = datetime(2026, 12, 31, 12, tzinfo=timezone.utc)
DAY = NOW.date()


def summary(now=NOW, distance=100, duration=120, steps=200, calories=5.1):
    return session.WorkoutSummary.from_snapshot(
        session.Snapshot(0, distance, duration, steps, calories, "summary"), now,
    )


class StatisticsTests(unittest.TestCase):
    def setUp(self):
        self.stats = WorkoutStatistics()
        self.stats.refresh(DAY)

    def record(self, sample):
        return self.stats.record(sample, sample.completed_at.date(), sample.completed_at.date())

    def test_empty_and_multiple_workouts(self):
        for period in ("daily", "weekly", "monthly", "total"):
            self.assertEqual(self.stats.get(period), Totals())
        self.assertTrue(self.record(summary()))
        self.assertTrue(self.record(summary(NOW + timedelta(hours=1))))
        expected = Totals(200, 240, 400, 102, 2)
        for period in ("daily", "weekly", "monthly", "total"):
            self.assertEqual(self.stats.get(period), expected)
        self.assertEqual(self.stats.total.calories, 10.2)

    def test_duplicate_late_and_decreasing_counters(self):
        first = summary()
        self.assertTrue(self.record(first))
        self.assertFalse(self.record(first))
        revised = replace(first, distance=110, steps=205, duration=125, calories=5.4)
        self.assertTrue(self.record(revised))
        self.assertFalse(self.record(revised))
        self.assertFalse(self.record(replace(revised, steps=190, distance=90)))
        self.assertEqual(self.stats.total, Totals(110, 125, 205, 54, 1))

    def test_calendar_boundaries_and_offline_refresh(self):
        self.record(summary())  # Thursday, December 31
        friday = DAY + timedelta(days=1)
        self.assertTrue(self.stats.refresh(friday))
        self.assertFalse(self.stats.refresh(friday))
        self.assertEqual(self.stats.get("daily"), Totals())
        self.assertEqual(self.stats.get("monthly"), Totals())
        self.assertEqual(self.stats.get("weekly").workouts, 1)
        self.record(summary(NOW + timedelta(days=1)))
        self.assertEqual(self.stats.get("weekly").workouts, 2)
        monday = friday + timedelta(days=3)
        self.stats.refresh(monday)
        self.assertEqual(self.stats.get("weekly"), Totals())
        self.assertEqual(self.stats.get("monthly").workouts, 1)
        self.assertEqual(self.stats.total.workouts, 2)

    def test_late_summary_keeps_original_local_day(self):
        first = summary()
        self.record(first)
        tomorrow = DAY + timedelta(days=1)
        self.stats.refresh(tomorrow)
        self.assertTrue(self.stats.record(replace(first, steps=210), tomorrow, tomorrow))
        self.assertEqual(self.stats.get("daily"), Totals())
        self.assertEqual(self.stats.get("monthly"), Totals())
        self.assertEqual(self.stats.get("weekly").steps, 210)
        self.assertEqual(self.stats.total.workouts, 1)

    def test_restore_and_late_revision(self):
        first = summary()
        self.record(first)
        restored = WorkoutStatistics.from_dict(json.loads(json.dumps(self.stats.as_dict())))
        restored.refresh(DAY)
        self.assertEqual(restored.total, self.stats.total)
        self.assertEqual(restored.get("daily"), self.stats.total)
        self.assertFalse(restored.record(first, DAY, DAY))
        self.assertTrue(restored.record(replace(first, steps=215), DAY, DAY))
        self.assertEqual(restored.total, Totals(100, 120, 215, 51, 1))

    def test_partial_summary_and_zero_duration(self):
        self.assertFalse(self.record(summary(duration=0)))
        self.assertFalse(self.record(summary(duration=None)))
        self.assertTrue(self.record(summary(distance=None, steps=None, calories=None)))
        self.assertEqual(self.stats.total, Totals(0, 120, 0, 0, 1))
        self.assertTrue(self.record(summary()))
        self.assertEqual(self.stats.total, Totals(100, 120, 200, 51, 1))

    def test_local_day_can_differ_from_utc_day(self):
        local_day = DAY + timedelta(days=1)
        self.stats.record(summary(), local_day, local_day)
        self.assertEqual(self.stats.get("daily").workouts, 1)
        self.assertIn(local_day, self.stats.days)
        self.assertNotIn(DAY, self.stats.days)

    def test_no_completion_on_disconnect_or_fault_or_initial_summary(self):
        tracker = session.WorkoutTracker(summary(NOW - timedelta(days=1)))
        running = session.Snapshot(3, 100, 120, 200, 5.1, "running")
        for index, sample in enumerate((replace(running, status="summary"), running, None,
                                        replace(running, status="standby"), running,
                                        replace(running, status="fault_safety_key_removed"),
                                        replace(running, status="standby"))):
            before = tracker.last_workout
            tracker.observe(sample, NOW + timedelta(seconds=index))
            if tracker.last_workout != before:
                self.record(tracker.last_workout)
        self.assertEqual(self.stats.total, Totals())

    def test_empty_storage_round_trip_and_invalid_storage(self):
        self.assertEqual(WorkoutStatistics.from_dict(self.stats.as_dict()).total, Totals())
        self.record(summary())
        invalid = self.stats.as_dict()
        del invalid["days"][DAY.isoformat()]["steps"]
        with self.assertRaises(ValueError):
            WorkoutStatistics.from_dict(invalid)
