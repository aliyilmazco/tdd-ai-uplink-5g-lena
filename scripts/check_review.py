#!/usr/bin/env python3
"""Evaluate the checks added after peer review (REVIEW_CHECKS.md, C1-C9).

Run after scripts/run_review_checks.sh and scripts/tb_shares.py. It (re)writes the summaries
of the directories it reads and prints one report.

Usage: check_review.py [section ...]   (sections: c1 c2 c3 c4 c5 c6 c7 c8 c9; default all)
"""
import csv
import glob
import math
import os
import re
import statistics
import subprocess
import sys
from collections import defaultdict
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from summarize import mean_ci  # noqa: E402

H = 1228 / 1200
PY = sys.executable  # the interpreter running this script
BASE = ["DDDSU", "DSUUD", "DSUUU"]
RULE_TIME = datetime(2026, 12, 1, 16, 59, 24)  # commit with the first draft of the rule
# fraction of the period that carries DL / UL data
FRAC = {"DDDSU": (0.8, 0.2), "DSUUD": (0.6, 0.4), "DSUUU": (0.4, 0.6), "DDSUU": (0.6, 0.4),
        "DDDDDDSUUU": (0.7, 0.3)}


def summarize(d):
    subprocess.run([PY, "scripts/summarize.py", d], check=True, capture_output=True)
    return list(csv.DictReader(open(f"{d}/summary.csv")))


def runs(d):
    return list(csv.DictReader(open(f"{d}/runs.csv")))


def caps(dl_dir, ul_dir):
    dl = {r["pattern"]: (float(r["carried_dl"]), float(r["carried_dl_ci"])) for r in summarize(dl_dir)}
    ul = {r["pattern"]: (float(r["carried_ul"]), float(r["carried_ul_ci"])) for r in summarize(ul_dir)}
    return dl, ul


def base_caps():
    """Out-of-sample capacities (seeds 11-20) of all five patterns in the baseline cell."""
    dl, ul = caps("results/cap_dl_oos", "results/cap_ul_oos")
    ndl, nul = caps("results/cap_dl_new", "results/cap_ul_new")
    dl.update(ndl)
    ul.update(nul)
    return dl, ul


def fmt_caps(dl, ul):
    return ", ".join(f"{p} {dl[p][0]:.1f}±{dl[p][1]:.1f} / {ul[p][0]:.1f}±{ul[p][1]:.1f}" for p in dl)


def adequacy(summary, thr=0.95):
    out = defaultdict(list)
    for r in summary:
        if float(r["sat_both"]) >= thr - 1e-9:
            out[r["pattern"]].append(float(r["ai_share"]))
    return {p: ",".join(f"{a * 100:.0f}" for a in sorted(v)) for p, v in out.items()}


def s_table(summary, patterns=None):
    by = defaultdict(dict)
    for r in summary:
        by[r["pattern"]][float(r["ai_share"])] = (float(r["sat_both"]), float(r["sat_both_ci"]))
    shares = sorted({a for p in by for a in by[p]})
    pats = patterns or [p for p in ["DDDSU", "DSUUD", "DSUUU", "DDSUU", "DDDDDDSUUU"] if p in by]
    lines = ["   share  " + "  ".join(f"{p:>12}" for p in pats)]
    for a in shares:
        cells = []
        for p in pats:
            if a in by[p]:
                m, ci = by[p][a]
                cells.append(f"{m * 100:6.1f}±{(ci if not math.isnan(ci) else 0) * 100:4.1f}")
            else:
                cells.append(" " * 12)
        lines.append(f"   {a * 100:5.0f}  " + "  ".join(f"{c:>12}" for c in cells))
    return "\n".join(lines)


def rule_check(summary, cdl, cul, thr=0.95, label=""):
    agree = total = 0
    mism = []
    for r in summary:
        p = r["pattern"]
        if p not in cdl:
            continue
        D, U = H * float(r["offered_dl"]), H * float(r["offered_ul"])
        pred = D <= cdl[p] and U <= cul[p]
        sim = float(r["sat_both"]) >= thr - 1e-9
        total += 1
        agree += pred == sim
        if pred != sim:
            mism.append(f"{p} a={float(r['ai_share']):.2f} S={float(r['sat_both']) * 100:.1f} "
                        f"D/C={D / cdl[p]:.2f} U/C={U / cul[p]:.2f} rule={'yes' if pred else 'no'}")
    print(f"   rule {label}: agrees at {agree}/{total} points")
    for m in mism:
        print("      mismatch", m)
    return agree, total


