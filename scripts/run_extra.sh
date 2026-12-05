#!/bin/bash
# Extra runs after the main sweep: per-pattern capacity (saturation) and AI UL rate sensitivity.
set -u
cd "$(dirname "$0")/.."
PY=.venv/bin/python
until grep -q "^# end" results/main/sweep.log; do sleep 10; done
# Capacity: DL saturation (20 smartphones at 15 Mbps DL) and UL saturation (20 AI devices at 10 Mbps UL)
$PY scripts/run_sweep.py results/cap_dl --shares 0 --seeds 1-10 --jobs 8 --phoneDlMbps=15 --phoneUlMbps=0.1
$PY scripts/run_sweep.py results/cap_ul --shares 1 --seeds 1-10 --jobs 8 --aiUlMbps=10 --aiDlMbps=0.1
# Sensitivity: lighter (2 Mbps) and heavier (6 Mbps) AI uplink, coarser grid, 5 seeds
$PY scripts/run_sweep.py results/sens_ul2 --shares 0,0.2,0.4,0.6,0.8,1.0 --seeds 1-5 --jobs 8 --aiUlMbps=2
$PY scripts/run_sweep.py results/sens_ul6 --shares 0,0.2,0.4,0.6,0.8,1.0 --seeds 1-5 --jobs 8 --aiUlMbps=6
echo EXTRA_DONE
