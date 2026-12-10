"""Read-only CITYSPORTS EFC connection probe for a desktop BLE adapter."""

import argparse
import asyncio
import sys
from datetime import datetime
from functools import reduce
from operator import xor

SERVICE = "ffeeddcc-bbaa-9988-7766-554433221100"
WRITE = "ffeeddcc-bbaa-9988-7766-554433221101"
NOTIFY = "ffeeddcc-bbaa-9988-7766-554433221102"
INFO_QUERY = bytes.fromhex("a1 05 00 a4")
FRAME_TYPES = {1: "status", 2: "workout counters", 4: "sport record", 5: "device info"}
FRAME_LENGTHS = {1: 9, 2: 12, 4: 16, 5: 12}
WORKOUT_STATES = {0: "idle", 1: "countdown", 2: "running", 3: "pausing", 4: "paused", 5: "summary", 6: "standby"}
FAULT_STATES = {
    17: "board_communication", 18: "surge", 20: "incline_line_disconnected",
    21: "overcurrent", 23: "safety_key_removed", 25: "console_communication",
}


def matches(name, uuids):
    return (name or "").upper().startswith("CITYSPORTS-LINKER") or SERVICE in {
        str(uuid).lower() for uuid in uuids
    }


def frame_kind(data):
    """Classify a complete EFC notification and validate its framing."""
    if len(data) < 4 or data[0] != 0x1A or len(data) != data[2] + 4:
        return "unexpected frame"
    if reduce(xor, data, 0) != 0:
        return "invalid checksum"
    if data[1] in FRAME_LENGTHS and data[2] != FRAME_LENGTHS[data[1]]:
        return "unexpected frame"
    return FRAME_TYPES.get(data[1], "unknown frame type")


def decode_frame(data, imperial=None):
    """Decode diagnostic values (not a replacement for the HA library).

    Wire layout: citysports-efc-ble 0.1.3 protocol reference.
    Counters are raw session readings, without rollover correction.
    """
    kind = frame_kind(data)
    payload = data[3:-1]
    if kind == "status":
        imperial = bool(payload[6] & 0x80)
        scale = 1.609344 if imperial else 1
        code = payload[6] & 0x1F
        return {
            "state": (f"fault_{FAULT_STATES[code]}" if code in FAULT_STATES
                      else WORKOUT_STATES.get(code, f"unknown ({code})")),
            "speed_kmh": round(payload[4] * scale / 10, 3),
            "min_speed_kmh": round(payload[1] * scale / 10, 3),
            "max_speed_kmh": round(payload[0] * scale / 10, 3),
            "incline_percent": payload[5],
            "imperial": imperial,
        }
    if kind == "workout counters":
        elapsed, distance, energy, steps = (
            int.from_bytes(payload[i:i+2], "big") for i in range(0, 8, 2)
        )
        return {
            "elapsed_s": elapsed,
            "distance_m": None if imperial is None else round(distance * (1.609344 if imperial else 1)),
            "energy_kcal": energy / 10,
            "steps": steps,
            "heart_rate_bpm": payload[8] or None,
        }
    return None