def util_rows(summary, cdl, cul):
    out = []
    for r in summary:
        p = r["pattern"]
        if p not in cdl:
            continue
        D, U = H * float(r["offered_dl"]), H * float(r["offered_ul"])
        out.append((max(D / cdl[p], U / cul[p]), float(r["sat_both"]), p, float(r["ai_share"])))
    return out


def headroom_report(name, rows):
    rows = sorted(rows)
    below = [s for u, s, *_ in rows if u <= 0.8]
    mid = [s for u, s, *_ in rows if 0.8 < u <= 1.0]
    above = [s for u, s, *_ in rows if u > 1.0]
    miss95 = [u for u, s, *_ in rows if s < 0.95 - 1e-9]
    miss100 = [u for u, s, *_ in rows if s < 1 - 1e-9]
    print(f"   {name}: load<=80%: {len(below)} points, S min {min(below) * 100:.1f}; "
          f"80-100%: {len(mid)} points, S {min(mid) * 100:.1f}-{max(mid) * 100:.1f}; "
          f">100%: {len(above)} points, S max {max(above) * 100:.1f}")
    print(f"      lowest load with S<95%: {min(miss95):.2f}; lowest load with S<100%: {min(miss100):.2f}")


def c1_c2():
    print("C1/C2. DDSUU and 7:3 patterns")
    base_dl, base_ul = caps("results/cap_dl_oos", "results/cap_ul_oos")
    new_dl, new_ul = caps("results/cap_dl_new", "results/cap_ul_new")
    kd = sum(FRAC[p][0] * base_dl[p][0] for p in BASE) / sum(FRAC[p][0] ** 2 for p in BASE)
    ku = sum(FRAC[p][1] * base_ul[p][0] for p in BASE) / sum(FRAC[p][1] ** 2 for p in BASE)
    print(f"   measured capacity (seeds 11-20): {fmt_caps(new_dl, new_ul)}")
    for p in new_dl:
        pd, pu = kd * FRAC[p][0], ku * FRAC[p][1]
        print(f"   {p}: predicted {pd:.1f} / {pu:.1f}, measured/predicted "
              f"{new_dl[p][0] / pd:.3f} / {new_ul[p][0] / pu:.3f}")
    main = summarize("results/main")
    s_dd, s_73 = summarize("results/p_ddsuu"), summarize("results/p_73")
    print(s_table(main + s_dd + s_73, ["DSUUD", "DDSUU", "DDDDDDSUUU"]))
    print("   adequate (S>=95%):", adequacy(main + s_dd + s_73))
    # seed-paired difference DDSUU - DSUUD
    rd = {(float(r["ai_share"]), r["seed"]): float(r["sat_both"]) for r in runs("results/p_ddsuu")}
    rm = {(float(r["ai_share"]), r["seed"]): float(r["sat_both"]) for r in runs("results/main") if r["pattern"] == "DSUUD"}
    worst = (0, 0, 0)
    for a in sorted({k[0] for k in rd}):
        diffs = [rd[k] - rm[k] for k in rd if k[0] == a and k in rm]
        m, ci = mean_ci(diffs)
        if abs(m) >= abs(worst[1]):
            worst = (a, m, ci)
    print(f"   DDSUU - DSUUD, seed-paired: largest mean difference {worst[1] * 100:+.1f}±{worst[2] * 100:.1f} "
          f"points at a={worst[0] * 100:.0f}%")
    cdl_pred = {p: kd * FRAC[p][0] for p in new_dl}
    cul_pred = {p: ku * FRAC[p][1] for p in new_dl}
    rule_check(s_dd + s_73, cdl_pred, cul_pred, label="with predicted capacities (no run of the pattern)")
    rule_check(s_dd + s_73, {p: v[0] for p, v in new_dl.items()}, {p: v[0] for p, v in new_ul.items()},
               label="with measured capacities")
    rows = util_rows(s_73, {p: v[0] for p, v in new_dl.items()}, {p: v[0] for p, v in new_ul.items()})
    print("   7:3 load (max D/C, U/C) and S:", ", ".join(f"{a * 100:.0f}%: {u:.2f}/{s * 100:.1f}"
                                                    for u, s, p, a in sorted(rows, key=lambda x: x[3])))
    print()


