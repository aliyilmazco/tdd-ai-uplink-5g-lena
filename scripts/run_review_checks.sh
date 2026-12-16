#!/bin/bash
# Runs of the checks added after peer review (REVIEW_CHECKS.md, written before these runs).
# Ordered by priority. Resumable: run_sweep.py skips runs whose outputs exist.
# About 2,150 runs; roughly 1.5 h with 8 jobs on a 12-core Apple silicon Mac.
# The transport block traces (*-tb.csv) of the saturated runs are large; scripts/tb_shares.py
# reduces each to per-UE resource shares, and the traces are not kept in the repository.
set -u
cd "$(dirname "$0")/.."
PY=.venv/bin/python
J=${JOBS:-8}
SH=0.0,0.1,0.2,0.25,0.3,0.4,0.5,0.6,0.7,0.75,0.8,0.9,1.0
FAR="--minDist=20 --maxDist=250"
S60="--phoneDlMbps=3 --phoneUlMbps=0.3 --aiDlMbps=0.3 --aiUlMbps=2.4"
SATDL="--phoneDlMbps=15 --phoneUlMbps=0.1"
SATUL="--aiUlMbps=10 --aiDlMbps=0.1"
run() { echo "== $(date '+%H:%M:%S') $1"; $PY scripts/run_sweep.py "$@"; }

# C1, C2: DDSUU and 7:3 patterns, then their capacity on seeds 11-20
run results/p_ddsuu --patterns DDSUU --shares $SH --seeds 1-10 --jobs $J
run results/p_73 --patterns DDDDDDSUUU --shares $SH --seeds 1-10 --jobs $J
run results/cap_dl_new --patterns DDSUU,DDDDDDSUUU --shares 0 --seeds 11-20 --jobs $J $SATDL
run results/cap_ul_new --patterns DDSUU,DDDDDDSUUU --shares 1 --seeds 11-20 --jobs $J $SATUL

# C5: channel identity check, then saturated runs with the transport block trace
run results/chan_check --patterns DSUUD --shares 0.5 --seeds 1-2 --jobs $J $FAR $S60 --tbTrace=1
run results/far_sat_tb_dl --shares 0 --seeds 1-10 --jobs $J $FAR $SATDL --tbTrace=1
run results/far_sat_tb_ul --shares 1 --seeds 1-10 --jobs $J $FAR $SATUL --tbTrace=1
run results/sat_tb_dl --shares 0 --seeds 1-10 --jobs $J $SATDL --tbTrace=1
run results/sat_tb_ul --shares 1 --seeds 1-10 --jobs $J $SATUL --tbTrace=1

# C4: larger cell, seeds 6-10 added to the 10% grid
run results/far_s60 --seeds 6-10 --jobs $J $FAR $S60

# C9a: special slot 10:2:2
run results/sslot10 --shares $SH --seeds 1-10 --jobs $J --sSlotDlSyms=10
run results/sslot10_cap_dl --shares 0 --seeds 11-20 --jobs $J $SATDL --sSlotDlSyms=10
run results/sslot10_cap_ul --shares 1 --seeds 11-20 --jobs $J $SATUL --sSlotDlSyms=10

# C3a: on-off traffic, 50 ms
run results/onoff50 --shares $SH --seeds 1-10 --jobs $J --traffic=onoff --onMs=50 --offMs=50

# C8: OFDMA and TDMA with cell-scan beamforming
run results/cellscan_ofdma --patterns DDDSU --shares 0 --seeds 1-10 --jobs $J --beamforming=cellscan --scheduler=ns3::NrMacSchedulerOfdmaPF
run results/cellscan_tdma --patterns DDDSU --shares 0 --seeds 1-10 --jobs $J --beamforming=cellscan

# C7: NR error model on the full grid (the 20% grid on seeds 1-5 already exists)
run results/nr --shares $SH --seeds 1-10 --jobs $J --errorModel=ns3::NrEesmIrT2

# C3b: on-off traffic, 500 ms
run results/onoff500 --shares $SH --seeds 1-5 --jobs $J --traffic=onoff --onMs=500 --offMs=500

# C9b: special slot 6:4:4
run results/sslot6 --shares $SH --seeds 1-5 --jobs $J --sSlotDlSyms=6
run results/sslot6_cap_dl --shares 0 --seeds 11-20 --jobs $J $SATDL --sSlotDlSyms=6
run results/sslot6_cap_ul --shares 1 --seeds 11-20 --jobs $J $SATUL --sSlotDlSyms=6

echo "== $(date '+%H:%M:%S') REVIEW_CHECKS_DONE"

# C10 (added after C7): saturated runs with the NR error model and the transport block trace
NR="--errorModel=ns3::NrEesmIrT2"
run results/nr_sat_tb_dl --shares 0 --seeds 1-10 --jobs $J $NR $SATDL --tbTrace=1
run results/nr_sat_tb_ul --shares 1 --seeds 1-10 --jobs $J $NR $SATUL --tbTrace=1
echo "== $(date '+%H:%M:%S') REVIEW_CHECKS_C10_DONE"
