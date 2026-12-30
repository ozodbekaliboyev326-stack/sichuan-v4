from communication.serial_connection import (
    open_connection,
    close_connection,
    request_status,
    receive_status,
    send_command
)

from protocol.analyze_packet import analyze_packet
from protocol.device_data import extract_status_data
from protocol.device_commands import (
    start_fueling,
    stop_fueling,
    release_stop,
    release_block,
    validate_command,
)
import argparse
import time


def decode_status_packet(packet):
    if packet is not None:
        analyze_packet(packet.hex(" "))


def poll_status(connection):
    for attempt in range(3):
        connection.reset_input_buffer()
        if request_status(connection):
            response = receive_status(connection, retries=1, retry_delay=0.5)
            if response is not None:
                decode_status_packet(response)
                return response

        if attempt < 2:
            print(f"Status qayta so'ralmoqda: urinish {attempt + 2}/3")

        time.sleep(0.5)

    return None


def execute_command(connection, packet, response_size):
    if not validate_command(packet):
        print("Buyruq checksumi noto'g'ri.")
        return None

    if response_size is None:
        return send_command(connection, packet)

    return send_command(connection, packet, response_size)


def monitor_status(connection, interval):
    print("Nazorat boshlandi. To'xtatish uchun Ctrl+C.")

    try:
        while True:
            poll_status(connection)
            time.sleep(interval)
    except KeyboardInterrupt:
        print("\nNazorat to'xtatildi.")


def start_amount_cycle(connection, limit_som, interval, automatic_repeat):
    response = poll_status(connection)
    if response is None:
        print("Boshlang'ich holat olinmadi.")
        return

    try:
        status = extract_status_data(response)
    except ValueError as error:
        print(error)
        return

    price = status["price"]
    if price <= 0:
        print("Qurilmadan narx olinmadi.")
        return

    volume_hundredths = round(limit_som / price * 100)

    if volume_hundredths > 65535:
        print("Hisoblangan hajm buyruq chegarasidan ortiq.")
        return

    print(
        f"Joriy narx: {price} so'm; "
        f"{limit_som:,} so'm uchun hajm: {volume_hundredths / 100:.2f}"
    )

    execute_command(connection, start_fueling(1, volume_hundredths), 12)

    while True:
        time.sleep(interval)
        response = poll_status(connection)

        if response is None:
            continue

        try:
            status = extract_status_data(response)
        except ValueError:
            continue

        if status["status_code"] == 0x01:
            dispensed = status["total_amount"]
        else:
            dispensed = 0

        print(
            f"Quyildi: {dispensed:,} / {limit_som:,} so'm "
            f"| Holat: {status['status']}"
        )

        if dispensed >= limit_som:
            execute_command(connection, stop_fueling(), 12)
            print(f"{limit_som:,} so'm limitiga yetildi.")

            if not automatic_repeat:
                return

            print("Hisob 0 ga qaytarildi; yangi sikl boshlanmoqda.")
            response = poll_status(connection)

            if response is not None:
                try:
                    polled_price = extract_status_data(response)["price"]
                    if polled_price > 0:
                        price = polled_price
                except ValueError:
                    price = status["price"]

            if price <= 0:
                print("Yangi siklda narx olinmadi.")
                return

            volume_hundredths = round(limit_som / price * 100)
            execute_command(
                connection,
                start_fueling(1, volume_hundredths),
                12,
            )


def build_argument_parser():
    parser = argparse.ArgumentParser(description="Sichuan V4 qurilma boshqaruvi")
    parser.add_argument(
        "action",
        nargs="?",
        default="status",
        choices=[
            "status",
            "monitor",
            "fuel-full",
            "fuel-volume",
            "fuel-amount",
            "stop",
            "release-stop",
            "release-block",
            "fuel-cycle",
        ],
    )
    parser.add_argument("quantity", nargs="?", type=int)
    parser.add_argument("--interval", type=float, default=2.0)
    parser.add_argument(
            "--confirm",
            action="store_true",
            help="Real qurilmaga quyish buyruqlarini yuborish tasdig'i",
    )
    parser.add_argument(
            "--limit",
            type=int,
            default=1_000_000,
            help="Har bir avtomatik sikldagi summa",
    )
    parser.add_argument(
            "--once",
            action="store_true",
            help="Birinchi milliondan keyin siklni to'xtatish",
    )
    return parser


def main():
    args = build_argument_parser().parse_args()

    print("SICHUAN V4 — STATUS MONITOR")
    print("-" * 35)

    connection = open_connection()

    if connection is None:
        print("Ulanish amalga oshmadi.")
        return

    try:
        if args.action == "status":
            poll_status(connection)
        elif args.action == "monitor":
            monitor_status(connection, args.interval)
        elif args.action == "fuel-full":
            execute_command(connection, start_fueling(0), 12)
        elif args.action == "fuel-volume":
            if args.quantity is None:
                print("Hajmni son sifatida kiriting.")
                return
            execute_command(connection, start_fueling(1, args.quantity), 12)
        elif args.action == "fuel-amount":
            if args.quantity is None:
                print("Summani son sifatida kiriting.")
                return
            execute_command(connection, start_fueling(2, args.quantity), 12)
        elif args.action == "stop":
            execute_command(connection, stop_fueling(), 12)
        elif args.action == "release-stop":
            execute_command(connection, release_stop(), 41)
        elif args.action == "release-block":
            execute_command(connection, release_block(), None)
        elif args.action == "fuel-cycle":
            if not args.confirm:
                print("Avtomatik quyishni boshlash uchun --confirm qo'shing.")
                return
            start_amount_cycle(
                connection,
                args.limit,
                args.interval,
                not args.once,
            )

    finally:
        close_connection(connection)


if __name__ == "__main__":
    main()