def c3():
    print("C3. On-off traffic (mean rates as CBR, duty 0.5)")
    cdl, cul = base_caps()
    cdl = {p: v[0] for p, v in cdl.items()}
    cul = {p: v[0] for p, v in cul.items()}
    main = summarize("results/main") + summarize("results/p_ddsuu") + summarize("results/p_73")
    for d, name in (("results/onoff50", "on-off 50/50 ms (10 seeds)"), ("results/onoff500", "on-off 500/500 ms (5 seeds)")):
        s = summarize(d)
        print(f"   {name}")
        print(s_table(s))
        print("   adequate:", adequacy(s))
        rule_check(s, cdl, cul, label=name)
        headroom_report(name, util_rows(s, cdl, cul))
        print()
    print("   CBR adequate:", adequacy(main))
    headroom_report("CBR (main grid)", util_rows(main, cdl, cul))
    rule_check(main, cdl, cul, label="CBR (main grid, five patterns)")
    # delay comparison from flows: mean delay of satisfied flows per traffic type
    # (five patterns in every case; under CBR the two extra ones are in their own directories)
    for d, dirs in (("CBR", ("results/main", "results/p_ddsuu", "results/p_73")),
                    ("results/onoff50", ("results/onoff50",)), ("results/onoff500", ("results/onoff500",))):
        sat_delay = []
        for fp in (f for x in dirs for f in glob.glob(f"{x}/*-flows.csv")):
            for f in csv.DictReader(open(fp)):
                if float(f["delivered_ratio"]) >= 0.95:
                    sat_delay.append(float(f["mean_delay_ms"]))
        sat_delay.sort()
        q = lambda x: sat_delay[int(x * (len(sat_delay) - 1))]
        print(f"   {d}: satisfied flows' mean delay median {q(0.5):.1f} ms, 95th pct {q(0.95):.1f} ms, max {sat_delay[-1]:.1f} ms")
    print()


def c4():
    print("C4. Larger cell, 10 seeds")
    s_all = summarize("results/far_s60")
    extra = sorted({(r["pattern"], int(r["n_runs"])) for r in s_all if r["pattern"] not in BASE})
    print(f"   extra patterns (seeds 6-10 only): {extra}")
    s = [r for r in s_all if r["pattern"] in BASE]
    n = {int(r["n_runs"]) for r in s}
    print(f"   runs per point: {n}")
    print(s_table(s))
    print("   adequate:", adequacy(s))
    print(f"   largest 95% half-width of S: {max(float(r['sat_both_ci']) for r in s) * 100:.1f} points")
    cdl, cul = caps("results/far_cap_dl", "results/far_cap_ul")
    rule_check(s, {p: v[0] for p, v in cdl.items()}, {p: v[0] for p, v in cul.items()}, label="(paper's rule, far capacities)")
    print()


def load_rho(dirs):
    rho = {}
    for d, direction in dirs:
        for r in csv.DictReader(open(f"{d}/shares.csv")):
            if r["dir"] == direction and r["rho_mbps"]:
                rho[(r["pattern"], int(r["seed"]), direction, int(r["ue"]))] = float(r["rho_mbps"])
    return rho


def per_user_costs(sweep_dir, rho):
    """Per run: cost in DL and UL = sum_i H r_i / rho_i, and simulated S."""
    out = []
    for fp in sorted(glob.glob(f"{sweep_dir}/*-flows.csv")):
        flows = list(csv.DictReader(open(fp)))
        p, a, seed = flows[0]["pattern"], float(flows[0]["ai_share"]), int(flows[0]["seed"])
        cost = {"DL": 0.0, "UL": 0.0}
        ok = True
        for f in flows:
            k = (p, seed, f["dir"], int(f["ue"]))
            if k not in rho:
                ok = False
                break
            cost[f["dir"]] += H * float(f["offered_mbps"]) / rho[k]
        if ok:
            out.append((p, a, seed, cost["DL"], cost["UL"]))
    return out


