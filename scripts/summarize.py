#!/usr/bin/env python3
"""Turn per-run CSV files into one row per run and one row per (pattern, share).

Usage: summarize.py <results_dir> [threshold] [suffix]

Writes <results_dir>/runs.csv and <results_dir>/summary.csv.
A flow is satisfied when delivered bytes >= threshold * offered (sent) bytes.
"""
import csv
import glob
import math
import os
import sys
from collections import defaultdict

from scipy import stats as st

PATTERN_ORDER = ["DDDSU", "DSUUD", "DSUUU", "DDSUU", "DDDDDDSUUU"]


def per_run(flows_path, slots_path, thr):
    flows = list(csv.DictReader(open(flows_path)))
    slots = {r["dir"]: r for r in csv.DictReader(open(slots_path))}
    key = (flows[0]["pattern"], float(flows[0]["ai_share"]), int(flows[0]["seed"]))
    by_ue = defaultdict(dict)
    for f in flows:
        by_ue[int(f["ue"])][f["dir"]] = f
    n = len(by_ue)
    sat = {"DL": 0, "UL": 0, "both": 0}
    sat_cls = defaultdict(lambda: [0, 0])  # class -> [satisfied both, count]
    carried = {"DL": 0.0, "UL": 0.0}
    offered = {"DL": 0.0, "UL": 0.0}
    for ue, d in by_ue.items():
        ok = {}
        for direction in ("DL", "UL"):
            f = d[direction]
            ok[direction] = float(f["delivered_ratio"]) >= thr
            sat[direction] += ok[direction]
            carried[direction] += float(f["thr_mbps"])
            offered[direction] += float(f["offered_mbps"])
        both = ok["DL"] and ok["UL"]
        sat["both"] += both
        cls = d["DL"]["class"]
        sat_cls[cls][0] += both
        sat_cls[cls][1] += 1
    row = {
        "pattern": key[0],
        "ai_share": key[1],
        "seed": key[2],
        "n_ue": n,
        "sat_dl": sat["DL"] / n,
        "sat_ul": sat["UL"] / n,
        "sat_both": sat["both"] / n,
        "sat_phone": sat_cls["phone"][0] / sat_cls["phone"][1] if sat_cls["phone"][1] else float("nan"),
        "sat_ai": sat_cls["ai"][0] / sat_cls["ai"][1] if sat_cls["ai"][1] else float("nan"),
        "carried_dl": carried["DL"],
        "carried_ul": carried["UL"],
        "carried_total": carried["DL"] + carried["UL"],
        "offered_dl": offered["DL"],
        "offered_ul": offered["UL"],
    }
    # Idle data resources. The SlotDataStats trace of 5G-LENA reports a slot only if it holds
    # at least one allocation. DL and S slots always carry DL control, so their count is
    # complete, but a UL slot in which nobody is scheduled is not reported. Such slots are
    # idle by definition, so they are restored here from the pattern: the number of periods
    # follows from the DL count and every UL slot offers the same number of resource units.
    dl, ul = slots["DL"], slots["UL"]
    avail_dl, used_dl = int(dl["avail_re"]), int(dl["used_re"])
    row["idle_dl"] = 1 - used_dl / avail_dl if avail_dl else float("nan")
    n_ul_traced, avail_ul, used_ul = int(ul["slots"]), int(ul["avail_re"]), int(ul["used_re"])
    n_ul_total, re_per_ul_slot = ul_slot_budget(flows_path, int(dl["slots"]), avail_dl, n_ul_traced, avail_ul)
    if n_ul_total:
        row["idle_ul"] = 1 - used_ul / (n_ul_total * re_per_ul_slot)
        row["empty_ul_slots"] = 1 - n_ul_traced / n_ul_total
    else:
        row["idle_ul"] = float("nan")
        row["empty_ul_slots"] = float("nan")
    return row


