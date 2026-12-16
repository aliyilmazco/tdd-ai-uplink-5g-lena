#!/usr/bin/env python3
"""Print the numbers quoted in the paper from the result files in results/.

Usage: paper_numbers.py            (run from the repository root, after summarize.py)
"""
import csv
import glob
import math
import os
import statistics as st
from collections import defaultdict

R = "results"
PATTERNS = ("DDDSU", "DSUUD", "DSUUU")
H = 1228 / 1200          # IP + UDP header overhead for 1200-byte payloads
N = 20
T95 = {2: 12.706, 3: 4.303, 4: 3.182, 5: 2.776, 6: 2.571, 7: 2.447, 8: 2.365, 9: 2.306, 10: 2.262}


def summ(d, name="summary.csv"):
    return {(r["pattern"], round(float(r["ai_share"]), 2)): {k: (float(v) if k != "pattern" else v) for k, v in r.items()}
            for r in csv.DictReader(open(os.path.join(R, d, name)))}


def runs(d):
    return list(csv.DictReader(open(os.path.join(R, d, "runs.csv"))))


def flows(d):
    out = []
    for p in sorted(glob.glob(os.path.join(R, d, "*-flows.csv"))):
        out += list(csv.DictReader(open(p)))
    return out


def hw(v):
    return T95[len(v)] * st.stdev(v) / math.sqrt(len(v)) if len(v) > 1 else float("nan")


def pct(x):
    return f"{100 * x:.1f}"


def offered(a, scale=1.0, u_ai=4.0):
    return H * N * scale * ((1 - a) * 5.0 + a * 0.5), H * N * scale * ((1 - a) * 0.5 + a * u_ai)


def section(t):
    print(f"\n== {t}")


