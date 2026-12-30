try:
    from protocol.status_codes import get_device_status
except ModuleNotFoundError:
    from status_codes import get_device_status

def decode_status(packet):
    if len(packet) != 31:
        raise ValueError("Paket uzunligi noto'g'ri!")

    if packet[0]  != 0xEB or packet[-1] != 0xED:
       raise ValueError("Paket chegaralari noto'g'ri!")

    status = get_device_status(packet[2])



    total_volume = int.from_bytes(packet[7:11], "big")/100

    total_amount = int.from_bytes(packet[11:15], "big")

    price = int.from_bytes(packet[15:17], "big")

    density = int.from_bytes(packet[17:19], "big") / 10000

    pressure = int.from_bytes(packet[27:29], "big")

    print("SICHUAN V4 MA'LUMOTLARI")
    print("-"*20)

    print(f"Holat: {status}")
    print(f"Umumiy hajm: {total_volume:.2f}")
    print(f"Umumiy summa: {total_amount} so'm")
    print(f"Gaz narxi: {price} so'm")
    print(f"Zichlik: {density:.2f}")
    print(f"Bosim: {pressure}")


def extract_status_data(packet):
    if len(packet) != 31:
        raise ValueError("Paket uzunligi noto'g'ri!")

    if packet[0] != 0xEB or packet[-1] != 0xED:
        raise ValueError("Paket chegaralari noto'g'ri!")

    status_code = packet[2]

    if status_code == 0x01:
        total_volume = int.from_bytes(packet[19:23], "big") / 100
        total_amount = int.from_bytes(packet[23:27], "big")
        price = 0
        cumulative_volume = int.from_bytes(packet[7:11], "big") / 100
        cumulative_amount = int.from_bytes(packet[11:15], "big")
    else:
        total_volume = int.from_bytes(packet[7:11], "big") / 100
        total_amount = int.from_bytes(packet[11:15], "big")
        price = int.from_bytes(packet[15:17], "big")
        cumulative_volume = total_volume
        cumulative_amount = total_amount

    return {
        "status": get_device_status(packet[2]),
        "status_code": status_code,
        "total_volume": total_volume,
        "total_amount": total_amount,
        "cumulative_volume": cumulative_volume,
        "cumulative_amount": cumulative_amount,
        "price": price,
        "density": int.from_bytes(packet[17:19], "big") / 10000,
        "pressure": int.from_bytes(packet[27:29], "big"),
    }

if __name__ == "__main__":

    sample = bytes.fromhex(
        "EB 05 02 0E 00 00 01 00 6D F2 85 "
        "00 2B 17 3B 0F 6E 1A F4 00 00 00 "
        "00 00 00 00 00 00 2E 1B ED"
    )

    decode_status(sample)
