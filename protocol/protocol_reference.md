# Sichuan V4 Communication Protocol

## 1. Communication Interface

- Interface: RS-485
- Baud rate: 9600
- Data bits: 8
- Parity: None
- Stop bits: 1

## 2. Packet Information

- Status request length: 12 bytes
- Status response length: 31 bytes
- Packet terminator: ED

## 3. Known Commands

| Command | Description |
|---|---|
| EA | Status request |
| A3 | Fueling request |
| A6 | Stop request |
| FD | Stop state recovery |
| FC | Block state recovery |

## 4. Status Codes

| Code | Description |
|---|---|
| 00 | Blocked |
| 01 | Fueling |
| 02 | Normal |
| 04 | Stop |

## 5. Checksum

Checksum is calculated using the sum of
the packet bytes before the checksum field,
masked with 0xFF.


## 6. Status Request Example

Example request packet:

EA 05 55 00 00 00 00 00 00 00 44 ED

- Packet length: 12 bytes
- Start byte: EA
- Command: 55
- Terminator: ED
- Purpose: Request device status