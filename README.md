# BT Audio Sink/Relay for Linux

Turn any Linux machine into a Bluetooth speaker. Stream audio from your phone or laptop via A2DP, with optional forwarding to Bluetooth headphones.

```
[Phone/Laptop] --A2DP--> [This Machine] ---> local speakers  (sink mode)
                                         \--> BT headphones   (relay mode)
```

## Requirements

- Linux with a Bluetooth adapter
- Python 3 (system packages only, no pip)
- One of: PipeWire (preferred) or PulseAudio

Tested on Debian 12+, MX Linux, Ubuntu 22.04+, Fedora 38+, Arch.

## Quick start

```sh
# 1. Install dependencies and configure BlueZ (one-time, requires root)
sudo bash bt-setup.sh

# 2. Run the sink
python3 bt-sink.py
```

Then pair and connect from your phone/laptop — audio plays through local speakers.

## Usage

```sh
# Sink mode: BT input -> local speakers
python3 bt-sink.py

# Relay mode: BT input -> BT headphones
python3 bt-sink.py --relay AA:BB:CC:DD:EE:FF

# Custom Bluetooth device name
python3 bt-sink.py --name "Kitchen Speaker"

# Both
python3 bt-sink.py --name "Kitchen Speaker" --relay AA:BB:CC:DD:EE:FF
```

Pairing requires interactive terminal confirmation — run in tmux/screen for headless setups.

## What `bt-setup.sh` does

1. Detects your package manager (apt/dnf/pacman/zypper)
2. Installs BlueZ, PipeWire (PulseAudio fallback), and Python D-Bus bindings
3. Writes `/etc/bluetooth/main.conf` with device class `0x200414` (Loudspeaker) so connecting devices see this machine as a speaker
4. Enables and starts bluetooth and audio services

A backup of your existing `main.conf` is created automatically.

## How it works

- **BlueZ** handles Bluetooth discovery, pairing, and the A2DP profile
- **PipeWire** (or PulseAudio) handles audio routing
- **bt-sink.py** bridges them via D-Bus: registers a pairing agent, listens for connection events, and wires audio nodes
- Audio relay uses `pw-link` (PipeWire) or `pactl load-module module-loopback` (PulseAudio), auto-detected at runtime

Uses A2DP over Classic Bluetooth (BR/EDR), not BLE LE Audio, for maximum device compatibility.

## License

This project is licensed under the [GNU Affero General Public License v2.0](LICENSE).
