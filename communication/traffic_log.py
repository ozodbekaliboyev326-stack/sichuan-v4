from datetime import datetime, timezone, timedelta
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOG_DIRECTORY = PROJECT_ROOT / "logs"
TRAFFIC_LOG_FILE = LOG_DIRECTORY / "serial_traffic.log"
TASHKENT_TZ = timezone(timedelta(hours=5), "Tashkent")


def format_timestamp():
    return datetime.now(TASHKENT_TZ).isoformat(timespec="milliseconds")


def format_hex(data):
    if not data:
        return ""
    return bytes(data).hex(" ").upper()


def log_traffic(direction, data, port=None, received_length=None, expected_length=None):
    timestamp = format_timestamp()
    data = bytes(data)
    port_text = f" port={port}" if port else ""

    if received_length is not None:
        length_text = f" length={received_length}/{expected_length}"
    else:
        length_text = f" length={len(data)}"

    record = (
        f"{timestamp}{port_text} {direction}{length_text} "
        f"HEX={format_hex(data)}"
    )
    print(record)

    LOG_DIRECTORY.mkdir(parents=True, exist_ok=True)
    with TRAFFIC_LOG_FILE.open("a", encoding="utf-8") as log_file:
        log_file.write(record + "\n")
