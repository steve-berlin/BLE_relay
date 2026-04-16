#!/usr/bin/env bash
# bt-setup.sh — One-time setup for Bluetooth A2DP audio sink/relay on Linux.
# Tested on: Debian 12+, MX Linux, Ubuntu 22.04+, Fedora 38+, Arch.
# Run as root (or with sudo).
set -euo pipefail

RED='\033[0;31m'; GRN='\033[0;32m'; YLW='\033[1;33m'; RST='\033[0m'
info()  { printf "${GRN}[+]${RST} %s\n" "$*"; }
warn()  { printf "${YLW}[!]${RST} %s\n" "$*"; }
fail()  { printf "${RED}[x]${RST} %s\n" "$*"; exit 1; }

[[ $EUID -eq 0 ]] || fail "Run as root:  sudo bash $0"

# ── Detect package manager ──────────────────────────────────────────
if   command -v apt-get &>/dev/null; then PM=apt
elif command -v dnf     &>/dev/null; then PM=dnf
elif command -v pacman  &>/dev/null; then PM=pacman
elif command -v zypper  &>/dev/null; then PM=zypper
else fail "Unsupported package manager. Install packages manually (see comments)."
fi
info "Package manager: $PM"

# ── Install packages ────────────────────────────────────────────────
install_pkgs() {
    case $PM in
        apt)
            apt-get update -qq
            # PipeWire stack (Debian 12+ / Ubuntu 22.04+). Falls back gracefully
            # if pipewire is unavailable — pulseaudio-module-bluetooth works too.
            apt-get install -y --no-install-recommends \
                bluez bluetooth \
                pipewire pipewire-pulse wireplumber libspa-0.2-bluetooth \
                python3-dbus python3-gi \
            2>/dev/null || {
                warn "PipeWire packages unavailable, falling back to PulseAudio"
                apt-get install -y --no-install-recommends \
                    bluez bluetooth \
                    pulseaudio pulseaudio-module-bluetooth \
                    python3-dbus python3-gi
            }
            ;;
        dnf)
            dnf install -y \
                bluez \
                pipewire pipewire-pulseaudio wireplumber pipewire-codec-aptx \
                python3-dbus python3-gobject \
            2>/dev/null || {
                warn "PipeWire packages unavailable, falling back to PulseAudio"
                dnf install -y bluez pulseaudio pulseaudio-module-bluetooth \
                    python3-dbus python3-gobject
            }
            ;;
        pacman)
            pacman -Sy --noconfirm --needed \
                bluez bluez-utils \
                pipewire pipewire-pulse wireplumber \
                python-dbus python-gobject
            ;;
        zypper)
            zypper install -y \
                bluez \
                pipewire pipewire-pulseaudio wireplumber \
                python3-dbus-python python3-gobject
            ;;
    esac
}

info "Installing packages..."
install_pkgs
info "Packages installed."

# ── Configure BlueZ ─────────────────────────────────────────────────
BT_CONF="/etc/bluetooth/main.conf"
if [[ -f "$BT_CONF" ]]; then
    cp "$BT_CONF" "${BT_CONF}.bak.$(date +%s)"
    info "Backed up $BT_CONF"
fi

# Class 0x200414 = Audio (major service) | Audio/Video (major class) | Loudspeaker (minor)
# This tells connecting devices "I am a speaker."
cat > "$BT_CONF" <<'CONF'
[General]
Class = 0x200414
Name = %h
DiscoverableTimeout = 0
PairableTimeout = 0
FastConnectable = true

[Policy]
AutoEnable = true
CONF
info "Wrote $BT_CONF (device class: Loudspeaker)"

# ── Enable services ─────────────────────────────────────────────────
systemctl enable --now bluetooth.service
info "bluetooth.service enabled and started."

# Start user-level PipeWire if available (non-fatal on PulseAudio systems)
if command -v pipewire &>/dev/null; then
    # These are user services; enable for the calling user
    SUDO_USER="${SUDO_USER:-$USER}"
    sudo -u "$SUDO_USER" systemctl --user enable --now pipewire.service \
        pipewire-pulse.service wireplumber.service 2>/dev/null || true
    info "PipeWire user services enabled."
else
    systemctl enable --now pulseaudio.service 2>/dev/null || true
    info "PulseAudio enabled."
fi

# ── Verify ──────────────────────────────────────────────────────────
if command -v bluetoothctl &>/dev/null; then
    ADAPTER=$(bluetoothctl list 2>/dev/null | head -1 || true)
    if [[ -n "$ADAPTER" ]]; then
        info "Adapter found: $ADAPTER"
    else
        warn "No Bluetooth adapter detected. Plug one in and re-run."
    fi
fi

printf "\n${GRN}Setup complete.${RST}\n"
printf "Next: run ${YLW}python3 bt-sink.py${RST} (sink mode)\n"
printf "  or: run ${YLW}python3 bt-sink.py --relay AA:BB:CC:DD:EE:FF${RST} (relay mode)\n"
