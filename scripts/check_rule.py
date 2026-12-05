#!/usr/bin/env python3
"""Compare the capacity rule with simulated satisfaction at every grid point.

Rule: a pattern keeps S >= 95 % iff the offered IP load fits the measured capacity in
both directions, D(a) <= C_DL and U(a) <= C_UL.

Usage: check_rule.py <cap_dl_dir> <cap_ul_dir> <sweep_dir>:<ai_ul_mbps>[:<rate_scale>] [...]
Defaults reproduce the paper: out-of-sample capacity (seeds 11-20) against the main
sweep and the two AI UL rate sensitivity sweeps. The larger cell of the paper is
  check_rule.py results/far_cap_dl results/far_cap_ul results/far_s60:4:0.6
(<rate_scale> multiplies all four offered rates; <ai_ul_mbps> is given before scaling).
"""
import csv
import sys

H = 1228 / 1200  # IP + UDP header overhead for 1200-byte payloads
N = 20
PHONE = (5.0, 0.5)
AI_DL = 0.5


def caps(path, col):
    return {r["pattern"]: float(r[col]) for r in csv.DictReader(open(f"{path}/summary.csv"))}


def main(argv):
    if len(argv) >= 3:
        cap_dl_dir, cap_ul_dir, sweeps = argv[0], argv[1], argv[2:]
    else:
        cap_dl_dir, cap_ul_dir = "results/cap_dl_oos", "results/cap_ul_oos"
        sweeps = ["results/main:4", "results/sens_ul2:2", "results/sens_ul6:6"]
    cdl, cul = caps(cap_dl_dir, "carried_dl"), caps(cap_ul_dir, "carried_ul")
    print("capacity (IP Mbps):", {p: (round(cdl[p], 1), round(cul[p], 1)) for p in cdl})
    for thr in (0.95, 1.0):
        total = agree = 0
        mism = []
        table = {(True, True): 0, (True, False): 0, (False, True): 0, (False, False): 0}
        for spec in sweeps:
            parts = spec.split(":")
            d, u_ai = parts[0], float(parts[1])
            scale = float(parts[2]) if len(parts) > 2 else 1.0
            for r in csv.DictReader(open(f"{d}/summary.csv")):
                a, p = float(r["ai_share"]), r["pattern"]
                D = H * N * scale * ((1 - a) * PHONE[0] + a * AI_DL)
                U = H * N * scale * ((1 - a) * PHONE[1] + a * u_ai)
                pred = D <= cdl[p] and U <= cul[p]
                sim = float(r["sat_both"]) >= thr - 1e-9
                total += 1
                agree += pred == sim
                table[(pred, sim)] += 1
                if pred != sim:
                    mism.append(f"{d} {p} a={a:.2f} S={float(r['sat_both']):.3f} "
                                f"D/C={D / cdl[p]:.2f} U/C={U / cul[p]:.2f}")
        label = "S>=95%" if thr < 1 else "S=100%"
        print(f"{label}: rule agrees at {agree}/{total} points")
        print(f"   rule satisfied: {table[(True, True)]} of {table[(True, True)] + table[(True, False)]} "
              f"points reach the level; rule violated: {table[(False, False)]} of "
              f"{table[(False, False)] + table[(False, True)]} points miss it")
        for m in mism:
            print("   mismatch", m)


if __name__ == "__main__":
    main(sys.argv[1:])
