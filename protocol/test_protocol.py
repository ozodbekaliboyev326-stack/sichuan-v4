import unittest
import sys
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from protocol.hex_parser import parse_hex_packet
from protocol.checksum import verify_checksum
from protocol.device_data import decode_status
from communication.serial_connection import read_data, receive_status
from protocol.device_commands import (
    start_fueling,
    stop_fueling,
    release_stop,
    release_block,
    validate_command,
)
from protocol.device_data import extract_status_data
from main import FuelingSessionTracker
from communication.traffic_log import (
    classify_packet,
    format_hex,
    format_timestamp,
)


class TestProtocol(unittest.TestCase):

    def setUp(self):
        self.sample = (
            "EB 05 02 0E 00 00 01 00 6D F2 85 "
            "00 2B 17 3B 0F 6E 1A F4 00 00 00 "
            "00 00 00 00 00 00 2E 1B ED"
        )

    def test_packet_length(self):
        packet = parse_hex_packet(self.sample)
        self.assertEqual(len(packet), 31)


    def test_checksum(self):
        packet = parse_hex_packet(self.sample)
        self.assertTrue(verify_checksum(packet))

    def test_packet_header(self):
        packet = parse_hex_packet(self.sample)
        self.assertEqual(packet[0], 0xEB)
        self.assertEqual(packet[-1], 0xED)

    def test_invalid_checksum(self):
        packet = parse_hex_packet(self.sample)
        packet = packet[:-2] + bytes([packet[-2] ^ 0x01]) + packet[-1:]
        self.assertFalse(verify_checksum(packet))

    def test_invalid_length(self):
        packet = parse_hex_packet(self.sample)
        packet = packet[:-1]

        with self.assertRaises(ValueError):
            decode_status(packet)

    def test_split_serial_response_is_read_completely(self):
        packet = bytes.fromhex(self.sample)
        chunks = [packet[:10], packet[10:25], packet[25:]]

        class FakeConnection:
            is_open = True

            def read(self, size):
                if not chunks:
                    return b""
                chunk = chunks.pop(0)
                return chunk[:size]

        self.assertEqual(read_data(FakeConnection(), 31), packet)

    def test_status_response_retries_after_empty_read(self):
        packet = bytes.fromhex(
            "EB 05 02 0E 00 00 01 00 6D F2 85 "
            "00 2B 17 3B 0F 6E 1A F4 00 00 00 "
            "00 00 00 00 00 00 2E 1B ED"
        )

        class FakeConnection:
            is_open = True
            first_read = True
            port = "COM13"
            packet_offset = 0

            def read(self, size):
                if self.first_read:
                    self.first_read = False
                    return b""
                chunk = packet[self.packet_offset:self.packet_offset + size]
                self.packet_offset += len(chunk)
                return chunk

            def reset_input_buffer(self):
                pass

        self.assertEqual(
            receive_status(FakeConnection(), retries=2, retry_delay=0),
            packet,
        )

    def test_stop_command(self):
        packet = stop_fueling()
        self.assertEqual(len(packet), 12)
        self.assertTrue(validate_command(packet))
        self.assertEqual(packet, bytes.fromhex(
            "A6 05 55 A6 00 00 00 00 00 00 A6 ED"
        ))

    def test_start_fueling_by_volume(self):
        packet = start_fueling(1, 10)
        self.assertEqual(len(packet), 12)
        self.assertTrue(validate_command(packet))
        self.assertEqual(packet, bytes.fromhex(
            "A3 05 55 A3 01 00 0A 00 00 00 AB ED"
        ))

    def test_start_fueling_by_amount(self):
        packet = start_fueling(2, 10)
        self.assertEqual(len(packet), 12)
        self.assertTrue(validate_command(packet))
        self.assertEqual(packet, bytes.fromhex(
            "A3 05 55 A3 02 00 0A 00 00 00 AC ED"
        ))

    def test_full_fueling_command_matches_pdf(self):
        packet = bytes.fromhex(
            "A3 05 55 A3 00 00 00 00 00 00 A0 ED"
        )
        self.assertTrue(validate_command(packet))

    def test_pdf_status_and_stop_release_lengths(self):
        status = bytes.fromhex(
            "EB 05 02 0E 00 00 01 00 6D F2 85 "
            "00 2B 17 3B 0F 6E 1A F4 00 00 00 "
            "00 00 00 00 00 00 2E 1B ED"
        )
        stop_release = bytes.fromhex(
            "FB 05 00 00 00 00 00 21 21 21 21 21 21 "
            "00 00 00 19 00 00 03 E8 00 00 00 00 "
            "00 45 05 00 00 00 01 25 01 12 15 23 56 00 DB ED"
        )
        self.assertEqual(len(status), 31)
        self.assertEqual(len(stop_release), 41)

    def test_release_stop_and_block_commands(self):
        for packet in (release_stop(), release_block()):
            self.assertEqual(len(packet), 12)
            self.assertTrue(validate_command(packet))

    def test_extract_live_status_values(self):
        packet = bytes.fromhex(
            "EB 05 02 0E 00 00 01 00 6D F2 85 "
            "00 2B 17 3B 0F 6E 1A F4 00 00 00 "
            "00 00 00 00 00 00 2E 1B ED"
        )
        status = extract_status_data(packet)
        self.assertEqual(status["price"], 3950)
        self.assertEqual(status["total_amount"], 2823995)
        self.assertEqual(status["status_code"], 2)
        self.assertEqual(status["cumulative_amount"], 2823995)
        self.assertEqual(status["cumulative_volume"], 72055.09)

    def test_fueling_status_uses_current_transaction_amount(self):
        packet = bytes.fromhex("EB 05 01 00 00 00 01 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 08 00 00 01 3C 00 0A 41 ED")
        status = extract_status_data(packet)
        self.assertEqual(status["status_code"], 0x01)
        self.assertEqual(status["total_amount"], 316)
        self.assertEqual(status["total_volume"], 0.08)
        self.assertEqual(status["cumulative_volume"], 0.0)

    def test_real_fueling_packet_live_values_change(self):
        first = bytes.fromhex(
            "EB 05 01 00 00 00 01 00 00 00 00 "
            "00 00 00 00 13 88 00 00 00 00 "
            "08 00 00 01 90 00 00 3C 62 ED"
        )
        later = bytes.fromhex(
            "EB 05 01 00 00 00 01 00 00 00 00 "
            "00 00 00 00 13 88 00 00 00 00 "
            "08 32 00 01 99 C4 00 3D 62 ED"
        )

        first_status = extract_status_data(first)
        later_status = extract_status_data(later)
        self.assertGreater(later_status["total_volume"], first_status["total_volume"])
        self.assertGreater(later_status["total_amount"], first_status["total_amount"])
        self.assertEqual(first_status["price"], 5000)

    def test_fueling_output_shows_live_values(self):
        packet = bytes.fromhex(
            "EB 05 01 00 00 00 01 00 00 00 00 "
            "00 00 00 00 13 88 00 00 00 00 "
            "1D 36 00 05 B4 8C 00 A9 CE ED"
        )
        output = StringIO()
        with redirect_stdout(output):
            decode_status(packet)

        rendered = output.getvalue()
        self.assertIn("Holat: Gaz quyish", rendered)
        self.assertIn("Quyilgan gaz hajmi: 74.78", rendered)
        self.assertIn("Quyilgan summa: 373900 so'm", rendered)
        self.assertIn("Gaz narxi: 5000 so'm", rendered)

    def test_tracker_keeps_last_completed_operation(self):
        tracker = FuelingSessionTracker()
        active = bytes.fromhex(
            "EB 05 01 00 00 00 01 00 00 00 00 "
            "00 00 00 00 13 88 00 00 00 00 "
            "00 0A 00 00 C7 38 00 14 A0 ED"
        )
        tracker.update(active)
        self.assertTrue(tracker.active)

        normal = bytes.fromhex(
            "EB 05 02 0E 00 00 01 00 6D F2 85 "
            "00 2B 17 3B 0F 6E 1A F4 00 00 00 "
            "00 00 00 00 00 00 2E 1B ED"
        )
        tracker.update(normal)
        self.assertFalse(tracker.active)
        self.assertEqual(tracker.last_amount, 51000)

    def test_traffic_timestamp_and_hex_format(self):
        timestamp = format_timestamp()
        self.assertIn("T", timestamp)
        self.assertEqual(format_hex(bytes.fromhex("EA 05 ED")), "EA 05 ED")
        self.assertEqual(
            classify_packet(bytes.fromhex("A3 05 55")),
            "FUEL_REQUEST",
        )
        self.assertEqual(
            classify_packet(bytes.fromhex("EB 05 02")),
            "STATUS_RESPONSE",
        )


    
if __name__ == "__main__":
    unittest.main()
        