def main():
    s = summ("main")
    shares = sorted({k[1] for k in s})

    section("Main sweep: satisfied users S (%), 10 seeds")
    for p in PATTERNS:
        print(f"  {p}: " + " ".join(f"{100 * a:.0f}:{pct(s[(p, a)]['sat_both'])}" for a in shares))
    print("  largest 95% half-width:", pct(max(v["sat_both_ci"] for v in s.values())), "points")
    for p in PATTERNS:
        ok = [f"{100 * a:.0f}" for a in shares if s[(p, a)]["sat_both"] >= 0.95 - 1e-9]
        print(f"  {p} reaches S >= 95% at shares: {', '.join(ok)}")
    print("  patterns with S >= 95% per share: " + "; ".join(
        f"{100 * a:.0f}: {'+'.join(p for p in PATTERNS if s[(p, a)]['sat_both'] >= 0.95 - 1e-9) or 'none'}" for a in shares))
    section("Main sweep: per-direction satisfaction S_DL/S_UL (%)")
    for p in PATTERNS:
        print(f"  {p}: " + " ".join(f"{100 * a:.0f}:{100 * s[(p, a)]['sat_dl']:.0f}/{100 * s[(p, a)]['sat_ul']:.0f}" for a in shares))
    print("  largest drop of S_UL between neighbouring grid points: " + "; ".join(
        f"{p} {max((s[(p, a)]['sat_ul'] - s[(p, b)]['sat_ul'], f'{100 * a:.0f}->{100 * b:.0f}') for a, b in zip(shares, shares[1:]))}"
        for p in PATTERNS))

    by = defaultdict(dict)
    for r in runs("main"):
        by[(r["pattern"], round(float(r["ai_share"]), 2))][r["seed"]] = float(r["sat_both"])

    def paired(p, q, a):
        d = [100 * (by[(p, a)][k] - by[(q, a)][k]) for k in sorted(by[(p, a)])]
        return f"{100 * a:.0f}%: {p} - {q} = {st.mean(d):+.1f} +- {hw(d):.1f}"

    section("Seed-paired differences in S (points, 95% half-width)")
    for a in shares:
        ok = [p for p in PATTERNS if s[(p, a)]["sat_both"] >= 0.95 - 1e-9]
        if len(ok) == 2:
            print("  both reach 95% at " + paired(ok[0], ok[1], a))
    for a in (0.1, 0.2, 0.25):
        print("  crossover check at " + paired("DSUUD", "DDDSU", a))

    fm = flows("main")
    r0 = [float(f["delivered_ratio"]) for f in fm if f["pattern"] == "DSUUD" and float(f["ai_share"]) == 0 and f["dir"] == "DL"]
    print(f"  DSUUD without AI devices: DL flows deliver {pct(min(r0))}-{pct(max(r0))}% of their bytes")
    d0, u0 = offered(0)
    print(f"  offered IP load without AI devices: DL {d0:.1f}, UL {u0:.1f} Mbps; with only AI devices: DL {offered(1)[0]:.1f}, UL {offered(1)[1]:.1f}")

    section("Idle data resources (%), DL / UL, and empty UL slots")
    for p in PATTERNS:
        print(f"  {p} idle DL: " + " ".join(f"{100 * a:.0f}:{pct(s[(p, a)]['idle_dl'])}" for a in shares))
        print(f"  {p} idle UL: " + " ".join(f"{100 * a:.0f}:{pct(s[(p, a)]['idle_ul'])}" for a in shares))
        print(f"  {p} UL slots without any allocation: " + " ".join(f"{100 * a:.0f}:{pct(s[(p, a)]['empty_ul_slots'])}" for a in shares))

    section("Carried cell traffic (Mbps, IP level)")
    for p in PATTERNS:
        print(f"  {p}: " + " ".join(f"{100 * a:.0f}:{s[(p, a)]['carried_total']:.1f}" for a in shares))
    best = [max(s[(p, a)]["carried_total"] for p in PATTERNS) for a in shares]
    off = [sum(offered(a)) for a in shares]
    print("  best pattern per share: " + " ".join(f"{b:.1f}" for b in best))
    print("  offered (IP): " + " ".join(f"{o:.1f}" for o in off))
    print(f"  DSUUU / DDDSU carried traffic with only AI devices: {s[('DSUUU', 1.0)]['carried_total'] / s[('DDDSU', 1.0)]['carried_total']:.2f}")

    section("Delays in the main sweep (ms)")
    uns = sorted(float(f["mean_delay_ms"]) for f in fm if float(f["delivered_ratio"]) < 0.95)
    sat = sorted(float(f["mean_delay_ms"]) for f in fm if float(f["delivered_ratio"]) >= 0.95)
    q = lambda v, x: v[int(x * (len(v) - 1))]
    print(f"  unsatisfied flows ({len(uns)}): median {st.median(uns):.0f}, 90th percentile {q(uns, 0.9):.0f}, max {uns[-1]:.0f}")
    print(f"  satisfied flows ({len(sat)}): median {st.median(sat):.1f}, 99th percentile {q(sat, 0.99):.0f}, max {sat[-1]:.0f}")
    light = [1 - float(f["delivered_ratio"]) for f in fm if float(f["delivered_ratio"]) >= 0.99]
    print(f"  bytes not delivered by flows that deliver at least 99%: mean {100 * st.mean(light):.2f}%")

    section("Capacity (seeds 11-20, IP Mbps) and the rule")
    cd, cu = summ("cap_dl_oos"), summ("cap_ul_oos")
    cap = {}
    for p, nd, nu in (("DDDSU", 4, 1), ("DSUUD", 3, 2), ("DSUUU", 2, 3)):
        c = (cd[(p, 0.0)]["carried_dl"], cd[(p, 0.0)]["carried_dl_ci"], cu[(p, 1.0)]["carried_ul"], cu[(p, 1.0)]["carried_ul_ci"])
        cap[p] = (c[0], c[2])
        lo = max(0.0, (5.0 - c[0] / (H * N)) / 4.5)
        hi = min(1.0, (c[2] / (H * N) - 0.5) / 3.5)
        fit = [x for x in range(101) if offered(x / 100)[0] <= c[0] and offered(x / 100)[1] <= c[2]]
        print(f"  {p}: C_DL {c[0]:.1f} +- {c[1]:.1f}, C_UL {c[2]:.1f} +- {c[3]:.1f}; per data slot DL {c[0] / nd:.1f}, UL {c[2] / nu:.1f}; "
              f"rule holds for shares {fit[0]}-{fit[-1]}% (exact bounds {100 * lo:.1f}-{100 * hi:.1f}%)")
    print(f"  DDDSU without AI devices: DL load / capacity = {offered(0)[0] / cap['DDDSU'][0]:.2f}")
    print(f"  DDDSU at 25%: UL load / capacity = {offered(0.25)[1] / cap['DDDSU'][1]:.2f}")
    table = defaultdict(int)
    zones = defaultdict(list)
    for d, u_ai in (("main", 4.0), ("sens_ul2", 2.0), ("sens_ul6", 6.0)):
        for (p, a), r in summ(d).items():
            D, U = offered(a, 1.0, u_ai)
            x = max(D / cap[p][0], U / cap[p][1])
            table[(x <= 1, r["sat_both"] >= 0.95 - 1e-9)] += 1
            zones["below 0.80" if x < 0.8 else ("0.80-1.00" if x <= 1 else "above 1.00")].append(r["sat_both"])
    tot = sum(table.values())
    print(f"  rule vs simulation over {tot} points: agree at {table[(True, True)] + table[(False, False)]}; "
          f"rule satisfied {table[(True, True)] + table[(True, False)]} (reach 95%: {table[(True, True)]}), "
          f"rule violated {table[(False, False)] + table[(False, True)]} (miss 95%: {table[(False, False)]})")
    for z, v in zones.items():
        print(f"  load/capacity of the tighter direction {z}: {len(v)} points, S from {pct(min(v))} to {pct(max(v))}%")

    section("Per-UE saturation rates in the capacity runs (slowest / fastest UE of a run)")
    for d, dr in (("cap_dl_oos", "DL"), ("cap_ul_oos", "UL"), ("far_cap_dl", "DL"), ("far_cap_ul", "UL")):
        per = defaultdict(list)
        for f in flows(d):
            if f["dir"] == dr:
                per[(f["pattern"], f["seed"])].append(float(f["thr_mbps"]))
        ratio = [min(v) / max(v) for v in per.values()]
        print(f"  {d}: median {st.median(ratio):.2f}, range {min(ratio):.2f}-{max(ratio):.2f}")

    section("OFDMA PF vs TDMA PF, DDDSU without AI devices, 10 seeds")
    o = summ("sched_ofdma")[("DDDSU", 0.0)]
    t = s[("DDDSU", 0.0)]
    print(f"  OFDMA PF: carried DL {o['carried_dl']:.1f} +- {o['carried_dl_ci']:.2f} Mbps, idle DL {pct(o['idle_dl'])}%, S {pct(o['sat_both'])}%")
    print(f"  TDMA PF : carried DL {t['carried_dl']:.1f} +- {t['carried_dl_ci']:.1f} Mbps, idle DL {pct(t['idle_dl'])}%, S {pct(t['sat_both'])}%")

    section("Larger cell (20-250 m)")
    fd, fu = summ("far_cap_dl"), summ("far_cap_ul")
    fcap = {}
    for p in PATTERNS:
        c = (fd[(p, 0.0)]["carried_dl"], fd[(p, 0.0)]["carried_dl_ci"], fu[(p, 1.0)]["carried_ul"], fu[(p, 1.0)]["carried_ul_ci"])
        fcap[p] = (c[0], c[2])
        print(f"  {p}: C_DL {c[0]:.1f} +- {c[1]:.1f}, C_UL {c[2]:.1f} +- {c[3]:.1f}; change vs baseline DL {100 * (c[0] / cap[p][0] - 1):.0f}%, UL {100 * (c[2] / cap[p][1] - 1):.0f}%")
    for p in PATTERNS:
        # shares (in whole percent) at which the scaled offer fits both capacities
        fit = [x for x in range(101) if offered(x / 100, 0.6)[0] <= fcap[p][0] and offered(x / 100, 0.6)[1] <= fcap[p][1]]
        print(f"  rates x0.6, {p}: rule holds for shares {fit[0]}-{fit[-1]}%")
    full = summ("far")
    fs = sorted({k[1] for k in full})
    print("  full offered rates (5 seeds), S (%): " + "; ".join(
        f"{p} " + " ".join(f"{100 * a:.0f}:{100 * full[(p, a)]['sat_both']:.0f}" for a in fs) for p in PATTERNS))
    print(f"  full offered rates: highest S of any point {pct(max(v['sat_both'] for v in full.values()))}%")
    # results/far_s60 also holds DDSUU and 7:3 runs (seeds 6-10); the paper uses the three main patterns
    f6 = {k: v for k, v in summ("far_s60").items() if k[0] in PATTERNS}
    s6 = sorted({k[1] for k in f6})
    for p in PATTERNS:
        print(f"  rates x0.6, {p} S: " + " ".join(f"{100 * a:.0f}:{100 * f6[(p, a)]['sat_both']:.0f}" for a in s6))
    print("  rates x0.6, largest 95% half-width:", pct(max(v["sat_both_ci"] for v in f6.values())), "points",
          f"({'/'.join(str(n) for n in sorted({int(v['n_runs']) for v in f6.values()}))} seeds per point)")
    print("  rates x0.6, patterns with S >= 95% per share: " + "; ".join(
        f"{100 * a:.0f}: {'+'.join(p for p in PATTERNS if f6[(p, a)]['sat_both'] >= 0.95 - 1e-9) or 'none'}" for a in s6))
    print("  rates x0.6, best pattern per share: " + "; ".join(
        f"{100 * a:.0f}: {max(PATTERNS, key=lambda p: f6[(p, a)]['sat_both'])} {100 * max(f6[(p, a)]['sat_both'] for p in PATTERNS):.0f}" for a in s6))
    ok = {k for k in f6 if offered(k[1], 0.6)[0] <= fcap[k[0]][0] and offered(k[1], 0.6)[1] <= fcap[k[0]][1]}
    reach = {k for k in f6 if f6[k]["sat_both"] >= 0.95 - 1e-9}
    print(f"  rule satisfied at {len(ok)} of {len(f6)} points, of which {len(ok & reach)} reach 95%; rule violated at {len(f6) - len(ok)}, of which {len(set(f6) - ok - reach)} miss 95%")
    miss = sorted(ok - reach)
    lim_ul = [k for k in miss if f6[k]["sat_ul"] < f6[k]["sat_dl"]]
    lim_dl = [k for k in miss if f6[k]["sat_dl"] < f6[k]["sat_ul"]]
    print(f"  rule satisfied but S < 95%: {len(miss)} points; UL is the weaker direction at {len(lim_ul)} "
          f"(idle UL {pct(min(f6[k]['idle_ul'] for k in lim_ul))}-{pct(max(f6[k]['idle_ul'] for k in lim_ul))}%, "
          f"UL load / C_UL {min(offered(k[1], 0.6)[1] / fcap[k[0]][1] for k in lim_ul):.2f}-{max(offered(k[1], 0.6)[1] / fcap[k[0]][1] for k in lim_ul):.2f}), "
          f"DL at {len(lim_dl)} (idle DL {pct(min(f6[k]['idle_dl'] for k in lim_dl))}-{pct(max(f6[k]['idle_dl'] for k in lim_dl))}%, "
          f"DL load / C_DL {min(offered(k[1], 0.6)[0] / fcap[k[0]][0] for k in lim_dl):.2f}-{max(offered(k[1], 0.6)[0] / fcap[k[0]][0] for k in lim_dl):.2f})")
    cnt = defaultdict(list)
    for f in flows("far_s60"):
        k = (f["pattern"], round(float(f["ai_share"]), 2))
        if k in ok and float(f["delivered_ratio"]) < 0.95:
            cnt[(f["class"], f["dir"])].append(float(f["dist_m"]))
    print(f"  unsatisfied flows at the {len(ok)} rule-satisfying points: {sum(len(v) for v in cnt.values())}: " + ", ".join(
        f"{len(v)} {c} {d} ({min(v):.0f}-{max(v):.0f} m)" for (c, d), v in sorted(cnt.items(), key=lambda kv: -len(kv[1]))))
    print("  at 50%: " + ", ".join(f"{p} S {100 * f6[(p, 0.5)]['sat_both']:.0f}% (idle UL {pct(f6[(p, 0.5)]['idle_ul'])}%)" for p in PATTERNS))

    section("Sensitivity")
    t90 = summ("main", "summary_thr90.csv")
    for p, a in (("DSUUD", 0.0), ("DSUUU", 0.4), ("DSUUD", 0.8), ("DDDSU", 0.3), ("DDDSU", 0.25)):
        print(f"  90% threshold, {p} at {100 * a:.0f}%: S {pct(t90[(p, a)]['sat_both'])}% (95% threshold: {pct(s[(p, a)]['sat_both'])}%)")
    for d in ("sens_ul2", "sens_ul6"):
        x = summ(d)
        for p in PATTERNS:
            print(f"  {d} {p}: " + " ".join(f"{100 * a:.0f}:{pct(x[(p, a)]['sat_both'])}" for a in sorted({k[1] for k in x})))

    if os.path.exists(os.path.join(R, "nr", "summary.csv")):
        nd, nu = summ("nr_cap_dl"), summ("nr_cap_ul")
        ns = {k: v for k, v in summ("nr").items() if k[0] in PATTERNS}
        section("NR error model (ns3::NrEesmIrT2), capacity on seeds 11-20 and sweep "
                f"({'/'.join(str(n) for n in sorted({int(v['n_runs']) for v in ns.values()}))} seeds per point)")
        ncap = {}
        for p, a_dl, a_ul in (("DDDSU", 4, 1), ("DSUUD", 3, 2), ("DSUUU", 2, 3)):
            c = (nd[(p, 0.0)]["carried_dl"], nd[(p, 0.0)]["carried_dl_ci"], nu[(p, 1.0)]["carried_ul"], nu[(p, 1.0)]["carried_ul_ci"])
            ncap[p] = (c[0], c[2])
            print(f"  {p}: C_DL {c[0]:.1f} +- {c[1]:.1f}, C_UL {c[2]:.1f} +- {c[3]:.1f}; per data slot DL {c[0] / a_dl:.1f}, UL {c[2] / a_ul:.1f}; "
                  f"vs default model DL {100 * (c[0] / cap[p][0] - 1):+.0f}%, UL {100 * (c[2] / cap[p][1] - 1):+.0f}%")
        for p in PATTERNS:
            print(f"  {p} S: " + " ".join(f"{100 * a:.0f}:{pct(ns[(p, a)]['sat_both'])}" for a in sorted({k[1] for k in ns})))
        tab = defaultdict(int)
        for (p, a), r in ns.items():
            D, U = offered(a)
            tab[(D <= ncap[p][0] and U <= ncap[p][1], r["sat_both"] >= 0.95 - 1e-9)] += 1
        print(f"  rule vs simulation over {sum(tab.values())} points: agree at {tab[(True, True)] + tab[(False, False)]}; "
              f"rule satisfied {tab[(True, True)] + tab[(True, False)]} (reach 95%: {tab[(True, True)]}), "
              f"rule violated {tab[(False, False)] + tab[(False, True)]} (miss 95%: {tab[(False, False)]})")

    for title, name in (("Scheduler trace, written by scripts/run_scheduler_check.sh", "sched_trace/summary.txt"),
                        ("Repeatability, written by scripts/run_replication.sh", "replication.txt")):
        path = os.path.join(R, name)
        if os.path.exists(path):
            section(f"{title} ({path})")
            print("".join("  " + line for line in open(path)).rstrip())


if __name__ == "__main__":
    main()
