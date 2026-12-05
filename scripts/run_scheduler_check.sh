#!/bin/bash
# Evidence for the scheduler note of the paper: DDDSU, no AI devices, seed 1, once with the
# TDMA PF and once with the OFDMA PF scheduler, both with the per-transport-block trace.
# About 20 s. The traces (about 5 MB each) are not kept in the repository; summary.txt is.
set -eu
cd "$(dirname "$0")/.."
BIN=$PWD/ext/ns-3.48/build/scratch/ns3.48-tdd-ai-uplink-optimized
OUT=results/sched_trace
mkdir -p "$OUT"
for s in Tdma Ofdma; do
    "$BIN" --pattern="DL|DL|DL|S|UL|" --patternName=DDDSU --aiShare=0 --rngRun=1 \
        --scheduler=ns3::NrMacScheduler${s}PF --tbTrace=1 --outDir="$OUT" --tag=$s > /dev/null 2>&1 &
done
wait
.venv/bin/python scripts/check_scheduler.py "$OUT" Tdma Ofdma | tee "$OUT/summary.txt"
