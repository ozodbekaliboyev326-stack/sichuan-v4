import serial
import serial.tools.list_ports
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from protocol.status_request import STATUS_REQUEST
from protocol.checksum import verify_checksum
from communication.traffic_log import log_traffic, log_process

from config import (
    SERIAL_PORT,
    BAUDRATE,
    DATA_BITS,
    PARITY,
    STOP_BITS,
    TIME_OUT
)


def check_device_port(target_port):
    ports = serial.tools.list_ports.comports()

    for port in ports:
        if port.device == target_port:
            print(f"{target_port} port topildi!")
            print(f"Qurilma: {port.description}")
            print(f"HWID: {port.hwid}")
            return True

    print(f"{target_port} port topilmadi.")
    return False


def open_connection():
    try:
        connection = serial.Serial(
            port=SERIAL_PORT,
            baudrate=BAUDRATE,
            bytesize=DATA_BITS,
            parity=PARITY,
            stopbits=STOP_BITS,
            timeout=TIME_OUT,
            rtscts=False,
            dsrdtr=False
        )
        connection.dtr = False
        connection.rts = False
        connection.reset_input_buffer()
        connection.reset_output_buffer()

        print(f"{SERIAL_PORT} portiga ulanish ochildi.")
        return connection

    except serial.SerialException as error:
        print(f"Ulanishda xatolik: {error}")
        return None


def close_connection(connection):
    if connection and connection.is_open:
        connection.close()
        print("Serial aloqa yopildi.")

def is_connected(connection):
    if connection is None:
        return False

    return connection.is_open


def read_data(connection, size=31):
    if not is_connected(connection):
        print("Ulanish mavjud emas")
        return None

    try:
        data = bytearray()
        deadline = time.monotonic() + TIME_OUT

        while len(data) < size and time.monotonic() < deadline:
            chunk = connection.read(size - len(data))

            if not chunk:
                break

            data.extend(chunk)
            log_traffic(
                "DEVICE_RX",
                chunk,
                port=getattr(connection, "port", None),
                received_length=len(data),
                expected_length=size,
            )

        if len(data) != size:
            print(f"Javob to'liq o'qilmadi: {len(data)}/{size} bayt")
            return None

        return bytes(data)

    except serial.SerialException as error:
        print(f"Malumot o'qishda xatolik: {error}")
        return None

def request_status(connection):
    if not is_connected(connection):
        print("Ulanish mavjud emas!")
        return False

    try:
        print("Yuborilayotgan HEX:", STATUS_REQUEST.hex(" ").upper())
        sent = connection.write(STATUS_REQUEST)
        connection.flush()
        log_traffic(
            "COMPUTER_TX",
            STATUS_REQUEST[:sent],
            port=getattr(connection, "port", None),
        )
        log_process("STATUS_REQUEST_SENT", "COMPUTER", STATUS_REQUEST[:sent])

        if sent == len(STATUS_REQUEST):
            print("Status so'rovi yuborildi.")
            return True

        print("So'rov to'liq yuborilmadi.")
        return False

    except serial.SerialException as error:
        print(f"So'rov yuborishda xatolik: {error}")
        return False

def read_status_frame(connection):
    deadline = time.monotonic() + TIME_OUT

    while time.monotonic() < deadline:
        start = connection.read(1)

        if not start:
            continue

        if start[0] != 0xEB:
            continue

        remaining = bytearray(start)

        while len(remaining) < 31 and time.monotonic() < deadline:
            chunk = connection.read(31 - len(remaining))
            if not chunk:
                break
            remaining.extend(chunk)

        frame = bytes(remaining)

        if len(frame) != 31:
            print(f"Javob to'liq o'qilmadi: {len(frame)}/31 bayt")
            return None

        if frame[-1] != 0xED:
            print("Javob oxiri noto'g'ri (ED kutilgandi).")
            return None

        if not verify_checksum(frame):
            print("Javob checksum'i noto'g'ri.")
            return None

        log_traffic(
            "DEVICE_RX_COMPLETE",
            frame,
            port=getattr(connection, "port", None),
        )
        return frame

    print("Status javobi uchun javob bayti olinmadi.")
    return None


def receive_status(connection, retries=3, retry_delay=0.5):
    for attempt in range(retries):
        time.sleep(retry_delay)

        if hasattr(connection, "reset_input_buffer"):
            connection.reset_input_buffer()
        response = read_status_frame(connection)

        if response is not None and len(response) == 31:
            print("Simulyatordan javob olindi.")
            log_process("STATUS_RESPONSE_RECEIVED", "DEVICE", response)
            return response

        if attempt + 1 < retries:
            print(f"Javob kutish: urinish {attempt + 2}/{retries}")

    print("Javob 31 baytda olinmadi.")
    return None


def send_command(connection, packet, expected_size=None):
    if not is_connected(connection):
        print("Ulanish mavjud emas!")
        return None

    try:
        sent = connection.write(packet)
        connection.flush()
        log_traffic(
            "COMPUTER_TX",
            packet[:sent],
            port=getattr(connection, "port", None),
        )
        log_process("COMMAND_SENT", "COMPUTER", packet[:sent])

        if sent != len(packet):
            print("Buyruq to'liq yuborilmadi.")
            return None

        print("Yuborildi:", packet.hex(" ").upper())

        if expected_size is None:
            return b""

        response = read_data(connection, expected_size)

        if response is not None:
            print("Javob:", response.hex(" ").upper())

        return response

    except serial.SerialException as error:
        print(f"Buyruq yuborishda xatolik: {error}")
        return None


if __name__ == "__main__":
    check_device_port(SERIAL_PORT)