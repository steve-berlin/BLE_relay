#!/usr/bin/env python3
"""BT A2DP audio sink & relay. Deps: system python3-dbus, python3-gi, bluez."""
import argparse, subprocess, sys, time
import dbus, dbus.mainloop.glib, dbus.service
from gi.repository import GLib

B = "org.bluez"
P = "org.freedesktop.DBus.Properties"
AGENT_PATH = "/btsink/a"
A2DP = {"0000110b-0000-1000-8000-00805f9b34fb","0000110a-0000-1000-8000-00805f9b34fb"}

def sh(cmd): return subprocess.run(cmd, capture_output=True, text=True, timeout=10)
def ask(prompt):
    if input(prompt).strip().lower() != "y":
        raise dbus.DBusException("org.bluez.Error.Rejected")

def dev_name(path):
    try:
        p = dbus.Interface(bus.get_object(B, path), P)
        return f"{p.Get(B+'.Device1','Alias')} [{p.Get(B+'.Device1','Address')}]"
    except: return path

# ── Agent (BlueZ requires this as a D-Bus object) ──────────────────
class Agent(dbus.service.Object):
    @dbus.service.method(B+".Agent1", in_signature="os", out_signature="")
    def AuthorizeService(self, dev, uuid):
        if str(uuid).lower() not in A2DP:
            print(f"\n>>> Service {uuid} from {dev_name(dev)}")
            ask("    Allow? [y/N]: ")
    @dbus.service.method(B+".Agent1", in_signature="ou", out_signature="")
    def RequestConfirmation(self, dev, key):
        print(f"\n>>> Pair: {dev_name(dev)}  passkey: {key:06d}")
        ask("    Confirm? [y/N]: ")
    @dbus.service.method(B+".Agent1", in_signature="o", out_signature="")
    def RequestAuthorization(self, dev):
        print(f"\n>>> Auth: {dev_name(dev)}")
        ask("    Allow? [y/N]: ")
    @dbus.service.method(B+".Agent1", in_signature="o", out_signature="s")
    def RequestPinCode(self, dev): return input(f"PIN for {dev_name(dev)}: ") or "0000"
    @dbus.service.method(B+".Agent1", in_signature="", out_signature="")
    def Cancel(self): pass
    @dbus.service.method(B+".Agent1", in_signature="", out_signature="")
    def Release(self): pass

# ── Audio relay ─────────────────────────────────────────────────────
loopback_id = None

def relay_audio(src_mac, dst_mac):
    global loopback_id
    s, d = src_mac.replace(":","_"), dst_mac.replace(":","_")
    has_pw = sh(["which","pw-link"]).returncode == 0

    # wait for source node
    for _ in range(15):
        r = sh(["pw-link","-o"] if has_pw else ["pactl","list","short","sources"])
        if s in r.stdout: break
        time.sleep(1)

    if has_pw:
        outs = [l.strip() for l in sh(["pw-link","-o"]).stdout.splitlines() if s in l]
        ins  = [l.strip() for l in sh(["pw-link","-i"]).stdout.splitlines() if d in l]
        for o, i in zip(outs, ins):
            sh(["pw-link", o, i]); print(f"  Linked: {o} -> {i}")
    else:
        r = sh(["pactl","load-module","module-loopback",
                f"source=bluez_source.{s}",f"sink=bluez_sink.{d}","latency_msec=50"])
        if r.returncode == 0: loopback_id = r.stdout.strip()

def stop_relay():
    global loopback_id
    if loopback_id: sh(["pactl","unload-module",loopback_id]); loopback_id = None

# ── Connection handler ──────────────────────────────────────────────
def on_change(iface, changed, _inv, path=None):
    if iface != B+".Device1" or "Connected" not in changed: return
    addr = str(dbus.Interface(bus.get_object(B, path), P).Get(B+".Device1","Address"))
    if relay_mac and addr.upper() == relay_mac.upper(): return
    if changed["Connected"]:
        print(f"\n  + {dev_name(path)}")
        if relay_mac:
            om = dbus.Interface(bus.get_object(B, "/"), "org.freedesktop.DBus.ObjectManager")
            for p, i in om.GetManagedObjects().items():
                if B+".Device1" in i and str(i[B+".Device1"].get("Address","")) == relay_mac:
                    try: dbus.Interface(bus.get_object(B, p), B+".Device1").Connect()
                    except: pass
                    break
            GLib.timeout_add_seconds(3, lambda: relay_audio(addr, relay_mac) or False)
        else:
            print("    -> local output")
    else:
        print(f"\n  - {dev_name(path)}"); stop_relay()

# ── Main ────────────────────────────────────────────────────────────
p = argparse.ArgumentParser(description="BT audio sink/relay.")
p.add_argument("--name",  "-n", help="BT device name")
p.add_argument("--relay", "-r", metavar="MAC", help="Forward to this BT device (AA:BB:CC:DD:EE:FF)")
a = p.parse_args()
relay_mac = a.relay

dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
bus = dbus.SystemBus()

# find adapter
om = dbus.Interface(bus.get_object(B, "/"), "org.freedesktop.DBus.ObjectManager")
apath = next(p for p, i in om.GetManagedObjects().items() if B+".Adapter1" in i)
ap = dbus.Interface(bus.get_object(B, apath), P)
if a.name: ap.Set(B+".Adapter1", "Alias", a.name)

# register agent
Agent(bus, AGENT_PATH)
mgr = dbus.Interface(bus.get_object(B, "/org/bluez"), B+".AgentManager1")
mgr.RegisterAgent(AGENT_PATH, "DisplayYesNo")
mgr.RequestDefaultAgent(AGENT_PATH)

# go discoverable
for prop in ("Powered","Discoverable","Pairable"):
    ap.Set(B+".Adapter1", prop, dbus.Boolean(True))

bus.add_signal_receiver(on_change, signal_name="PropertiesChanged",
    dbus_interface=P, bus_name=B, path_keyword="path")

mode = f"relay -> {relay_mac}" if relay_mac else "sink -> local"
print(f"\n  {ap.Get(B+'.Adapter1','Alias')} [{ap.Get(B+'.Adapter1','Address')}]")
print(f"  Mode: {mode}  |  Ctrl+C to quit\n")

try: GLib.MainLoop().run()
except KeyboardInterrupt:
    print("\n  Bye."); stop_relay()
    try: ap.Set(B+".Adapter1", "Discoverable", dbus.Boolean(False))
    except: pass
