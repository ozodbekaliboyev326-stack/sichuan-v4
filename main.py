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
from communication.traffic_log import log_process
import argparse
import time


class FuelingSessionTracker:
    def __init__(self):
        self.active = False
        self.current_volume = 0.0
        self.current_amount = 0
        self.last_volume = 0.0
        self.last_amount = 0

    def update(self, packet):
        status = extract_status_data(packet)
        status_code = status["status_code"]

        if status_code == 0x01:
            self.active = True
            self.current_volume = max(
                self.current_volume,
                status["total_volume"],
            )
            self.current_amount = max(
                self.current_amount,
                status["total_amount"],
            )
        elif self.active:
            self.last_volume = self.current_volume
            self.last_amount = self.current_amount
            self.active = False
            self.current_volume = 0.0
            self.current_amount = 0

        return status


def decode_status_packet(packet, tracker=None):
    if packet is not None:
        analyze_packet(packet.hex(" "))
        try:
            status = tracker.update(packet) if tracker else extract_status_data(packet)
            if status["status_code"] == 0x01:
                print(
                    "Simulyator "
                    f"| Quyilgan gaz: {status['total_volume']:.2f} "
                    f"| Quyilgan summa: {status['total_amount']:,} so'm"
                )
                details = (
                    f"quyilgan_hajm={status['total_volume']:.2f} "
                    f"quyilgan_summa={status['total_amount']}"
                )
            else:
                print(
                    "Simulyator "
                    f"| Oxirgi operatsiya hajmi: "
                    f"{tracker.last_volume if tracker else status['cumulative_volume']:.2f} "
                    f"| Oxirgi operatsiya summasi: "
                    f"{tracker.last_amount if tracker else status['cumulative_amount']:,} so'm"
                )
                details = (
                    f"oxirgi_hajm={tracker.last_volume if tracker else status['cumulative_volume']:.2f} "
                    f"oxirgi_summa={tracker.last_amount if tracker else status['cumulative_amount']}"
                )

            log_process("STATUS_EXCHANGE", "DEVICE", packet, details)
        except ValueError:
            pass


def poll_status(connection, tracker=None):
    for attempt in range(3):
        connection.reset_input_buffer()
        if request_status(connection):
            response = receive_status(connection, retries=1, retry_delay=0.5)
            if response is not None:
                decode_status_packet(response, tracker)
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
    previous_status_code = None
    fueling_session = None
    tracker = FuelingSessionTracker()

    try:
        while True:
            response = poll_status(connection, tracker)

            if response is not None:
                try:
                    status = extract_status_data(response)
                    status_code = status["status_code"]

                    if status_code == 0x01 and previous_status_code != 0x01:
                        fueling_session = {
                            "volume": status["total_volume"],
                            "amount": status["total_amount"],
                        }
                        print(
                            "Gaz quyish boshlandi "
                            f"| Hozirgi summa: {status['total_amount']:,} so'm "
                            f"| Hajm: {status['total_volume']:.2f}"
                        )
                        log_process(
                            "GAZ_QUYISH_BOSHLANDI",
                            "DEVICE",
                            response,
                            f"quyilgan_summa={status['total_amount']} "
                            f"quyilgan_hajm={status['total_volume']:.2f}",
                        )

                    elif status_code != 0x01 and previous_status_code == 0x01:
                        dispensed_volume = 0.0
                        dispensed_amount = 0

                        if fueling_session is not None:
                            dispensed_volume = fueling_session["volume"]
                            dispensed_amount = fueling_session["amount"]

                        print(
                            "Gaz quyish tugatildi "
                            f"| Umumiy summa: {status['cumulative_amount']:,} so'm "
                            f"| Quyilgan gaz hajmi: {dispensed_volume:.2f}"
                        )
                        log_process(
                            "GAZ_QUYISH_TUGATILDI",
                            "DEVICE",
                            response,
                            f"umumiy_summa={status['cumulative_amount']} "
                            f"quyilgan_hajm={dispensed_volume:.2f} "
                            f"quyilgan_summa={dispensed_amount}",
                        )
                        fueling_session = None

                    previous_status_code = status_code
                except ValueError:
                    pass

            time.sleep(interval)
    except KeyboardInterrupt:
        print("\nNazorat to'xtatildi.")


def start_amount_cycle(connection, limit_som, interval, automatic_repeat):
    tracker = FuelingSessionTracker()
    response = poll_status(connection, tracker)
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
    previous_status_code = status["status_code"]
    fueling_session = None
    fueling_session_started = False
    dispensed = 0

    while True:
        time.sleep(interval)
        response = poll_status(connection, tracker)

        if response is None:
            continue

        try:
            status = extract_status_data(response)
        except ValueError:
            continue

        if status["status_code"] == 0x01:
            fueling_session = {
                "volume": status["total_volume"],
                "amount": status["total_amount"],
            }
            if not fueling_session_started:
                print(
                    "Gaz quyish boshlandi "
                    f"| Hozirgi summa: {status['total_amount']:,} so'm "
                    f"| Hajm: {status['total_volume']:.2f}"
                )
                log_process(
                    "GAZ_QUYISH_BOSHLANDI",
                    "DEVICE",
                    response,
                    f"quyilgan_summa={status['total_amount']} "
                    f"quyilgan_hajm={status['total_volume']:.2f}",
                )
                fueling_session_started = True

        elif previous_status_code == 0x01 and fueling_session is not None:
            dispensed_volume = fueling_session["volume"]
            dispensed_amount = fueling_session["amount"]
            print(
                "Gaz quyish tugatildi "
                f"| Umumiy summa: {status['cumulative_amount']:,} so'm "
                f"| Quyilgan gaz hajmi: {dispensed_volume:.2f}"
            )
            log_process(
                "GAZ_QUYISH_TUGATILDI",
                "DEVICE",
                response,
                f"umumiy_summa={status['cumulative_amount']} "
                f"quyilgan_hajm={dispensed_volume:.2f} "
                f"quyilgan_summa={dispensed_amount}",
            )
            fueling_session = None
            fueling_session_started = False

        previous_status_code = status["status_code"]

        if status["status_code"] == 0x01:
            dispensed = status["total_amount"]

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
            response = poll_status(connection, tracker)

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