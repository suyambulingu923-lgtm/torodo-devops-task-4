"""Offline historical replay. Run with python main.py."""
import csv
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"
# minimum new requests, rate multiplier, minimum gap in percentage points
LIMITS = [(n, 1.4, 1) for n in (20, 40, 80, 100, 150, 200)]
SIGNALS = ["5xx", "4xx", "over 200 ms"]


def read(name):
    with (ROOT / "history" / (name + ".csv")).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def save(name, header, rows):
    with (OUT / (name + ".csv")).open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)


def load():
    history = defaultdict(dict)
    seen = set()
    for row in read("canary_metrics"):
        key = tuple(row.values())
        if key in seen:
            continue
        seen.add(key)
        minute = history[row["run_id"]].setdefault(int(row["minute"]), {})
        group = row["group"]
        route = row["route"].rstrip("/")
        slow = sum(int(row[k]) for k in ("b400", "b800", "b1600", "binf"))
        counts = [int(row[k]) for k in ("requests", "errors_5xx", "errors_4xx")] + [slow]
        for scope in (route, "all"):
            bucket = minute.setdefault((group, scope), [0]*4)
            for i, count in enumerate(counts):
                bucket[i] += count
    return history


def decide(old_n, old_errors, new_n, new_errors, limits):
    minimum, multiplier, gap = limits
    if new_errors < 3 or old_n <= 0 or new_n < minimum:
        return "go on"
    old = old_errors / old_n
    new = new_errors / new_n
    pooled = (old_errors + new_errors) / (old_n + new_n)
    se = (pooled * (1 - pooled) * (1/old_n + 1/new_n)) ** 0.5
    if new - old < 4 * se:
        return "go on"
    if new > old * multiplier and (new - old) * 100 >= gap:
        return "stop"
    return "go on"


def check(previous, current, expected, limits):
    for group, scope in sorted(current):
        if group != "baseline":
            continue
        keys = [(g, scope) for g in ("baseline", "canary")]
        if not all(k in previous and k in current for k in keys):
            continue
        old, new = [[a+b for a,b in zip(previous[k], current[k])] for k in keys]
        for i, signal in enumerate(SIGNALS, 1):
            if scope == "all" and signal != "5xx":
                continue
            if signal == "4xx" and expected and (scope == "all" or signal+":"+scope in expected):
                continue
            if decide(old[0], old[i], new[0], new[i], limits) == "stop":
                return f"{scope} {signal} ({old[i]}/{old[0]} vs {new[i]}/{new[0]})"
    return ""


def replay(run, minutes, limits):
    for t in sorted(minutes):
        if t < 3 or t-1 not in minutes:
            continue  # skip minutes zero and one and require adjacent observations
        reason = check(minutes[t-1], minutes[t], run["expected_changes"], limits)
        if reason:
            return "stop", t, reason
    return "go on", "", "No trigger in available samples"


def compare():
    history = load()
    runs = read("canary_runs")
    labels = {r["run_id"]: r["outcome"] for r in read("outcomes")}
    assert len(runs) == len(labels) == 40 and set(history) == set(labels)
    table = []
    decisions = []
    for limits in LIMITS:
        caught = false = 0
        for run in runs:
            rid = run["run_id"]
            action, minute, reason = replay(run, history[rid], limits)
            bad = labels[rid] == "bad"
            caught += bad and action == "stop"
            false += not bad and action == "stop"
            decisions.append([*limits, rid, action, minute, reason, labels[rid]])
        table.append([*limits, caught, 10-caught, false, 30-false])
    save("thresholds", ["minimum","multiplier","gap_pp","caught","missed","false_stops","good_continued"], table)
    save("decisions", ["minimum","multiplier","gap_pp","run","decision","minute","reason","outcome"], decisions)
    return history, table, decisions


def chart(rid, rows, stop):
    # Both panels use the same scale so their heights are comparable.
    def x(t):
        return 76 + 644*t/rows[-1][0]

    def y(rate):
        return 320 - 125*rate

    title = "Good release" if rid == "R01" else "Bad release"
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 780 390" font-family="Arial,sans-serif" fill="#17304b">',
           '<rect width="780" height="390" fill="#f7fafc"/>',
           f'<text x="28" y="36" font-size="23" font-weight="bold">{rid}  /  {title}</text>',
           '<text x="28" y="64" font-size="15">5xx errors as a share of all requests</text>',
           '<text x="461" y="38" fill="#146a9c">– – Old version</text>',
           '<text x="610" y="38" fill="#bc491b">━━ New version</text>']
    for rate in (0, .5, 1, 1.5, 2):
        svg.append(f'<path d="M76 {y(rate)}h644" stroke="#cedae5"/><text x="62" y="{y(rate)+5}" text-anchor="end">{rate}%</text>')
    for t, *_ in rows:
        svg.append(f'<text x="{x(t)}" y="347" text-anchor="middle">{t}</text>')
    if stop != "":
        svg.append(f'<path d="M{x(stop)} 77V320" stroke="#623c86" stroke-dasharray="3 4"/><text x="{x(stop)+8}" y="87" fill="#623c86">Stop at {stop}</text>')
    for idx, color, dash in [(3,"#146a9c","7 4"), (6,"#bc491b","none")]:
        points = " ".join(f"{x(r[0])},{y(r[idx])}" for r in rows)
        svg.append(f'<polyline points="{points}" stroke="{color}" stroke-width="3" stroke-dasharray="{dash}" fill="none"/>')
        for r in rows:
            svg.append(f'<circle cx="{x(r[0])}" cy="{y(r[idx])}" r="4" fill="{color}"/>')
    svg.append('<text x="398" y="377" text-anchor="middle">Minute since rollout began</text></svg>')
    (OUT / (rid+".svg")).write_text("\n".join(svg), encoding="utf-8")


def main():
    OUT.mkdir(exist_ok=True)
    history, table, decisions = compare()
    # Prefer fewer missed incidents, then fewer false stops, then more evidence.
    best = min(table, key=lambda row: (row[4], row[5], -row[0]))
    chosen = {r[3]: r[4:] for r in decisions if r[:3] == best[:3]}
    save("selected", ["run","action","minute","reason","outcome"],
         [[rid]+result for rid, result in chosen.items()])
    for rid in ("R01", "R04"):
        rows = []
        for t, sample in sorted(history[rid].items()):
            row = [t]
            for group in ("baseline", "canary"):
                n, errors = sample[group, "all"][:2]
                row.extend([n, errors, 100*errors/n])
            rows.append(row)
        save(rid, ["minute","old_n","old_5xx","old_pct","new_n","new_5xx","new_pct"], rows)
        chart(rid, rows, chosen[rid][1])
    print("Minimum | Caught | Missed | False stops | Good continued")
    for n, _, _, *counts in table:
        print(n, *counts, sep=" | ")
    print("Selected minimum:", best[0])
    for rid, (action, minute, reason, outcome) in chosen.items():
        print(rid, action, minute, reason, outcome)


if __name__ == "__main__":
    main()