def c5():
    print("C5. Per-user resource-cost rule")
    # channel identity: per-UE median MCS of the sweep run vs the saturated runs, same seed
    ch = {}
    for r in csv.DictReader(open("results/chan_check/shares.csv")):
        ch[(int(r["seed"]), r["dir"], int(r["ue"]))] = r["median_mcs"]
    sat = {}
    for d, direction in (("results/far_sat_tb_dl", "DL"), ("results/far_sat_tb_ul", "UL")):
        for r in csv.DictReader(open(f"{d}/shares.csv")):
            if r["pattern"] == "DSUUD" and r["dir"] == direction:
                sat[(int(r["seed"]), direction, int(r["ue"]))] = r["median_mcs"]
    same = sum(1 for k in ch if k in sat and ch[k] != "" and float(ch[k]) == float(sat[k]))
    comparable = sum(1 for k in ch if k in sat and ch[k] != "")
    diffs = [abs(float(ch[k]) - float(sat[k])) for k in ch if k in sat and ch[k] != ""]
    print(f"   channel check (larger cell, DSUUD, seeds 1-2): per-UE median MCS equal for {same}/{comparable} "
          f"UE-directions, largest difference {max(diffs) if diffs else float('nan')}")
    for cell, sweeps, satdirs, capdirs in (
        ("baseline", [("results/main", 4), ("results/sens_ul2", 2), ("results/sens_ul6", 6)],
         [("results/sat_tb_dl", "DL"), ("results/sat_tb_ul", "UL")], ("results/cap_dl_oos", "results/cap_ul_oos")),
        ("larger", [("results/far_s60", 2.4)],
         [("results/far_sat_tb_dl", "DL"), ("results/far_sat_tb_ul", "UL")], ("results/far_cap_dl", "results/far_cap_ul")),
        ("baseline, NR error model (C10)", [("results/nr", 4)],
         [("results/nr_sat_tb_dl", "DL"), ("results/nr_sat_tb_ul", "UL")], ("results/nr_cap_dl", "results/nr_cap_ul")),
    ):
        if not os.path.exists(f"{satdirs[0][0]}/shares.csv"):
            print(f"   {cell}: no saturated trace yet")
            continue
        rho = load_rho(satdirs)
        # spread of rho across UEs
        spread = defaultdict(list)
        for (p, seed, direction, ue), v in rho.items():
            spread[(p, seed, direction)].append(v)
        ratios = defaultdict(list)
        for (p, seed, direction), v in spread.items():
            ratios[direction].append(min(v) / max(v))
        print(f"   {cell} cell: min/max full-resource rate per run, median over runs: "
              f"DL {statistics.median(ratios['DL']):.3f}, UL {statistics.median(ratios['UL']):.3f}")
        cdl, cul = caps(*capdirs)
        cdl = {p: v[0] for p, v in cdl.items()}
        cul = {p: v[0] for p, v in cul.items()}
        pts_sum = [0, 0]
        pts_pu = [0, 0]
        pts_pu_mean = [0, 0]
        run_pu = [0, 0]
        run_conf = defaultdict(int)  # (rule, holds, S>=95%) -> runs
        table = defaultdict(int)
        margin = []  # per run: (larger of the DL and UL per-user cost, simulated S)
        for sweep, _ in sweeps:
            summ = {(r["pattern"], float(r["ai_share"])): r for r in summarize(sweep)}
            costs = per_user_costs(sweep, rho)
            rr = {(r["pattern"], float(r["ai_share"]), int(r["seed"])): float(r["sat_both"]) for r in runs(sweep)}
            for r in runs(sweep):
                p = r["pattern"]
                if p not in cdl:
                    continue
                D, U = H * float(r["offered_dl"]), H * float(r["offered_ul"])
                run_conf[("paper", D <= cdl[p] and U <= cul[p], float(r["sat_both"]) >= 0.95 - 1e-9)] += 1
            bypoint = defaultdict(list)
            for p, a, seed, cd, cu in costs:
                if p not in cdl:
                    continue
                bypoint[(p, a)].append((seed, cd, cu))
                pred = cd <= 1 and cu <= 1
                sim = rr[(p, a, seed)] >= 0.95 - 1e-9
                margin.append((max(cd, cu), rr[(p, a, seed)]))
                run_pu[0] += pred == sim
                run_pu[1] += 1
                run_conf[("per-user", pred, sim)] += 1
            for (p, a), r in summ.items():
                if p not in cdl:
                    continue
                sim = float(r["sat_both"]) >= 0.95 - 1e-9
                D, U = H * float(r["offered_dl"]), H * float(r["offered_ul"])
                pred_sum = D <= cdl[p] and U <= cul[p]
                pts_sum[0] += pred_sum == sim
                pts_sum[1] += 1
                lst = bypoint.get((p, a), [])
                if not lst:
                    continue
                # point verdict: the rule holds in every seed of the point
                pred_pu = all(cd <= 1 and cu <= 1 for _, cd, cu in lst)
                pts_pu[0] += pred_pu == sim
                pts_pu[1] += 1
                mcd = sum(cd for _, cd, _ in lst) / len(lst)
                mcu = sum(cu for _, _, cu in lst) / len(lst)
                pred_mean = mcd <= 1 and mcu <= 1
                pts_pu_mean[0] += pred_mean == sim
                pts_pu_mean[1] += 1
                table[(pred_sum, pred_pu, sim)] += 1
        print(f"   {cell} cell: paper's rule agrees at {pts_sum[0]}/{pts_sum[1]} points; per-user rule "
              f"(holds in every seed) at {pts_pu[0]}/{pts_pu[1]}; per-user rule on the seed-mean cost at "
              f"{pts_pu_mean[0]}/{pts_pu_mean[1]}; per run {run_pu[0]}/{run_pu[1]}")
        for rule in ("paper", "per-user"):
            c = {k[1:]: v for k, v in run_conf.items() if k[0] == rule}
            print(f"      per run, {rule} rule: says adequate in {c.get((True, True), 0) + c.get((True, False), 0)} runs, "
                  f"{c.get((True, True), 0)} reach 95%; says inadequate in "
                  f"{c.get((False, True), 0) + c.get((False, False), 0)}, {c.get((False, True), 0)} reach 95%")
        low = [s for c, s in margin if c <= 0.9]
        missed = sorted({round(s * 100, 1) for c, s in margin if c > 1 and s >= 0.95 - 1e-9})
        print(f"      per run, per-user cost <= 0.9: {len(low)} runs, {sum(s >= 0.95 - 1e-9 for s in low)} reach 95%; "
              f"S of the runs it calls inadequate that reach 95%: {missed}")
        for k in sorted(table):
            print(f"      paper={'yes' if k[0] else 'no '} per-user={'yes' if k[1] else 'no '} "
                  f"simulated>=95%={'yes' if k[2] else 'no '}: {table[k]} points")
    print()


