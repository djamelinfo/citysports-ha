"""Dependency-free tests for matching, telemetry and session lifecycle."""
import asyncio
import importlib.util
import json
import pathlib
import sys
import unittest
from enum import Enum
from fnmatch import fnmatchcase
from types import SimpleNamespace

ROOT = pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "citysports"

def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

const = load("const")
session = load("session")

class Workout(Enum):
    RUNNING = 2

class Fault(Enum):
    SAFETY_KEY_REMOVED = 23

class TelemetryTests(unittest.TestCase):
    def test_manifest_supports_observed_advertised_name(self):
        manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
        self.assertIn("bluetooth_adapters", manifest["dependencies"])
        self.assertTrue(any(
            matcher.get("connectable", True) and fnmatchcase("CITYSPORTS-Linker", matcher.get("local_name", ""))
            for matcher in manifest["bluetooth"]
        ))

    def test_device_matching(self):
        self.assertTrue(const.matches_device("CITYSPORTS-Linker", []))
        self.assertTrue(const.matches_device(None, [const.SERVICE_UUID.upper()]))
        self.assertFalse(const.matches_device("CITYSPORTS-Audio", []))

    def test_normalization(self):
        sample = session.Snapshot.from_state(SimpleNamespace(
            speed_kmh=4.2, distance_m=125, elapsed_seconds=120,
            steps=200, energy_kcal=11.2, workout_state=Workout.RUNNING))
        self.assertEqual(sample, session.Snapshot(4.2, 125, 120, 200, 11.2, "running"))

    def test_unknown_not_zero(self):
        self.assertEqual(session.Snapshot.from_state(object()), session.Snapshot())
        self.assertEqual(session.Snapshot.from_state(SimpleNamespace(speed_kmh=0)).speed, 0)

    def test_safety_key_removed_status(self):
        sample = session.Snapshot.from_state(SimpleNamespace(
            speed_kmh=0, workout_state=None, fault=Fault.SAFETY_KEY_REMOVED,
        ))
        self.assertEqual(sample.status, "fault_safety_key_removed")
        self.assertEqual(sample.speed, 0)

class FakeClient:
    def __init__(self, update, lost):
        self.update = update
        self.lost = lost
        self.state = SimpleNamespace(speed_kmh=0)
        self.closed = False

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        self.closed = True

class LifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def test_updates_disconnect_reconnect_and_cancel(self):
        clients, events = [], []
        def make_client(_device, update, lost):
            client = FakeClient(update, lost)
            clients.append(client)
            return client

        runner = session.Session(lambda: object(), make_client, events.append,
                                 retry_min=.005, retry_max=.01)
        task = asyncio.create_task(runner.run())
        try:
            await asyncio.sleep(.01)
            self.assertEqual(events[-1].speed, 0)
            clients[0].state.speed_kmh = 3.5
            clients[0].update(None)
            self.assertEqual(events[-1].speed, 3.5)
            clients[0].lost(RuntimeError("link lost"))
            self.assertIsNone(events[-1])
            await asyncio.sleep(.03)
            self.assertTrue(clients[0].closed)
            self.assertGreaterEqual(len(clients), 2)
            self.assertEqual(events[-1].speed, 0)
            clients[0].lost(RuntimeError('stale callback'))
            self.assertEqual(events[-1].speed, 0)
        finally:
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        self.assertTrue(clients[-1].closed)
        self.assertIsNone(events[-1])

    async def test_no_adapter_does_not_connect(self):
        events = []
        def make_client(*args):
            self.fail("Unexpected connection")
        runner = session.Session(lambda: None, make_client, events.append,
                                 retry_min=.005, retry_max=.01)
        task = asyncio.create_task(runner.run())
        await asyncio.sleep(.015)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertTrue(events)
        self.assertTrue(all(event is None for event in events))

if __name__ == "__main__":
    unittest.main()
