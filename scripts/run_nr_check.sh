#!/bin/bash
# Robustness check (5 Dec 2026) with the NR error model of 5G-LENA (ns3::NrEesmIrT2: LDPC,
# MCS table 2 up to 256-QAM) instead of the default LTE-based one (ns3::NrLteMiErrorModel):
#  - capacity of each pattern on seeds 11-20 (same saturated loads as the main capacity runs)
#  - a reduced sweep (20% grid, 5 seeds) with the unchanged offered rates
# The design was fixed before the runs. About 5 minutes with 8 jobs.
set -u
cd "$(dirname "$0")/.."
PY=.venv/bin/python
J=${JOBS:-8}
EM=--errorModel=ns3::NrEesmIrT2
$PY scripts/run_sweep.py results/nr_cap_dl --shares 0 --seeds 11-20 --jobs $J --phoneDlMbps=15 --phoneUlMbps=0.1 $EM
$PY scripts/run_sweep.py results/nr_cap_ul --shares 1 --seeds 11-20 --jobs $J --aiUlMbps=10 --aiDlMbps=0.1 $EM
$PY scripts/run_sweep.py results/nr --shares 0,0.2,0.4,0.6,0.8,1.0 --seeds 1-5 --jobs $J $EM
for d in nr_cap_dl nr_cap_ul nr; do $PY scripts/summarize.py results/$d > results/$d/summary.txt; done
$PY scripts/check_rule.py results/nr_cap_dl results/nr_cap_ul results/nr:4
echo NR_CHECK_DONE
