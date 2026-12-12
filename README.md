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

I recorded 150 samples (2 s interval, about 7 minutes) on a Windows laptop while a script created load at known times. Every planned load phase showed up as a detected spike:

| Time | Load I created | What the analyzer found |
| --- | --- | --- |
| 09:55:51 | All cores busy for 30 s | CPU spike to 100%, traced to `python.exe` |
| 09:57:02 | 1.5 GB written to disk | Disk-write spike to 333.7 MB/s |
| 09:57:45 | 1.5 GB of memory held for 25 s | Memory spike to 99.6%; Windows `MemCompression` behind the CPU spikes at that moment, then memory fell to 76% as Windows compressed and trimmed pages |
| 09:58:41 | All cores busy for 20 s | CPU spikes to 99–100%, traced to `python.exe` |

The analyzer also caught load I did not create: a 1.4 MB/s network burst around 09:59:30 and WSL's `vmmemWSL` behind 4 of the 11 CPU spikes. Over the whole run CPU averaged 37% and memory 88%. See [reports/summary.txt](reports/summary.txt) for the full output.

### Battery drain

A second recording ran on battery power for 49 minutes (900 samples, 10:06–10:55) with normal use. The battery fell from 99% to 67%, a drain of **39.4%/hour**, so a full charge would last about 2.5 hours at that rate. CPU averaged 31% and memory 88%. WSL's `vmmemWSL` was behind 17 of the 44 CPU spikes, Windows `MemCompression` behind 9 and Chrome behind 5, which points to the WSL VM and memory pressure as the first things to cut for longer battery life. Chart and full output: [reports/battery/](reports/battery/summary.txt).

## A timing bug I found and fixed

The first version divided disk and network byte counts by the *nominal* 2 s interval. But scanning every process for the busiest one takes about a second, so samples really arrived every ~3 s, and disk and network speeds came out about 1.5× too high. The collector now measures the real time between counter reads with `time.monotonic()` and sleeps to a fixed schedule, so samples land every 2.0 s. The recordings above were corrected using their real timestamps.

## How spike detection works

A sample counts as a spike when it is above the rolling mean of the previous *window* samples plus *K* standard deviations, and also above a minimum level (20% for CPU), so tiny jumps on an idle machine are ignored.
