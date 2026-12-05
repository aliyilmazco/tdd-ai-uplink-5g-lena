#!/usr/bin/env python3
"""Why the OFDMA PF scheduler loses DL capacity in this setup: compare two traced runs.

Inputs: <dir>/<tag>-tb.csv and <dir>/<tag>-slots.csv of a TDMA PF and an OFDMA PF run of the
same point (written by `tdd-ai-uplink --tbTrace=1`, see scripts/run_scheduler_check.sh).

Usage: check_scheduler.py <dir> <tdma_tag> <ofdma_tag>
"""
import csv
import statistics as st
import sys
from collections import defaultdict


def load(base):
    rows = [r for r in csv.DictReader(open(base + "-tb.csv")) if r["dir"] == "DL"]
    slots = {r["dir"]: r for r in csv.DictReader(open(base + "-slots.csv"))}
    return rows, slots


def describe(name, rows, slots):
    sinr = defaultdict(list)   # ue -> SINR (dB) of every DL transport block
    mcs = defaultdict(list)
    group = defaultdict(set)   # (slot, first symbol) -> UEs that receive data in these symbols
    bad = defaultdict(int)
    retx = 0
    for r in rows:
        ue = int(r["ue"])
        sinr[ue].append(float(r["sinr_db"]))
        mcs[ue].append(int(r["mcs"]))
        group[(r["frame"], r["subframe"], r["slot"], r["sym_start"])].add(ue)
        bad[ue] += int(r["corrupt"])
        retx += int(r["rv"]) > 0
    sizes = [len(v) for v in group.values()]
    per_slot = defaultdict(lambda: [0, False])  # slot -> [resource units used, has a retransmission]
    for r in rows:
        k = (r["frame"], r["subframe"], r["slot"])
        per_slot[k][0] += int(r["rbs"]) * int(r["num_sym"])
        per_slot[k][1] |= int(r["rv"]) > 0
    re_retx = [u for u, x in per_slot.values() if x]
    re_new = [u for u, x in per_slot.values() if not x]
    n_bad = sum(bad.values())
    used, avail = int(slots["DL"]["used_re"]), int(slots["DL"]["avail_re"])
    worst = sorted(bad, key=bad.get, reverse=True)[:4]
    print(f"{name}:")
    print(f"  DL transport blocks {len(rows)}, failed {n_bad} ({100 * n_bad / len(rows):.1f}%), "
          f"retransmissions {retx}")
    print(f"  UEs that receive data in the same symbols: median {st.median(sizes):.0f}, max {max(sizes)}")
    print(f"  DL data resources left idle: {100 * (1 - used / avail):.1f}%")
    print(f"  failed blocks of the four worst UEs: {sum(bad[u] for u in worst)} of {n_bad}")
    if re_retx:
        print(f"  DL slots that carry a retransmission: {100 * len(re_retx) / len(per_slot):.0f}%; "
              f"resource units used in such a slot: median {st.median(re_retx):.0f}, "
              f"in the other slots: median {st.median(re_new):.0f}")
    return ({u: st.median(v) for u, v in sinr.items()}, {u: st.pstdev(v) for u, v in sinr.items()},
            {u: st.median(v) for u, v in mcs.items()})


def main(d, tdma, ofdma):
    t_med, t_sd, t_mcs = describe("TDMA PF", *load(f"{d}/{tdma}"))
    o_med, o_sd, o_mcs = describe("OFDMA PF", *load(f"{d}/{ofdma}"))
    print("\nper UE: median DL data SINR (dB) and its standard deviation over transport blocks")
    print("  ue   TDMA median  sd   MCS | OFDMA median   sd   MCS | difference")
    diffs = []
    for u in sorted(t_med):
        diffs.append(o_med[u] - t_med[u])
        print(f"  {u:2d}   {t_med[u]:10.1f} {t_sd[u]:4.1f}  {t_mcs[u]:4.0f} | {o_med[u]:11.1f} {o_sd[u]:5.1f}  "
              f"{o_mcs[u]:4.0f} | {diffs[-1]:+6.1f}")
    lower = sorted(-x for x in diffs if x < -0.5)
    print(f"\n{len(lower)} of {len(diffs)} UEs have a lower median SINR under OFDMA PF, "
          f"by {lower[0]:.0f} to {lower[-1]:.0f} dB; "
          f"{sum(1 for x in diffs if x > 0.5)} have a higher one")


if __name__ == "__main__":
    main(*sys.argv[1:4])
