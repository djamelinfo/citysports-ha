"""Constants for CITYSPORTS EFC."""
DOMAIN = "citysports"
SERVICE_UUID = "ffeeddcc-bbaa-9988-7766-554433221100"


def matches_device(name, service_uuids):
    """Match the EFC service or the known workout device name, not audio."""
    return SERVICE_UUID in {str(uuid).lower() for uuid in service_uuids} or (
        (name or "").upper().startswith("CITYSPORTS-LINKER")
    )
