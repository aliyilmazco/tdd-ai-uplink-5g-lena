#!/bin/bash
# One run of the scenario with a short summary: a quick check of the setup or a live demo.
# Usage: scripts/demo.sh [PATTERN] [AI_SHARE] [SEED]      e.g. scripts/demo.sh DDDSU 0.5 1
set -eu
cd "$(dirname "$0")/.."
NAME=${1:-DDDSU}; SHARE=${2:-0.5}; SEED=${3:-1}
case "$NAME" in
  DDDSU) PATTERN="DL|DL|DL|S|UL|" ;;
  DSUUD) PATTERN="DL|S|UL|UL|DL|" ;;
  DSUUU) PATTERN="DL|S|UL|UL|UL|" ;;
  *) echo "unknown pattern $NAME (DDDSU, DSUUD or DSUUU)"; exit 1 ;;
esac
BIN=ext/ns-3.48/build/scratch/ns3.48-tdd-ai-uplink-optimized
OUT=results/demo; mkdir -p "$OUT"
TAG=$(printf "%s_a%.2f_s%02d" "$NAME" "$SHARE" "$SEED")
echo "ns-3.48 + 5G-LENA v5.1 | TDD pattern $NAME ($PATTERN) | AI device share $SHARE | seed $SEED"
echo "+ $BIN --pattern=\"$PATTERN\" --patternName=$NAME --aiShare=$SHARE --rngRun=$SEED --outDir=$OUT --tag=$TAG"
START=$(date +%s)
"$BIN" --pattern="$PATTERN" --patternName="$NAME" --aiShare="$SHARE" --rngRun="$SEED" --outDir="$OUT" --tag="$TAG"
echo "simulation finished in $(( $(date +%s) - START )) s; results in $OUT/$TAG-{flows,slots,meta}.csv"
.venv/bin/python - "$OUT/$TAG" <<'PY'
import os, sys
sys.path.insert(0, "scripts")
from summarize import per_run
base = sys.argv[1]
r = per_run(base + "-flows.csv", base + "-slots.csv", 0.95)
n = r["n_ue"]
n_ai = round(r["ai_share"] * n)
print()
print(f"users                : {n} ({n - n_ai} smartphones, {n_ai} AI devices)")
print(f"satisfied users      : {round(r['sat_both'] * n)}/{n} = {r['sat_both'] * 100:.0f}%   (at least 95% of offered bytes delivered in both directions)")
if n - n_ai:
    print(f"  smartphones        : {round(r['sat_phone'] * (n - n_ai))}/{n - n_ai}")
if n_ai:
    print(f"  AI devices         : {round(r['sat_ai'] * n_ai)}/{n_ai}")
H = 1228 / 1200  # IP + UDP headers on 1200-byte packets; carried traffic is counted at the IP level
print(f"carried traffic      : DL {r['carried_dl']:.1f} Mbps, UL {r['carried_ul']:.1f} Mbps   (offered: DL {r['offered_dl'] * H:.1f}, UL {r['offered_ul'] * H:.1f}; IP level)")
print(f"idle data resources  : DL {r['idle_dl'] * 100:.0f}%, UL {r['idle_ul'] * 100:.0f}%")
PY
