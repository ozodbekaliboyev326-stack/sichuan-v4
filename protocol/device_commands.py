from protocol.status_request import calculate_request_checksum


PUMP_NOZZLE = 0x05


def build_command(command, payload=b"", exact_payload=None):
    if exact_payload is not None:
        packet = exact_payload
    else:
        packet = bytes([
            command,
            PUMP_NOZZLE,
            0x55,
            *payload,
        ]).ljust(10, b"\x00")

    checksum = calculate_request_checksum(packet)
    return packet + bytes([checksum, 0xED])


def status_request():
    return build_command(0xEA)


def stop_fueling():
    return bytes.fromhex("A6 05 55 A6 00 00 00 00 00 00 A6 ED")


def start_fueling(mode, quantity=None):
    if mode not in (0, 1, 2):
        raise ValueError("Noto'g'ri rejim")

    quantity_bytes = (0).to_bytes(2, "big")
    if quantity is not None:
        if quantity < 0 or quantity > 65535:
            raise ValueError("Miqdor 0-65535 oralig'ida bo'lishi kerak")
        quantity_bytes = quantity.to_bytes(2, "big")

    packet = bytes([
        0xA3,
        PUMP_NOZZLE,
        0x55,
        0xA3,
        mode,
        quantity_bytes[0],
        quantity_bytes[1],
        0x00,
        0x00,
        0x00,
    ])
    return packet + bytes([(sum(packet) & 0xFF), 0xED])


def release_stop():
    return bytes.fromhex("FD 05 55 00 00 00 00 00 00 00 57 ED")


def release_block():
    return bytes.fromhex("FC 05 AA 01 00 00 00 00 00 00 AC ED")


def validate_command(packet):
    if len(packet) != 12:
        return False
    if packet[-1] != 0xED:
        return False
    return calculate_request_checksum(packet) == packet[-2]
