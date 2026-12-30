def calculate_checksum(data: bytes) -> int:
    checksum = 0

    for byte in data:
        checksum += byte

    checksum &= 0xFF

    return checksum

def verify_checksum(packet: bytes) -> bool:
    if len(packet) < 3:
        return False

    calculated = calculate_checksum(packet[:-2])
    received = packet[-2]

    return calculated == received

if __name__ == "__main__":
    sample =bytes.fromhex(
        "EB 05 02 0E 00 00 01 00 6D F2 85 "
        "00 2B 17 3B 0F 6E 1A F4 00 00 00 "
        "00 00 00 00 00 00 2E 1B ED")


    print("Checksum tekshiruvi:")
    result = verify_checksum(sample)
    print(f"Natija: {result}")