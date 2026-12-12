"""Collect system telemetry (CPU, memory, disk, network, battery, top process) to CSV.

Usage:
    python collector.py --interval 2 --duration 600 --out data/telemetry.csv
"""
import argparse
import csv
import os
import time
from datetime import datetime

import psutil

FIELDS = [
    "timestamp", "cpu_percent", "cpu_freq_mhz", "mem_percent", "mem_used_mb",
    "swap_percent", "disk_read_mb_s", "disk_write_mb_s", "net_sent_kb_s",
    "net_recv_kb_s", "battery_percent", "power_plugged", "process_count",
    "top_process", "top_process_cpu",
]


IDLE = {"System Idle Process", "Idle"}  # Windows idle time, not a real process


def top_process():
    """Return (name, cpu%) of the busiest process since the last call."""
    best_name, best_cpu = "", 0.0
    for p in psutil.process_iter(["name"]):
        try:
            cpu = p.cpu_percent(None)
            if cpu > best_cpu and p.info["name"] not in IDLE:
                best_name, best_cpu = p.info["name"] or "", cpu
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return best_name, round(best_cpu, 1)


def sample(prev_disk, prev_net, prev_t):
    disk = psutil.disk_io_counters()
    net = psutil.net_io_counters()
    now = time.monotonic()
    elapsed = max(now - prev_t, 1e-6)  # real time between counter reads, not the nominal interval
    mem = psutil.virtual_memory()
    freq = psutil.cpu_freq()
    battery = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
    name, pcpu = top_process()

    def rate(cur, prev, attr, scale):
        if cur is None or prev is None:
            return 0.0
        return round((getattr(cur, attr) - getattr(prev, attr)) / elapsed / scale, 2)

    row = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "cpu_percent": psutil.cpu_percent(None),
        "cpu_freq_mhz": round(freq.current, 0) if freq else "",
        "mem_percent": mem.percent,
        "mem_used_mb": round(mem.used / 2**20, 1),
        "swap_percent": psutil.swap_memory().percent,
        "disk_read_mb_s": rate(disk, prev_disk, "read_bytes", 2**20),
        "disk_write_mb_s": rate(disk, prev_disk, "write_bytes", 2**20),
        "net_sent_kb_s": rate(net, prev_net, "bytes_sent", 2**10),
        "net_recv_kb_s": rate(net, prev_net, "bytes_recv", 2**10),
        "battery_percent": round(battery.percent, 1) if battery else "",
        "power_plugged": battery.power_plugged if battery else "",
        "process_count": len(psutil.pids()),
        "top_process": name,
        "top_process_cpu": pcpu,
    }
    return row, disk, net, now


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--interval", type=float, default=2.0, help="seconds between samples")
    ap.add_argument("--duration", type=float, default=300, help="total seconds to record")
    ap.add_argument("--out", default="data/telemetry.csv")
    args = ap.parse_args()

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    psutil.cpu_percent(None)  # prime the counters
    top_process()
    prev_disk, prev_net = psutil.disk_io_counters(), psutil.net_io_counters()
    prev_t = time.monotonic()

    n = int(args.duration / args.interval)
    next_t = prev_t
    with open(args.out, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        for i in range(n):
            next_t += args.interval  # fixed schedule, so sampling work doesn't stretch the interval
            time.sleep(max(0.0, next_t - time.monotonic()))
            row, prev_disk, prev_net, prev_t = sample(prev_disk, prev_net, prev_t)
            writer.writerow(row)
            f.flush()
            print(f"[{i + 1}/{n}] cpu={row['cpu_percent']}% mem={row['mem_percent']}% "
                  f"top={row['top_process']} ({row['top_process_cpu']}%)")
    print(f"Saved {n} samples to {args.out}")


if __name__ == "__main__":
    main()
