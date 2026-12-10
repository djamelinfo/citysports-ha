"""Dependency-free safety and lifecycle tests for opt-in controls."""
import asyncio
from time import monotonic
from types import SimpleNamespace
import unittest

from test_session import session


class Client:
    def __init__(self, _device=None, update=None, lost=None):
        self.state = SimpleNamespace(speed_kmh=0, workout_state="standby", imperial=False,
                                     min_speed_kmh=1.0, max_speed_kmh=12.0)
        self.update = update
        self.lost = lost
        self.ready = True
        self.calls = []
        self.ramp = None

    async def __aenter__(self):
        self.ready = True
        self.update("status")
        return self

    async def __aexit__(self, *exc):
        self.ready = False

    async def start(self):
        self.calls.append("start")

    async def stop(self):
        self.calls.append("stop")
        if self.ramp:
            self.ramp.set()

    async def set_speed(self, value):
        self.calls.append(("speed", value))
        if self.ramp:
            await self.ramp.wait()


class ControlTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.client = Client()
        self.runner = session.Session(lambda: None, None, lambda sample: None,
                                      enable_start=True, enable_stop=True, enable_speed=True)
        self.runner._client = self.client
        self.runner._status_at = monotonic()

    def running(self):
        self.client.state.workout_state = "running"
        self.client.state.speed_kmh = 2.0

    async def test_default_and_individual_opt_in(self):
        self.runner.enable_start = self.runner.enable_stop = self.runner.enable_speed = False
        self.assertFalse(self.runner.can_start)
        with self.assertRaises(session.ControlUnavailable):
            await self.runner.start()
        self.running()
        with self.assertRaises(session.ControlUnavailable):
            await self.runner.set_speed(2.5)
        with self.assertRaises(session.ControlUnavailable):
            await self.runner.stop()
        self.assertEqual(self.client.calls, [])
        self.runner.enable_stop = True
        await self.runner.stop()
        self.assertEqual(self.client.calls, ["stop"])

    async def test_start_requires_stationary_fresh_standby(self):
        self.assertTrue(self.runner.can_start)
        self.client.state.speed_kmh = 1.0
        self.assertFalse(self.runner.can_start)
        self.client.state.speed_kmh = 0
        self.runner._status_at = monotonic() - 6
        self.assertFalse(self.runner.can_start)
        self.runner._status_at = monotonic()
        await self.runner.start()
        with self.assertRaises(session.ControlUnavailable):
            await self.runner.start()
        self.assertEqual(self.client.calls, ["start"])

    async def test_no_start_from_active_paused_summary_fault_or_unknown(self):
        for state in ("running", "paused", "pausing", "countdown", "summary", None):
            self.client.state.workout_state = state
            with self.assertRaises(session.ControlUnavailable):
                await self.runner.start()
        self.client.state.workout_state = "standby"
        self.client.state.fault = "safety_key_removed"
        with self.assertRaises(session.ControlUnavailable):
            await self.runner.start()
        self.assertEqual(self.client.calls, [])

    async def test_speed_bounds_and_validation(self):
        self.running()
        self.assertEqual(self.runner.speed_bounds, (1.0, 3.0))
        for invalid in (0, 0.9, 3.1, 2.55, float("nan"), float("inf"), True, "2"):
            with self.subTest(invalid=invalid), self.assertRaises(session.ControlUnavailable):
                await self.runner.set_speed(invalid)
        await self.runner.set_speed(2.5)
        self.assertEqual(self.client.calls, [("speed", 2.5)])
        self.client.state.max_speed_kmh = 2.2
        self.assertEqual(self.runner.speed_bounds, (1.0, 2.2))
        with self.assertRaises(session.ControlUnavailable):
            await self.runner.set_speed(2.5)
        self.client.state.min_speed_kmh = None
        self.assertFalse(self.runner.can_set_speed)

    async def test_speed_disallowed_standby_stale_imperial_or_fault(self):
        self.assertFalse(self.runner.can_set_speed)
        self.running()
        self.runner._status_at = monotonic() - 6
        self.assertFalse(self.runner.can_set_speed)
        self.assertTrue(self.runner.can_stop)
        self.runner._status_at = monotonic()
        self.client.state.imperial = True
        self.assertFalse(self.runner.can_set_speed)
        self.client.state.imperial = False
        self.client.state.fault = "safety_key_removed"
        self.assertFalse(self.runner.can_set_speed)

    async def test_speed_buttons_step_from_latest_observed_speed(self):
        self.running()
        for observed, step, expected in ((2.0, 0.1, 2.1), (2.2, 0.1, 2.3), (2.7, -0.1, 2.6)):
            with self.subTest(observed=observed, step=step):
                self.client.state.speed_kmh = observed
                self.assertEqual(self.runner.speed_step_target(step), expected)
                await self.runner.adjust_speed(step)
                self.assertEqual(self.client.calls[-1], ("speed", expected))
        self.assertEqual(len(self.client.calls), 3)

    async def test_speed_buttons_require_a_full_step_within_limits(self):
        self.running()
        for observed, lower, upper in ((1.0, None, 1.1), (1.1, 1.0, 1.2),
                                       (2.9, 2.8, 3.0), (3.0, 2.9, None)):
            self.client.state.speed_kmh = observed
            self.assertEqual(self.runner.speed_step_target(-0.1), lower)
            self.assertEqual(self.runner.speed_step_target(0.1), upper)
            for step, target in ((-0.1, lower), (0.1, upper)):
                if target is None:
                    with self.assertRaises(session.ControlUnavailable):
                        await self.runner.adjust_speed(step)
        self.client.state.speed_kmh = 2.2
        self.client.state.max_speed_kmh = 2.2
        self.assertIsNone(self.runner.speed_step_target(0.1))
        self.client.state.speed_kmh = 1.8
        self.client.state.min_speed_kmh = 1.8
        self.assertIsNone(self.runner.speed_step_target(-0.1))
        self.assertEqual(self.client.calls, [])

    async def test_speed_buttons_recheck_state_on_press(self):
        self.running()
        self.assertEqual(self.runner.speed_step_target(0.1), 2.1)
        for state in ("standby", "idle", "countdown", "paused", "pausing", "summary", None):
            self.client.state.workout_state = state
            for step in (-0.1, 0.1):
                self.assertIsNone(self.runner.speed_step_target(step))
                with self.assertRaises(session.ControlUnavailable):
                    await self.runner.adjust_speed(step)
        self.running()
        for field, value in (("imperial", True), ("fault", "safety_key_removed"),
                             ("min_speed_kmh", None), ("max_speed_kmh", None)):
            original = getattr(self.client.state, field, None)
            setattr(self.client.state, field, value)
            for step in (-0.1, 0.1):
                self.assertIsNone(self.runner.speed_step_target(step))
                with self.assertRaises(session.ControlUnavailable):
                    await self.runner.adjust_speed(step)
            setattr(self.client.state, field, original)
        for field, value in (("enable_speed", False), ("_status_at", monotonic() - 6),
                             ("_stop_in_progress", True), ("_motion_in_progress", True)):
            original = getattr(self.runner, field)
            setattr(self.runner, field, value)
            for step in (-0.1, 0.1):
                self.assertIsNone(self.runner.speed_step_target(step))
                with self.assertRaises(session.ControlUnavailable):
                    await self.runner.adjust_speed(step)
            setattr(self.runner, field, original)
        self.client.ready = False
        for step in (-0.1, 0.1):
            self.assertIsNone(self.runner.speed_step_target(step))
            with self.assertRaises(session.ControlUnavailable):
                await self.runner.adjust_speed(step)
        self.assertEqual(self.client.calls, [])

    async def test_speed_buttons_reject_unknown_or_invalid_speed(self):
        self.running()
        for speed in (None, True, "2", 0, -1, float("nan"), float("inf"), 2.25):
            self.client.state.speed_kmh = speed
            for step in (-0.1, 0.1):
                with self.subTest(speed=speed, step=step):
                    self.assertIsNone(self.runner.speed_step_target(step))
                    with self.assertRaises(session.ControlUnavailable):
                        await self.runner.adjust_speed(step)
        self.running()
        for step in (0, -0.5, 0.5, 1, -1, None, "0.1", True):
            with self.assertRaises(session.ControlUnavailable):
                await self.runner.adjust_speed(step)
        self.assertEqual(self.client.calls, [])

    async def test_speed_button_presses_are_not_queued(self):
        self.running()
        self.client.ramp = asyncio.Event()
        ramp = asyncio.create_task(self.runner.adjust_speed(0.1))
        try:
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            for step in (-0.1, 0.1):
                self.assertIsNone(self.runner.speed_step_target(step))
                with self.assertRaises(session.ControlUnavailable):
                    await self.runner.adjust_speed(step)
        finally:
            self.client.ramp.set()
            await ramp
        self.assertEqual(self.client.calls, [("speed", 2.1)])

    async def test_stop_does_not_wait_for_speed_ramp(self):
        self.running()
        self.client.ramp = asyncio.Event()
        ramp = asyncio.create_task(self.runner.adjust_speed(0.1))
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        self.assertFalse(self.runner.can_set_speed)
        self.assertTrue(self.runner.can_stop)
        await self.runner.stop()
        with self.assertRaises(session.ControlUnavailable):
            await ramp
        self.assertEqual(self.client.calls, [("speed", 2.1), "stop"])

    async def test_stale_status_interrupts_pending_speed(self):
        self.running()
        self.client.ramp = asyncio.Event()
        ramp = asyncio.create_task(self.runner.adjust_speed(0.1))
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        self.runner._status_at = monotonic() - 6
        self.runner._status_expired()
        with self.assertRaises(session.ControlUnavailable):
            await ramp
        self.assertFalse(self.runner.can_set_speed)
        self.assertTrue(self.runner.can_stop)
        self.assertEqual(self.client.calls, [("speed", 2.1)])

    async def test_offline_and_failed_write_no_retry(self):
        self.running()
        self.client.ready = False
        self.assertFalse(self.runner.can_stop)
        self.client.ready = True
        async def fail():
            self.client.calls.append("stop")
            raise RuntimeError("write failure")
        self.client.stop = fail
        with self.assertRaises(RuntimeError):
            await self.runner.stop()
        self.assertEqual(self.client.calls, ["stop"])
        self.assertTrue(self.runner.can_stop)

    async def test_real_session_reconnect_never_replays_commands(self):
        clients = []
        connected = asyncio.Event()
        def make(*args):
            client = Client(*args)
            clients.append(client)
            connected.set()
            return client
        runner = session.Session(lambda: object(), make, lambda sample: None,
                                 retry_min=.005, retry_max=.01, enable_start=True,
                                 enable_stop=True, enable_speed=True, is_status_update=lambda u: u == "status")
        task = asyncio.create_task(runner.run())
        try:
            await asyncio.wait_for(connected.wait(), 1)
            connected.clear()
            self.assertTrue(runner.can_start)
            self.assertEqual(clients[0].calls, [])
            runner._status_at = monotonic() - 6
            clients[0].update("counters")
            self.assertFalse(runner.can_start)
            clients[0].update("status")
            self.assertTrue(runner.can_start)
            await runner.start()
            clients[0].lost(RuntimeError("lost"))
            self.assertFalse(runner.can_start)
            self.assertFalse(runner.can_stop)
            await asyncio.wait_for(connected.wait(), 1)
            self.assertGreaterEqual(len(clients), 2)
            self.assertEqual(clients[-1].calls, [])
            clients[0].lost(RuntimeError("stale"))
            self.assertTrue(runner.can_start)
        finally:
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        self.assertFalse(runner.can_start)
        self.assertFalse(runner.can_set_speed)
        self.assertFalse(runner.can_stop)
