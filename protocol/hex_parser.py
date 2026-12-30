def parse_hex_packet(hex_data):
    try:
        packet = bytes.fromhex(hex_data)

    except ValueError:
        print("Xatolik: HEX formati noto'g'ri!")
        return None

    if not packet:
        print("Xatolik: Paket bo'sh!")
        return None

    print("HEX paket tahlili")
    print("-" * 30)

    print(f"Paket uzunligi: {len(packet)} bayt")
    print(f"Birinchi bayt: {packet[0]:02X}")
    print(f"Oxirgi bayt: {packet[-1]:02X}")

    return packet


if __name__ == "__main__":
    sample = (
        "EB 05 02 0E 00 00 01 00 6D F2 85 00 "
        "2B 17 3B 0F 6E 1A F4 00 00 00 00 00 "
        "00 00 00 00 2E 1B ED"
    )

    parse_hex_packet(sample)