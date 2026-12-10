"""Offline checks for the desktop probe; no Bluetooth adapter required."""

import unittest
from functools import reduce
from operator import xor

from scripts.probe_citysports import INFO_QUERY, SERVICE, decode_frame, frame_kind, matches

# Real, non-identifying packets captured from the user's WP9 in standby.
CAPTURED_STATUS = bytes.fromhex("1a 01 09 78 0a 00 00 00 00 06 00 00 66")
CAPTURED_COUNTERS = bytes.fromhex("1a 02 0c 00 00 00 00 00 00 00 00 00 00 00 00 14")

# Reconstructed from the final decoded sample of the third physical test;
# this is not a raw capture (the probe was in decoded-output mode).
_WALKING_COUNTERS = bytes.fromhex("1a 02 0c 00 a1 00 75 00 26 00 ea 00 00 00 00")
WALKING_COUNTERS = _WALKING_COUNTERS + bytes([reduce(xor, _WALKING_COUNTERS, 0)])


class ProbeTests(unittest.TestCase):
    def test_device_matching(self):
        self.assertTrue(matches("CITYSPORTS-Linker", []))
        self.assertTrue(matches(None, [SERVICE.upper()]))
        self.assertFalse(matches("CITYSPORTS-Audio", []))

    def test_info_query(self):
        self.assertEqual(INFO_QUERY, bytes.fromhex("a1 05 00 a4"))
        self.assertEqual(reduce(xor, INFO_QUERY, 0), 0)

    def test_frame_validation(self):
        frame = bytes([0x1A, 1, 9] + [0] * 9)
        frame += bytes([reduce(xor, frame, 0)])
        self.assertEqual(frame_kind(frame), "status")
        self.assertEqual(frame_kind(frame[:-1]), "unexpected frame")
        self.assertEqual(frame_kind(frame[:-1] + bytes([0])), "invalid checksum")

    def test_captured_standby(self):
        state = decode_frame(CAPTURED_STATUS)
        self.assertEqual(state, {
            "state": "standby", "speed_kmh": 0.0,
            "min_speed_kmh": 1.0, "max_speed_kmh": 12.0,
            "incline_percent": 0, "imperial": False,
        })
        self.assertEqual(decode_frame(CAPTURED_COUNTERS, state["imperial"]), {
            "elapsed_s": 0, "distance_m": 0, "energy_kcal": 0.0,
            "steps": 0, "heart_rate_bpm": None,
        })
        self.assertIsNone(decode_frame(CAPTURED_COUNTERS)["distance_m"])

    def test_synthetic_nonzero_counters(self):
        frame = bytes.fromhex("1a 02 0c 00 78 00 7d 00 70 01 00 00 00 00 00")
        frame += bytes([reduce(xor, frame, 0)])
        self.assertEqual(decode_frame(frame, False), {
            "elapsed_s": 120, "distance_m": 125, "energy_kcal": 11.2,
            "steps": 256, "heart_rate_bpm": None,
        })
        self.assertEqual(decode_frame(frame, True)["distance_m"], 201)

    def test_running_and_safety_key_status(self):
        # Reconstruct status frames from the second physical test's decoded log.
        for code, speed, expected in (
            (2, 120, "running"), (23, 0, "fault_safety_key_removed"),
        ):
            with self.subTest(code=code):
                frame = bytearray(CAPTURED_STATUS[:-1])
                frame[7], frame[9] = speed, code
                frame.append(reduce(xor, frame, 0))
                state = decode_frame(frame)
                self.assertEqual(state["state"], expected)
                self.assertEqual(state["speed_kmh"], speed / 10)

    def test_walking_session_counters(self):
        self.assertEqual(decode_frame(WALKING_COUNTERS, False), {
            "elapsed_s": 161, "distance_m": 117, "energy_kcal": 3.8,
            "steps": 234, "heart_rate_bpm": None,
        })
