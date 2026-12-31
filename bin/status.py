#!/usr/bin/env python3
"""NIGHTWIRE's local, read-only i3bar status producer for Linux and FreeBSD."""
import argparse
import datetime as dt
import glob
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import time

GREEN, CYAN, MUTED, AMBER, RED, WHITE = "#44e4a6", "#54c8e8", "#92a8b0", "#ffb45e", "#ff737c", "#e5f6f1"
OS = platform.system()

def read(path):
    try:
        with open(path, encoding="utf-8") as file:
            return file.read().strip()
    except OSError:
        return ""

def run(*args):
    try:
        return subprocess.check_output(args, stderr=subprocess.DEVNULL, text=True, timeout=1.5).strip()
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return ""

def integer(s):
    try:
        return int(s)
    except (ValueError, TypeError):
        return None

def sysctl(key):
    return run("sysctl", "-n", key)

def cpu_ticks():
    try:
        if OS == "Linux":
            values = list(map(int, read("/proc/stat").splitlines()[0].split()[1:9]))
            return sum(values), values[3] + values[4]
        if OS == "FreeBSD":
            values = list(map(int, sysctl("kern.cp_time").split()))
            return sum(values), values[4]
    except (ValueError, IndexError):
        pass
    return None

def cpu_percent(previous, current):
    if not previous or not current:
        return None
    total, idle = current[0] - previous[0], current[1] - previous[1]
    return max(0, min(100, round(100 * (total-idle)/total))) if total > 0 else None

def ram_percent():
    if OS == "Linux":
        content = dict(re.findall(r"^(\w+):\s+(\d+)", read("/proc/meminfo"), re.M))
        total, avail = integer(content.get("MemTotal")), integer(content.get("MemAvailable"))
    elif OS == "FreeBSD":
        # Approximate pressure: inactive and free pages can generally be reclaimed.
        size = integer(sysctl("hw.pagesize"))
        total = integer(sysctl("vm.stats.vm.v_page_count"))
        free = integer(sysctl("vm.stats.vm.v_free_count"))
        inactive = integer(sysctl("vm.stats.vm.v_inactive_count"))
        cache = integer(sysctl("vm.stats.vm.v_cache_count")) or 0
        if not size or total is None or free is None or inactive is None:
            return None
        avail = free + inactive + cache
    else:
        return None
    if total and avail is not None:
        return max(0, min(100, round(100*(total-avail)/total)))
    return None

def network():
    # Default route and local address only. No packet transmission or external lookup.
    if OS == "Linux":
        routes = run("ip", "-4", "route", "show", "default")
        match = re.search(r"\bdev\s+(\S+)", routes)
        if not match:
            return None
        iface = match.group(1)
        addr = re.search(r"\binet\s+([\d.]+)/", run("ip", "-4", "-o", "addr", "show", "dev", iface, "scope", "global"))
    elif OS == "FreeBSD":
        route = run("route", "-n", "get", "default")
        match = re.search(r"interface:\s*(\S+)", route)
        if not match:
            return None
        iface = match.group(1)
        addr = re.search(r"\binet\s+([\d.]+)", run("ifconfig", iface))
    else:
        return None
    return iface, addr.group(1) if addr else None

def battery():
    if OS == "Linux":
        for path in sorted(glob.glob("/sys/class/power_supply/*")):
            if read(path + "/type") == "Battery":
                num = integer(read(path + "/capacity"))
                if num is not None and 0 <= num <= 100:
                    status = read(path + "/status")
                    return num, status in ("Charging", "Full")
    elif OS == "FreeBSD":
        num = integer(sysctl("hw.acpi.battery.life"))
        state = integer(sysctl("hw.acpi.battery.state"))
        if num is not None and 0 <= num <= 100 and state != 7:
            return num, bool(state is not None and state & 2)
    return None

def volume():
    if shutil.which("wpctl"):
        match = re.search(r"Volume:\s*([\d.]+)(.*)", run("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"))
        if match:
            return round(float(match.group(1))*100), "MUTED" in match.group(2)
    if shutil.which("pactl"):
        match = re.search(r"(\d+)%", run("pactl", "get-sink-volume", "@DEFAULT_SINK@"))
        if match:
            return int(match.group(1)), "yes" in run("pactl", "get-sink-mute", "@DEFAULT_SINK@").lower()
    return None

def block(name, text, color=MUTED, short=None):
    data = {"name": name, "full_text": text, "color": color, "separator_block_width": 15}
    if short:
        data["short_text"] = short
    return data

def percent_block(name, value, label):
    color = MUTED if value is None else RED if value >= 95 else AMBER if value >= 80 else CYAN
    text = f"{value}%" if value is not None else "--"
    return block(name, f"{label} {text}", color, text)

def collect(previous):
    current = cpu_ticks()
    net = network()
    vol = volume()
    bat = battery()
    blocks = [block("host", f"{socket.gethostname().split('.')[0].upper()} / {OS.upper()}", GREEN, OS.upper())]
    if net:
        iface, ip = net
        blocks.append(block("net", f"LAN {iface} {ip or 'NO IPv4'}", GREEN if ip else AMBER, f"LAN {ip or '--'}"))
    else:
        blocks.append(block("net", "LAN NO IPv4 ROUTE", AMBER, "LAN --"))
    blocks.append(percent_block("cpu", cpu_percent(previous, current), "CPU"))
    blocks.append(percent_block("ram", ram_percent(), "RAM"))
    try:
        disk = shutil.disk_usage("/")
        free = disk.free / (1024**3)
        color = RED if free < 2 else AMBER if free < 10 else CYAN
        blocks.append(block("disk", f"ROOT {free:.1f}G FREE", color, f"{free:.0f}G"))
    except OSError:
        pass
    if vol:
        value, muted = vol
        blocks.append(block("audio", "VOL MUTE" if muted else f"VOL {value}%", AMBER if muted else CYAN, "MUTE" if muted else f"{value}%"))
    if bat:
        value, charging = bat
        blocks.append(block("battery", f"BAT {value}%{' AC' if charging else ''}", RED if value < 10 and not charging else AMBER if value < 20 and not charging else GREEN, f"B {value}%"))
    now = dt.datetime.now().astimezone()
    blocks.append(block("time", now.strftime("%a %b %d  %H:%M:%S"), WHITE, now.strftime("%H:%M")))
    return blocks, current

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true", help="Print one JSON row and exit.")
    parser.add_argument("--interval", type=float, default=5)
    args = parser.parse_args()
    previous = cpu_ticks()
    if args.once:
        time.sleep(.15)
        blocks, _ = collect(previous)
        print(json.dumps(blocks))
        return
    print(json.dumps({"version": 1}), flush=True)
    print("[", flush=True)
    first = True
    try:
        while True:
            blocks, previous = collect(previous)
            print(("" if first else ",") + json.dumps(blocks), flush=True)
            first = False
            time.sleep(max(1.0, args.interval))
    except (BrokenPipeError, KeyboardInterrupt):
        pass

if __name__ == "__main__":
    main()