def c6():
    print("C6. When each point of the 74-of-75 agreement was simulated")
    blocks = {}
    for d in ("results/main", "results/sens_ul2", "results/sens_ul6"):
        cur = None
        for line in open(f"{d}/sweep.log"):
            m = re.match(r"# start (\S+ \S+)", line)
            if m:
                cur = datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S")
                continue
            m = re.match(r"(\S+)_a(\S+)_s(\d+) rc=0", line)
            if m and cur:
                blocks[(d, m.group(1), float(m.group(2)))] = min(cur, blocks.get((d, m.group(1), float(m.group(2))), cur))
    cdl, cul = caps("results/cap_dl_oos", "results/cap_ul_oos")
    cdl = {p: v[0] for p, v in cdl.items()}
    cul = {p: v[0] for p, v in cul.items()}
    groups = defaultdict(lambda: [0, 0])
    for d in ("results/main", "results/sens_ul2", "results/sens_ul6"):
        for r in summarize(d):
            p, a = r["pattern"], float(r["ai_share"])
            t = blocks[(d, p, a)]
            after = t > RULE_TIME
            D, U = H * float(r["offered_dl"]), H * float(r["offered_ul"])
            pred = D <= cdl[p] and U <= cul[p]
            sim = float(r["sat_both"]) >= 0.95 - 1e-9
            g = "run after the rule was written" if after else "run before the rule was written"
            groups[g][0] += pred == sim
            groups[g][1] += 1
    for g, (a, t) in groups.items():
        print(f"   {g}: rule agrees at {a}/{t}")
    nr = summarize("results/nr")
    nrdl, nrul = caps("results/nr_cap_dl", "results/nr_cap_ul")
    print("   NR error model check (run 2026-12-05):")
    rule_check([r for r in nr if int(r["n_runs"]) >= 1], {p: v[0] for p, v in nrdl.items()},
               {p: v[0] for p, v in nrul.items()}, label="NR, all points now in results/nr")
    print()


