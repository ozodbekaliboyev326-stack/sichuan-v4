try:
    from protocol.hex_parser import parse_hex_packet
    from protocol.checksum import verify_checksum
    from protocol.device_data import decode_status
except ModuleNotFoundError:
    from hex_parser import parse_hex_packet
    from checksum import verify_checksum
    from device_data import decode_status


def analyze_packet(hex_data):

    print("\n1. HEX PAKETNI O'QISH")

    packet = parse_hex_packet(hex_data)

    if packet is None:
        return

    print("\n2. CHECKSUM TEKSHIRISH")

    if not verify_checksum(packet):
        print("XATO: Checksum noto'g'ri!")
        return

    print("Checksum: TO'G'RI")

    print("\n3. QURILMA MA'LUMOTLARI")

    decode_status(packet)


if __name__ == "__main__":

    sample = (
        "EB 05 02 0E 00 00 01 00 6D F2 85 "
        "00 2B 17 3B 0F 6E 1A F4 00 00 00 "
        "00 00 00 00 00 00 2E 1B ED"
    )

    analyze_packet(sample)