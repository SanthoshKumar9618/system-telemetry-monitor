# System Telemetry & Performance Monitor

A Python tool that records system telemetry on a laptop or PC, finds performance spikes, and shows which process caused them.

- **collector.py** samples CPU usage and frequency, memory, swap, disk and network throughput, battery level and charging state, and the busiest process, and writes them to CSV.
- **analyze.py** computes mean, p95 and max per metric, detects spikes with a rolling mean + K standard deviations, names the process behind each CPU spike, estimates battery drain per hour, and plots everything.

![Telemetry chart](reports/telemetry.png)

## Run it

    pip install -r requirements.txt
    python collector.py --interval 2 --duration 600 --out data/telemetry.csv
    python analyze.py data/telemetry.csv --window 15 --k 2.5
    pytest -q

Works on Windows, Linux and macOS.

## Example finding (my laptop)

A 30-second recording (2 s interval) on a busy Windows laptop averaged 68.7% CPU and 86.7% memory (peak 98.7%). The analyzer flagged a CPU spike to 97.8%, traced to `claude.exe`, a disk-write burst of 117.7 MB/s, and a network-in peak of 71.7 KB/s. See [reports/summary.txt](reports/summary.txt) for the full output.

## How spike detection works

A sample counts as a spike when it is above the rolling mean of the previous *window* samples plus *K* standard deviations, and also above a minimum level (20% for CPU), so tiny jumps on an idle machine are ignored.