def ul_slot_budget(flows_path, n_dl_traced, avail_dl, n_ul_traced, avail_ul):
    """Return (UL slots in the measurement window, data resource units per UL slot)."""
    meta_path = flows_path.replace("-flows.csv", "-meta.csv")
    meta = dict(csv.reader(open(meta_path)))
    tokens = [t for t in meta["pattern"].split("|") if t]
    n_d, n_s, n_u = tokens.count("DL"), tokens.count("S"), tokens.count("UL")
    if n_u == 0 or n_d + n_s == 0 or len(tokens) != n_d + n_s + n_u:
        return 0, 0.0  # no UL slots, or a pattern with flexible slots: not handled
    periods, rest = divmod(n_dl_traced, n_d + n_s)
    if rest:
        raise ValueError(f"{flows_path}: DL slot count {n_dl_traced} is not a whole number of periods")
    n_ul_total = periods * n_u
    if n_ul_traced > n_ul_total:
        raise ValueError(f"{flows_path}: more UL slots traced than the pattern holds")
    if n_ul_traced:
        return n_ul_total, avail_ul / n_ul_traced
    # No UL slot traced at all: a UL slot has 13 data symbols (14 minus UL control), a DL slot
    # 13 (14 minus DL control) and an S slot 12, over the same number of resource blocks.
    rb = avail_dl / (periods * (13 * n_d + 12 * n_s))
    return n_ul_total, 13 * rb


def mean_ci(values):
    vals = [v for v in values if not math.isnan(v)]
    if not vals:
        return float("nan"), float("nan")
    m = sum(vals) / len(vals)
    if len(vals) < 2:
        return m, float("nan")
    sd = math.sqrt(sum((v - m) ** 2 for v in vals) / (len(vals) - 1))
    half = st.t.ppf(0.975, len(vals) - 1) * sd / math.sqrt(len(vals))
    return m, half


def main():
    d = sys.argv[1]
    thr = float(sys.argv[2]) if len(sys.argv) > 2 else 0.95
    suffix = sys.argv[3] if len(sys.argv) > 3 else ""
    rows = []
    for fp in sorted(glob.glob(os.path.join(d, "*-flows.csv"))):
        sp = fp.replace("-flows.csv", "-slots.csv")
        if os.path.exists(sp):
            rows.append(per_run(fp, sp, thr))
    if not rows:
        sys.exit("no runs found")
    cols = list(rows[0].keys())
    with open(os.path.join(d, f"runs{suffix}.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: (PATTERN_ORDER.index(r["pattern"]) if r["pattern"] in PATTERN_ORDER else 9, r["ai_share"], r["seed"])))

    groups = defaultdict(list)
    for r in rows:
        groups[(r["pattern"], r["ai_share"])].append(r)
    metrics = [c for c in cols if c not in ("pattern", "ai_share", "seed", "n_ue")]
    out = []
    for (p, a), rs in groups.items():
        o = {"pattern": p, "ai_share": a, "n_runs": len(rs)}
        for m in metrics:
            mu, ci = mean_ci([r[m] for r in rs])
            o[m] = mu
            o[m + "_ci"] = ci
        out.append(o)
    out.sort(key=lambda r: (PATTERN_ORDER.index(r["pattern"]) if r["pattern"] in PATTERN_ORDER else 9, r["ai_share"]))
    with open(os.path.join(d, f"summary{suffix}.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0].keys()))
        w.writeheader()
        w.writerows(out)

    print(f"{'pattern':7} {'ai':>4} {'n':>3} {'satDL':>6} {'satUL':>6} {'both':>6} {'phone':>6} {'ai':>6} {'idleDL':>7} {'idleUL':>7} {'cDL':>6} {'cUL':>6} {'oDL':>6} {'oUL':>6}")
    for o in out:
        print(f"{o['pattern']:7} {o['ai_share']:4.2f} {o['n_runs']:3d} {o['sat_dl']:6.2f} {o['sat_ul']:6.2f} {o['sat_both']:6.2f} {o['sat_phone']:6.2f} {o['sat_ai']:6.2f} {o['idle_dl']:7.2f} {o['idle_ul']:7.2f} {o['carried_dl']:6.1f} {o['carried_ul']:6.1f} {o['offered_dl']:6.1f} {o['offered_ul']:6.1f}")


if __name__ == "__main__":
    main()
