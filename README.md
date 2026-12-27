# Task 4: Canary Rollout Controller

**Offline replay of 40 synthetic releases.** The selected rule stopped 8 of 10 bad releases and none of the 30 good releases. It missed R30 and R37. This certificate project reads local CSV files only.

## Run on Windows or Linux

Extract the ZIP and open a terminal in the folder containing this README. Python 3.9+ is sufficient.

```powershell
python main.py
python -m unittest -v
```

The first command rebuilds the charts and CSV reports. The second runs three examples covering a clear failure, insufficient traffic and equal rates.

[One-page explanation](REPORT.md) · [40 decisions](results/selected.csv) · [All 240 trials](results/decisions.csv) · [Threshold table](results/thresholds.csv)

## Comparing request limits

Each row uses a multiplier of 1.4 and a minimum gap of one percentage point. Only the minimum canary sample changes.

| Minimum requests | Bad stopped | Bad missed | Good stopped by mistake | Good continued |
|---:|---:|---:|---:|---:|
| 20 | 8 | 2 | 0 | 30 |
| 40 | 8 | 2 | 0 | 30 |
| 80 | 8 | 2 | 0 | 30 |
| **100** | **8** | **2** | **0** | **30** |
| 150 | 7 | 3 | 0 | 30 |
| 200 | 6 | 4 | 0 | 30 |

## Minute-by-minute 5xx rates

Each point divides the sum of 5xx errors by total requests across routes for one group in one minute. The charts include warm-up and all recorded minutes, even after a simulated stop.

![R01 old and new error rates](results/R01.svg)

[R01 counts and percentages](results/R01.csv). At minute 0 the old version had 1 error in 1,489 requests (0.067%). The 539 requests on the first CSV row cover only the catalogue route. The new version had 0 errors in 145 requests.

![R04 old and new error rates](results/R04.svg)

[R04 counts and percentages](results/R04.csv). At minute 4 the playback route triggered a stop. Across minutes 3 and 4 the new version had 5 errors in 121 requests (4.13%), compared with 1 in 1,198 (0.08%) on the old version. Looking only at the overall line would dilute that signal.
