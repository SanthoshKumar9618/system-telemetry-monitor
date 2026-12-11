"""Analyze a telemetry CSV: summary stats, spike detection and charts.

A spike is a sample above the rolling mean + K standard deviations
(and above a minimum absolute level), so normal noise is ignored.

Usage:
    python analyze.py data/telemetry.csv --window 15 --k 2.5
"""
import argparse
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

METRICS = {
    "cpu_percent": ("CPU (%)", 20),
    "mem_percent": ("Memory (%)", 10),
    "disk_write_mb_s": ("Disk write (MB/s)", 1),
    "net_recv_kb_s": ("Network in (KB/s)", 50),
}


def find_spikes(s, window, k, floor):
    mean = s.rolling(window, min_periods=3).mean().shift(1)
    std = s.rolling(window, min_periods=3).std().shift(1).fillna(0)
    return (s > mean + k * std) & (s > floor)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--window", type=int, default=15)
    ap.add_argument("--k", type=float, default=2.5)
    ap.add_argument("--outdir", default="reports")
    args = ap.parse_args()

    df = pd.read_csv(args.csv, parse_dates=["timestamp"])
    os.makedirs(args.outdir, exist_ok=True)

    lines = [f"Samples: {len(df)}  ({df.timestamp.min()} -> {df.timestamp.max()})", ""]
    lines.append(f"{'metric':<18}{'mean':>9}{'p95':>9}{'max':>9}{'spikes':>8}")
    spikes = {}
    for col, (label, floor) in METRICS.items():
        s = df[col].astype(float)
        spikes[col] = find_spikes(s, args.window, args.k, floor)
        lines.append(f"{col:<18}{s.mean():>9.1f}{s.quantile(.95):>9.1f}{s.max():>9.1f}{int(spikes[col].sum()):>8}")

    cpu_spikes = df[spikes["cpu_percent"]]
    if len(cpu_spikes):
        lines += ["", "CPU spikes and the busiest process at that moment:"]
        for _, r in cpu_spikes.iterrows():
            lines.append(f"  {r.timestamp:%H:%M:%S}  cpu={r.cpu_percent:5.1f}%  {r.top_process} ({r.top_process_cpu}%)")
        culprits = cpu_spikes.top_process.value_counts().head(5)
        lines += ["", "Processes most often behind CPU spikes:"]
        lines += [f"  {name}: {count}" for name, count in culprits.items()]

    if df.battery_percent.notna().any() and df.battery_percent.astype(str).str.len().gt(0).any():
        b = pd.to_numeric(df.battery_percent, errors="coerce").dropna()
        if len(b) > 1:
            hours = (df.timestamp.iloc[-1] - df.timestamp.iloc[0]).total_seconds() / 3600
            if hours > 0:
                lines += ["", f"Battery drain: {b.iloc[0] - b.iloc[-1]:.1f}% over {hours:.2f} h "
                              f"({(b.iloc[0] - b.iloc[-1]) / hours:.1f}%/h)"]

    report = "\n".join(lines)
    with open(os.path.join(args.outdir, "summary.txt"), "w") as f:
        f.write(report + "\n")
    print(report)

    fig, axes = plt.subplots(len(METRICS), 1, figsize=(11, 2.4 * len(METRICS)), sharex=True)
    for ax, (col, (label, _)) in zip(axes, METRICS.items()):
        ax.plot(df.timestamp, df[col], lw=1.2, color="#2b6cb0")
        hit = spikes[col]
        ax.scatter(df.timestamp[hit], df[col][hit], color="#c53030", s=22, zorder=3, label="spike")
        ax.set_ylabel(label, fontsize=9)
        ax.grid(alpha=.3)
    axes[0].set_title("System telemetry with detected spikes")
    axes[0].legend(loc="upper right", fontsize=8)
    fig.autofmt_xdate()
    fig.tight_layout()
    path = os.path.join(args.outdir, "telemetry.png")
    fig.savefig(path, dpi=120)
    print(f"\nChart saved to {path}")


if __name__ == "__main__":
    main()
