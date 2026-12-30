# Sichuan V4 monitor

Python application for monitoring and controlling a Sichuan V4 fuel dispenser over RS-485.

## Protocol

- Interface: RS-485
- Baud rate: 9600
- Data bits: 8
- Parity: None
- Stop bits: 1

## Setup

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Set the correct COM port in `config.py`.

Every sent and received packet is printed with a local ISO timestamp and
written to `logs/serial_traffic.log`.

## Usage

```powershell
python main.py status
python main.py monitor --interval 2
python main.py fuel-cycle --confirm --interval 2
python main.py stop
```

Fueling commands are physical control commands. Use `--confirm` only with the intended dispenser and verify all safety conditions first.
