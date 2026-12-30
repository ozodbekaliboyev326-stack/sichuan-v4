import serial
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config import (
    SERIAL_PORT,
    BAUDRATE,
    DATA_BITS,
    PARITY,
    STOP_BITS,
    TIME_OUT
)

def show_serial_settings():
    print("Sichuan V4 — Serial aloqa sozlamalari")
    print("-" * 40)

    print(f"PySerial versiyasi: {serial.VERSION}")
    print(f"COM port: {SERIAL_PORT}")
    print(f"Baudrate: {BAUDRATE}")
    print(f"Data bits: {DATA_BITS}")
    print(f"Parity: {PARITY}")
    print(f"Stop bits: {STOP_BITS}")
    print(f"Timeout: {TIME_OUT}")

if __name__ == "__main__":
    show_serial_settings()