def c7():
    print("C7. NR error model on the full grid")
    nr = summarize("results/nr")
    print(f"   runs per point: {sorted({int(r['n_runs']) for r in nr})}")
    print(s_table(nr))
    print("   adequate:", adequacy(nr))
    nrdl, nrul = caps("results/nr_cap_dl", "results/nr_cap_ul")
    print(f"   NR capacity (seeds 11-20): {fmt_caps(nrdl, nrul)}")
    rule_check(nr, {p: v[0] for p, v in nrdl.items()}, {p: v[0] for p, v in nrul.items()}, label="NR")
    for r in nr:
        if r["pattern"] == "DDDSU" and abs(float(r["ai_share"]) - 0.5) < 1e-9:
            print(f"   DDDSU at 50%: S {float(r['sat_both']) * 100:.1f}%, idle DL {float(r['idle_dl']) * 100:.1f}%, "
                  f"idle UL {float(r['idle_ul']) * 100:.1f}%")
    print()


def c8():
    print("C8. OFDMA and TDMA PF with cell-scan beamforming (DDDSU, no AI devices, 10 seeds)")
    for d in ("results/cellscan_ofdma", "results/cellscan_tdma", "results/sched_ofdma"):
        s = summarize(d)
        r = s[0]
        print(f"   {d}: DL carried {float(r['carried_dl']):.1f}±{float(r['carried_dl_ci']):.1f} Mbps of "
              f"{H * float(r['offered_dl']):.1f}, S {float(r['sat_both']) * 100:.1f}%, idle DL {float(r['idle_dl']) * 100:.1f}%")
    print()


def c9():
    print("C9. Realistic special slot")
    base_dl, base_ul = base_caps()
    for k, ssym, sweep in ((10, 9, "results/sslot10"), (6, 5, "results/sslot6")):
        dl, ul = caps(f"results/sslot{k}_cap_dl", f"results/sslot{k}_cap_ul")
        print(f"   S slot with {k} DL symbols: capacity {fmt_caps(dl, ul)}")
        nd = {"DDDSU": 3, "DSUUD": 2, "DSUUU": 1, "DDSUU": 2, "DDDDDDSUUU": 6}
        for p in dl:
            f = (13 * nd[p] + ssym) / (13 * nd[p] + 12)
            print(f"      {p}: DL measured/base {dl[p][0] / base_dl[p][0]:.3f} (predicted {f:.3f}); "
                  f"UL measured/base {ul[p][0] / base_ul[p][0]:.3f} (predicted 1)")
        s = summarize(sweep)
        print(s_table(s))
        print("   adequate:", adequacy(s))
        rule_check(s, {p: v[0] for p, v in dl.items()}, {p: v[0] for p, v in ul.items()}, label=f"S={k} DL symbols")
        r = adequacy(summarize("results/main") + summarize("results/p_ddsuu") + summarize("results/p_73"))
        print("   default S slot adequate:", r)
    print()


SECTIONS = {"c1": c1_c2, "c2": c1_c2, "c3": c3, "c4": c4, "c5": c5, "c6": c6, "c7": c7, "c8": c8, "c9": c9}

if __name__ == "__main__":
    wanted = sys.argv[1:] or ["c1", "c3", "c4", "c5", "c6", "c7", "c8", "c9"]
    done = set()
    missing = False
    for w in wanted:
        f = SECTIONS[w]
        if f in done:
            continue
        done.add(f)
        try:
            f()
        except FileNotFoundError as e:
            missing = True
            print(f"{w}: missing input ({e.filename})\n")
    sys.exit(1 if missing else 0)
