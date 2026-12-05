#!/bin/bash
# Scenario figure inputs: the UE drop of seed 1 and the mean DL SNR map of both cells, computed
# with the 5G-LENA radio environment map helper (coverage-area mode: the gNB beam points at each
# map point; every point is the mean over ITERS independent channel realizations, each with its
# own LOS state, shadowing and fast fading).
#
# The helper copies the gNB antenna for every realization and ns-3 keeps a global adjacency
# matrix over all antenna objects, so the cost of one process grows with the cube of
# points x realizations (a 53 x 53 map with 200 realizations did not finish in 40 minutes).
# The map is therefore computed in strips of two rows, one process per strip, and the strips are
# joined afterwards. Each strip uses its own RNG run so that the strips are independent; the UE
# drop does not enter the map. About 3 minutes with 4 processes.
#
# Usage: scripts/run_rem.sh        (ITERS=100 JOBS=4 by default)
set -eu
cd "$(dirname "$0")/.."
BIN=$PWD/ext/ns-3.48/build/scratch/ns3.48-tdd-ai-uplink-optimized
ITERS=${ITERS:-100}
JOBS=${JOBS:-4}
OUT=$PWD/results/rem
mkdir -p "$OUT"
"$BIN" --positionsOnly=1 --rngRun=1 --aiShare=0.5 --outDir="$OUT" --tag=base_s01
"$BIN" --positionsOnly=1 --rngRun=1 --aiShare=0.5 --minDist=20 --maxDist=250 --outDir="$OUT" --tag=far_s01

map() { # map <name> <half width in m> <intervals per axis, odd>
    local name=$1 w=$2 n=$3 tmp
    tmp=$(mktemp -d "$OUT/strips.XXXXXX")
    for k in $(seq 0 $(((n + 1) / 2 - 1))); do
        awk -v w="$w" -v n="$n" -v k="$k" \
            'BEGIN { s = 2 * w / n; y = -w + 2 * k * s; printf "%d %.6f %.6f\n", k, y, y + s }'
    done | xargs -P "$JOBS" -L 1 sh -c 'cd "$0" && nice -n 10 "$1" --rem=1 --rngRun=$((100 + $5)) \
        --outDir=. --tag=s$5 --remHalfWidth=$2 --remRes=$3 --remIters=$4 \
        --remYMin=$6 --remYMax=$7 --remResY=1 > s$5.log 2>&1' "$tmp" "$BIN" "$w" "$n" "$ITERS"
    {
        echo "x_m,y_m,snr_db"
        cat "$tmp"/nr-rem-s*.out | awk '{ printf "%s,%s,%s\n", $1, $2, $4 }' | sort -t, -k2,2g -k1,1g
    } > "$OUT/snr-map-$name.csv"
    rm -rf "$tmp"
    echo "$name: $(($(wc -l < "$OUT/snr-map-$name.csv") - 1)) map points"
}

map base 90 35
map far 260 51
.venv/bin/python scripts/plot_scenario.py results/rem figures
