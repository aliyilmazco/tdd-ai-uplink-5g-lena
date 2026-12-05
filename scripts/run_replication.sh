#!/bin/bash
# Replication runs (5 Dec 2026): repeat stored runs with the same binary, arguments and seeds
# to see whether the stored result files are reproduced.
#  - main_rep     : a sample of the baseline sweep (4 shares x 3 seeds x 3 patterns = 36 runs)
#  - far_s60_rep  : the whole larger-cell sweep (165 runs)
#  - far_cap_*_rep: the larger-cell capacity runs (seeds 11-20)
# Compare with scripts/check_replication.py.
set -u
cd "$(dirname "$0")/.."
PY=.venv/bin/python
J=${JOBS:-6}
FAR="--minDist=20 --maxDist=250"
$PY scripts/run_sweep.py results/main_rep --shares 0,0.25,0.5,0.8 --seeds 1-3 --jobs $J
$PY scripts/run_sweep.py results/far_s60_rep --seeds 1-5 --jobs $J $FAR --phoneDlMbps=3 --phoneUlMbps=0.3 --aiDlMbps=0.3 --aiUlMbps=2.4
$PY scripts/run_sweep.py results/far_cap_dl_rep --shares 0 --seeds 11-20 --jobs $J $FAR --phoneDlMbps=15 --phoneUlMbps=0.1
$PY scripts/run_sweep.py results/far_cap_ul_rep --shares 1 --seeds 11-20 --jobs $J $FAR --aiUlMbps=10 --aiDlMbps=0.1
echo REPLICATION_DONE

# Compare the stored results with the repetitions; scripts/paper_numbers.py prints this file
$PY scripts/check_replication.py | tee results/replication.txt