async def probe(args):
    from bleak import BleakClient, BleakScanner

    print(f"Scanning for CITYSPORTS-LINKER ({args.scan_seconds:g}s)...", flush=True)
    devices = await BleakScanner.discover(timeout=args.scan_seconds, return_adv=True)
    candidates = []
    for device, adv in devices.values():
        name = adv.local_name or device.name or ""
        if matches(name, adv.service_uuids):
            print(f"  Found {name or 'EFC device'} [{device.address}] RSSI={adv.rssi} dBm")
            if not args.address or device.address.upper() == args.address.upper():
                candidates.append(device)

    if not candidates:
        print("No matching treadmill found. Switch it on, disconnect the phone app, and retry.")
        return 2
    if args.scan_only:
        return 0
    if len(candidates) != 1:
        print("Multiple matching devices; select one with --address ADDRESS.")
        return 2

    device = candidates[0]
    disconnected = asyncio.Event()
    client = BleakClient(device, disconnected_callback=lambda _: disconnected.set(), pair=False)
    counts = {}
    last_output = {}
    imperial = None

    def on_notification(_char, data):
        nonlocal imperial
        kind = frame_kind(data)
        counts[kind] = counts.get(kind, 0) + 1
        timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        # Device-info frames include a hardware identifier; do not print their contents.
        payload = "[device identity omitted]" if len(data) > 1 and data[1] == 5 else data.hex(" ")
        decoded = decode_frame(data, imperial)
        if kind == "status":
            imperial = decoded["imperial"]
        if args.raw:
            output = payload
        elif decoded is not None:
            output = " | ".join(f"{key}={value if value is not None else 'unknown'}" for key, value in decoded.items())
        else:
            output = payload
        if args.raw or last_output.get(kind) != output:
            print(f"[{timestamp}] {kind}: {output}", flush=True)
            last_output[kind] = output

    subscribed = False
    try:
        print(f"Connecting to {device.address} (no pairing, no motor commands)...", flush=True)
        await asyncio.wait_for(client.connect(), timeout=40)
        print(f"Connected: {client.is_connected}")
        for service in client.services:
            print(f"Service {service.uuid}")
            for char in service.characteristics:
                print(f"  {char.uuid}: {', '.join(char.properties)}")
        service = client.services.get_service(SERVICE)
        if service is None or service.get_characteristic(NOTIFY) is None or service.get_characteristic(WRITE) is None:
            print("Connected, but the expected EFC service/characteristics are missing.")
            return 3

        await asyncio.wait_for(client.start_notify(NOTIFY, on_notification), timeout=15)
        subscribed = True
        print("Subscribed to EFC notifications. Sending device-info request only.", flush=True)
        loop = asyncio.get_running_loop()
        deadline = loop.time() + args.listen_seconds
        while client.is_connected and not disconnected.is_set() and loop.time() < deadline:
            await asyncio.wait_for(client.write_gatt_char(WRITE, INFO_QUERY, response=True), timeout=15)
            try:
                await asyncio.wait_for(disconnected.wait(), timeout=min(30, max(0, deadline - loop.time())))
            except asyncio.TimeoutError:
                pass
        if disconnected.is_set():
            print("Bluetooth connection dropped before the probe finished.")
        print(f"Notification summary: {counts or 'none'}")
        if counts.get("device info") and counts.get("status"):
            print("SUCCESS: EFC device-info and status frames received.")
            return 0
        print("BLE connected, but the EFC handshake was not fully observed.")
        return 4
    finally:
        try:
            if subscribed and client.is_connected:
                await asyncio.wait_for(client.stop_notify(NOTIFY), timeout=10)
        finally:
            if client.is_connected:
                await asyncio.wait_for(client.disconnect(), timeout=10)
            print("Probe finished; Bluetooth connection released.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scan-seconds", type=float, default=15)
    parser.add_argument("--listen-seconds", type=float, default=60)
    parser.add_argument("--scan-only", action="store_true", help="Discover only; do not connect")
    parser.add_argument("--raw", action="store_true", help="Print every raw frame, including duplicates")
    parser.add_argument("--address", help="Select a specific discovered EFC device address")
    args = parser.parse_args()
    if not 0 < args.scan_seconds <= 120 or not 0 < args.listen_seconds <= 600:
        parser.error("scan must be 0–120 seconds and listen 0–600 seconds (positive)")
    try:
        import bleak  # noqa: F401
    except ImportError:
        print("Missing Bleak. Install it with: python -m pip install bleak", file=sys.stderr)
        return 1
    try:
        return asyncio.run(probe(args))
    except KeyboardInterrupt:
        print("Probe interrupted.")
        return 130
    except Exception as exc:
        print(f"Bluetooth probe failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
