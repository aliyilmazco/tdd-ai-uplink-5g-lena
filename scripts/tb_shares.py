#!/usr/bin/env python3
"""Per-UE resource shares of saturated runs (REVIEW_CHECKS.md, C5).

For every run in <dir> with a transport block trace (<tag>-tb.csv) this writes one row per UE
and direction to <dir>/shares.csv:
  pattern, seed, dir, ue, x_mbps (delivered IP rate), share (fraction of the data resource
  units of that direction allocated to the UE, failed and repeated transmissions included),
  rho_mbps = x_mbps / share (rate the UE would get with all resources of that direction),
  median_mcs.
Only the direction that is saturated in the run is meaningful: DL for runs at share 0 (all
smartphones), UL for runs at share 1 (all AI devices). Both are written; the caller selects.

Usage: tb_shares.py <dir> [<dir> ...]
"""
import csv
import glob
import os
import statistics
import sys
from collections import defaultdict


def one_run(tb_path):
    tag = tb_path[: -len("-tb.csv")]
    flows = list(csv.DictReader(open(tag + "-flows.csv")))
    pattern, seed = flows[0]["pattern"], int(flows[0]["seed"])
    rows = list(csv.DictReader(open(tb_path)))
    rnti_to_ue = {}
    for r in rows:
        if r["dir"] == "DL":
            rnti_to_ue[r["rnti"]] = int(r["ue"])
    ru = {"DL": defaultdict(int), "UL": defaultdict(int)}
    mcs = {"DL": defaultdict(list), "UL": defaultdict(list)}
    for r in rows:
        d = r["dir"]
        ue = int(r["ue"]) if d == "DL" else rnti_to_ue.get(r["rnti"])
        if ue is None:
            raise ValueError(f"{tb_path}: UL RNTI {r['rnti']} has no DL row")
        ru[d][ue] += int(r["num_sym"]) * int(r["rbs"])
        mcs[d][ue].append(int(r["mcs"]))
    x = {(int(f["ue"]), f["dir"]): float(f["thr_mbps"]) for f in flows}
    out = []
    for d in ("DL", "UL"):
        total = sum(ru[d].values())
        for ue in sorted({u for (u, dd) in x if dd == d}):
            share = ru[d][ue] / total if total else 0.0
            xi = x[(ue, d)]
            out.append({
                "pattern": pattern, "seed": seed, "dir": d, "ue": ue,
                "x_mbps": round(xi, 4), "share": round(share, 6),
                "rho_mbps": round(xi / share, 3) if share > 0 else "",
                "median_mcs": statistics.median(mcs[d][ue]) if mcs[d][ue] else "",
            })
    return out


def main():
    for d in sys.argv[1:]:
        rows = []
        for tb in sorted(glob.glob(os.path.join(d, "*-tb.csv"))):
            rows.extend(one_run(tb))
        if not rows:
            print(f"{d}: no traces")
            continue
        with open(os.path.join(d, "shares.csv"), "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        print(f"{d}: {len(rows)} rows")


if __name__ == "__main__":
    main()
