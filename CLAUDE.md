# BLE_output

Bluetooth A2DP audio sink/relay for Linux. Turns a machine into a BT speaker that other devices can stream to, with optional forwarding to BT headphones.

## Files

- `bt-setup.sh` — One-time install & config. Run as root. Detects package manager (apt/dnf/pacman/zypper), installs BlueZ + PipeWire (PulseAudio fallback), writes `/etc/bluetooth/main.conf` with device class 0x200414 (Loudspeaker).
- `bt-sink.py` — Runtime daemon. D-Bus pairing agent with terminal confirmation, adapter management, audio routing. ~130 lines, no pip deps.
- `README.md` — Project documentation.
- `LICENSE` — AGPL-3.0.

## Usage

```sh
sudo bash bt-setup.sh                          # once
python3 bt-sink.py                             # sink: BT input -> local speakers
python3 bt-sink.py --relay AA:BB:CC:DD:EE:FF   # relay: BT input -> BT headphones
python3 bt-sink.py --name "Kitchen Speaker"     # custom BT name
```

## Architecture

```
[Phone/Laptop] --A2DP--> [This Machine] ---> local speakers  (sink mode)
                                         \--> BT headphones   (relay mode)
```

- **BlueZ** handles Bluetooth (discovery, pairing, A2DP profile)
- **PipeWire** (or PulseAudio) handles audio routing
- `bt-sink.py` bridges them via D-Bus: registers a pairing agent, listens for connection events, and wires audio nodes

## System deps

All from distro repos, zero pip: `bluez`, `pipewire`/`pulseaudio`, `python3-dbus`, `python3-gi`.

## Design decisions

- Agent class in `bt-sink.py` cannot be removed — BlueZ requires a `dbus.service.Object` subclass for pairing agents
- Audio relay uses `pw-link` (PipeWire) or `pactl load-module module-loopback` (PulseAudio), auto-detected at runtime via `which pw-link`
- A2DP over Classic Bluetooth (BR/EDR), not BLE LE Audio — max device compatibility
- Pairing requires interactive terminal confirmation (headless-friendly, run in tmux/screen)

## Code style

- Minimalist, flat structure — no classes except where D-Bus mandates it
- Single-letter module-level aliases for repeated D-Bus strings (`B`, `P`)
- Shell-outs via `subprocess.run` wrapped in `sh()` helper
- No type annotations, no docstrings on internals, no comments on obvious lines
