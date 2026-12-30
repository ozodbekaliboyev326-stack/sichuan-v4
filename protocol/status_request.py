STATUS_REQUEST = bytes.fromhex(
    "EA 05 55 00 00 00 00 00 00 00 44 ED"
)

def validate_status_request(packet):
    if len(packet) != 12:
        return False

    if packet[0] != 0xEA:
        return False

    if packet[-1] != 0xED:
        return False

    calculated = calculate_request_checksum(packet)
    received = packet[-2]

    if calculated != received:
        return False

    return True


def show_status_request():
    print("SICHUAN V4 — STATUS REQUEST")
    print("-" * 35)
    print(f"Paket uzunligi: {len(STATUS_REQUEST)} bayt")
    print(f"HEX paket: {STATUS_REQUEST.hex(' ').upper()}")

def calculate_request_checksum(packet):
    return sum(packet[:-2]) & 0xFF

if __name__ == "__main__":
    show_status_request()
    checksum = calculate_request_checksum(STATUS_REQUEST)
    print(f"Hisoblangan checksum: {checksum:02X}")

    result = validate_status_request(STATUS_REQUEST)

    print(f"Paket tekshiruvi: {result}")
    invalid_packet = STATUS_REQUEST[:-2] + bytes([0x45]) + STATUS_REQUEST[-1:]

    print(
        f"Noto'g'ri paket tekshiruvi: "
        f"{validate_status_request(invalid_packet)}"
    )