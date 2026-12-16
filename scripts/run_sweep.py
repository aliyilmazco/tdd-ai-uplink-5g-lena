#!/usr/bin/env python3
"""Run the TDD pattern x AI share x seed sweep in parallel. Resumable: a run whose
three output files already exist is skipped.

Usage: run_sweep.py <out_dir> [--shares 0,0.1,...] [--seeds 1-10] [--jobs 8] [extra sim args...]
"""
import argparse
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN = os.path.join(ROOT, "ext/ns-3.48/build/scratch/ns3.48-tdd-ai-uplink-optimized")
PATTERNS = {
    "DDDSU": "DL|DL|DL|S|UL|",
    "DSUUD": "DL|S|UL|UL|DL|",
    "DSUUU": "DL|S|UL|UL|UL|",
    # Added after peer review: the unshifted balanced pattern and a 7:3 pattern (10 slots).
    "DDSUU": "DL|DL|S|UL|UL|",
    "DDDDDDSUUU": "DL|DL|DL|DL|DL|DL|S|UL|UL|UL|",
}


def parse_seeds(s):
    if "-" in s:
        a, b = s.split("-")
        return list(range(int(a), int(b) + 1))
    return [int(x) for x in s.split(",")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out_dir")
    ap.add_argument("--shares", default=",".join(f"{i / 10:.1f}" for i in range(11)))
    ap.add_argument("--seeds", default="1-10")
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--patterns", default=",".join(PATTERNS))
    args, extra = ap.parse_known_args()

    os.makedirs(args.out_dir, exist_ok=True)
    jobs = []
    for name in args.patterns.split(","):
        for share in args.shares.split(","):
            for seed in parse_seeds(args.seeds):
                tag = f"{name}_a{float(share):.2f}_s{seed:02d}"
                outs = [os.path.join(args.out_dir, f"{tag}-{k}.csv") for k in ("flows", "slots", "meta")]
                if all(os.path.exists(o) for o in outs):
                    continue
                cmd = ["nice", "-n", "10", BIN, f"--pattern={PATTERNS[name]}", f"--patternName={name}",
                       f"--aiShare={share}", f"--rngRun={seed}", f"--outDir={args.out_dir}", f"--tag={tag}"] + extra
                jobs.append((tag, cmd))

    print(f"{len(jobs)} runs to do", flush=True)
    log = open(os.path.join(args.out_dir, "sweep.log"), "a")
    log.write(f"# start {time.strftime('%Y-%m-%d %H:%M:%S')} jobs={len(jobs)} extra={' '.join(extra)}\n")
    t0 = time.time()
    failed = 0

    def run(job):
        tag, cmd = job
        t = time.time()
        p = subprocess.run(cmd, capture_output=True, text=True)
        return tag, p.returncode, time.time() - t, p.stderr[-500:]

    with ThreadPoolExecutor(max_workers=args.jobs) as ex:
        futs = [ex.submit(run, j) for j in jobs]
        for i, f in enumerate(as_completed(futs), 1):
            tag, rc, dt, err = f.result()
            log.write(f"{tag} rc={rc} {dt:.1f}s\n")
            log.flush()
            if rc != 0:
                failed += 1
                log.write(err + "\n")
            if i % 20 == 0 or i == len(jobs):
                print(f"{i}/{len(jobs)} done, {failed} failed, {time.time() - t0:.0f}s", flush=True)
    log.write(f"# end {time.strftime('%Y-%m-%d %H:%M:%S')} failed={failed}\n")
    log.close()
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
