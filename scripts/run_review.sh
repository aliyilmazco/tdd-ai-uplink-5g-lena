#!/bin/bash
# Runs added after the internal review (1 Dec 2026):
#  - the planned shares 25% and 75% (10 seeds) into results/main
#  - out-of-sample capacity (seeds 11-20) for the rule check
#  - OFDMA PF vs TDMA PF, DDDSU, no AI devices, 10 seeds
#  - larger cell (20-250 m): capacity (seeds 11-20), a sweep with the baseline rates
#    (results/far, 20% grid, 5 seeds) and, after seeing that it was overloaded everywhere,
#    one sweep with all four offered rates scaled by 0.6 (results/far_s60, 10% grid, 5 seeds)
set -u
cd "$(dirname "$0")/.."
PY=.venv/bin/python
$PY scripts/run_sweep.py results/main --shares 0.25,0.75 --seeds 1-10 --jobs 8
$PY scripts/run_sweep.py results/cap_dl_oos --shares 0 --seeds 11-20 --jobs 8 --phoneDlMbps=15 --phoneUlMbps=0.1
$PY scripts/run_sweep.py results/cap_ul_oos --shares 1 --seeds 11-20 --jobs 8 --aiUlMbps=10 --aiDlMbps=0.1
$PY scripts/run_sweep.py results/sched_ofdma --patterns DDDSU --shares 0 --seeds 1-10 --jobs 8 --scheduler=ns3::NrMacSchedulerOfdmaPF
$PY scripts/run_sweep.py results/far_cap_dl --shares 0 --seeds 11-20 --jobs 8 --minDist=20 --maxDist=250 --phoneDlMbps=15 --phoneUlMbps=0.1
$PY scripts/run_sweep.py results/far_cap_ul --shares 1 --seeds 11-20 --jobs 8 --minDist=20 --maxDist=250 --aiUlMbps=10 --aiDlMbps=0.1
$PY scripts/run_sweep.py results/far --shares 0,0.2,0.4,0.6,0.8,1.0 --seeds 1-5 --jobs 8 --minDist=20 --maxDist=250
$PY scripts/run_sweep.py results/far_s60 --seeds 1-5 --jobs 8 --minDist=20 --maxDist=250 --phoneDlMbps=3 --phoneUlMbps=0.3 --aiDlMbps=0.3 --aiUlMbps=2.4
echo REVIEW_RUNS_DONE
