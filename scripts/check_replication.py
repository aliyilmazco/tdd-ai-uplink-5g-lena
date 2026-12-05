#!/usr/bin/env python3
"""Compare stored result files with a repetition of the same runs (same binary,
arguments and seeds; see scripts/run_replication.sh).

Usage: check_replication.py [<stored_dir>:<rep_dir> ...]

For every run present in both directories it reports whether the per-flow and
per-slot files are byte-identical and, if not, how much the metrics differ.
"""
import filecmp
import glob
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from summarize import per_run  # noqa: E402

DEFAULT = [
    "results/main:results/main_rep",
    "results/far_s60:results/far_s60_rep",
    "results/far_cap_dl:results/far_cap_dl_rep",
    "results/far_cap_ul:results/far_cap_ul_rep",
]
METRICS = ["sat_both", "sat_dl", "sat_ul", "carried_dl", "carried_ul", "idle_dl", "idle_ul"]


def compare(stored, rep, thr=0.95):
    tags = sorted(os.path.basename(p)[: -len("-flows.csv")] for p in glob.glob(os.path.join(rep, "*-flows.csv")))
    tags = [t for t in tags if os.path.exists(os.path.join(stored, t + "-flows.csv"))]
    if not tags:
        print(f"{stored} vs {rep}: no common runs")
        return
    same_flows = same_slots = 0
    run_diff = defaultdict(float)   # metric -> max |difference| over runs
    runs_changed = defaultdict(int)  # metric -> runs where it differs
    pts_a, pts_b = defaultdict(list), defaultdict(list)
    for t in tags:
        fa, fb = (os.path.join(d, t + "-flows.csv") for d in (stored, rep))
        sa, sb = (os.path.join(d, t + "-slots.csv") for d in (stored, rep))
        same_flows += filecmp.cmp(fa, fb, shallow=False)
        same_slots += filecmp.cmp(sa, sb, shallow=False)
        ra, rb = per_run(fa, sa, thr), per_run(fb, sb, thr)
        for m in METRICS:
            d = abs(ra[m] - rb[m])
            run_diff[m] = max(run_diff[m], d)
            runs_changed[m] += d > 1e-12
        key = (ra["pattern"], ra["ai_share"])
        pts_a[key].append(ra)
        pts_b[key].append(rb)
    n = len(tags)
    print(f"\n{stored} vs {rep}: {n} runs, {len(pts_a)} points")
    print(f"  byte-identical flow files: {same_flows}/{n}, slot files: {same_slots}/{n}")
    for m in METRICS:
        pt_max, pt_changed = 0.0, 0
        for key in pts_a:
            ma = sum(r[m] for r in pts_a[key]) / len(pts_a[key])
            mb = sum(r[m] for r in pts_b[key]) / len(pts_b[key])
            pt_max = max(pt_max, abs(ma - mb))
            pt_changed += abs(ma - mb) > 1e-12
        print(f"  {m:11s} runs changed {runs_changed[m]:3d}/{n}, max per-run diff {run_diff[m]:.4f}; "
              f"points changed {pt_changed:2d}/{len(pts_a)}, max per-point diff {pt_max:.4f}")
    # Does the >= 95 % verdict of any point change?
    flips = []
    for key in sorted(pts_a):
        ma = sum(r["sat_both"] for r in pts_a[key]) / len(pts_a[key])
        mb = sum(r["sat_both"] for r in pts_b[key]) / len(pts_b[key])
        if (ma >= 0.95 - 1e-9) != (mb >= 0.95 - 1e-9):
            flips.append(f"{key[0]} a={key[1]:.2f}: stored {ma:.3f}, repeated {mb:.3f}")
    print(f"  points whose S>=95% verdict changes: {len(flips)}")
    for f in flips:
        print("    " + f)


def main(argv):
    for spec in argv or DEFAULT:
        stored, rep = spec.split(":")
        if os.path.isdir(rep):
            compare(stored, rep)
        else:
            print(f"{rep}: not found, skipped")


if __name__ == "__main__":
    main(sys.argv[1:])
