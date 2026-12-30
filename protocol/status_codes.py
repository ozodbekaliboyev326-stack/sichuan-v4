STATUS_CODES = {
    0X00: "Blok holati", 
    0x01: "Gaz quyish",
    0x02: "Oddiy holat", 
    0x04: "To'xtash holati",

}

def get_device_status(status_byte):
    status = STATUS_CODES.get(status_byte)

    if status is None:
        return "Noma'lum holat"

    return status

if __name__ == "__main__":
    test_codes = [0x00, 0x01, 0x02, 0x04, 0x03]

    for code in test_codes:
        result = get_device_status(code)

        print(f"HEX: {code:02x} | Holat: {result}")