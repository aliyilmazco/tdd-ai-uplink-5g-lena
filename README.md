# TDD pattern vs uplink-heavy AI device share in a 5G NR cell (ns-3 / 5G-LENA)

Simulation code and results of the paper "Time Division Duplex Pattern Efficiency for
Uplink-Heavy AI Device Traffic in 5G New Radio" (Ali Yılmaz and Yunus Özen, Yalova University),
published in the [ForisConf December 2026 Proceedings Book](https://forisconf.org/proceedings/2026-12),
pp. 72-77 (open access), DOI [10.5281/zenodo.25657053](https://doi.org/10.5281/zenodo.25657053).
See [Citation](#citation).

## Question
In a single 5G NR TDD cell with 20 users, as the share of uplink-heavy AI devices grows,
which TDD slot pattern (DDDSU, DSUUD, DSUUU) satisfies more users? A user is satisfied when
at least 95% of its offered bytes are delivered in both directions.

## What is simulated
One gNB and 20 static UEs in ns-3.48 with 5G-LENA v5.1. Smartphones (DL-heavy) and AI devices
(UL-heavy) send constant-bit-rate UDP flows; the TDD pattern and the AI device share are the
experiment variables.

| Parameter | Value |
| --- | --- |
| Simulator | ns-3.48 with 5G-LENA v5.1 |
| Carrier | 3.5 GHz, 40 MHz, numerology 1, 106 resource blocks |
| Slot patterns | DDDSU, DSUUD, DSUUU (2.5 ms period) |
| Deployment | 1 gNB (10 m high), 20 static UEs (1.5 m), 10-80 m ring |
| Channel | 3GPP UMi street canyon, one realization per run |
| Antennas | gNB 4x8, UE 1x2, isotropic elements |
| Beamforming | ideal, direct path |
| Transmit power | gNB 30 dBm, UE 23 dBm, no UL power control |
| Noise figure | 5 dB (gNB and UE) |
| Error model | 5G-LENA default (`NrLteMiErrorModel`: LTE-based, up to 64-QAM) |
| Scheduler | proportional fair in time division (TDMA PF), DL and UL |
| Link layer | RLC unacknowledged mode, 1 MiB buffer per flow |
| Core network | EPC model ported from the ns-3 LTE module, no added delay (not a 5G core) |
| Smartphone | CBR, DL 5 Mbps, UL 0.5 Mbps |
| AI device | CBR, DL 0.5 Mbps, UL 4 Mbps |
| AI device share | 0-100% in 10% steps, plus 25% and 75% |
| Runs | 3 s traffic window, 10 seeds per point |
| Satisfaction | at least 95% of offered bytes delivered |

In 5G-LENA the S slot carries DL control, DL data and UL control but no UL data, so the DL:UL
data slot ratio is 4:1 (DDDSU), 3:2 (DSUUD) and 2:3 (DSUUU).

The default error model is LTE-based. `scripts/run_nr_check.sh` repeats the capacity runs and a
reduced sweep with the NR error model (`ns3::NrEesmIrT2`, LDPC, up to 256-QAM); results in
`results/nr*`. A second, larger cell (UEs at 20-250 m) is simulated in `results/far*`.

The checks added after peer review cover two more patterns (DDSUU and the 7:3 pattern
DDDDDDSUUU), on-off traffic, a special slot with a guard period, seeds 6-10 of the larger cell,
the NR error model on the full grid, cell-scan beamforming and a per-user form of the capacity
rule. `REVIEW_CHECKS.md` holds the predictions written before these runs and their outcomes.

## Requirements
- ns-3.48 and the 5G-LENA (`nr`) module v5.1, built with CMake and Ninja (see Reproduce).
- Python 3 with `numpy`, `scipy` and `matplotlib`; everything else the scripts import is the
  standard library. Results were produced with Python 3.13.18, numpy 2.5.5, scipy 1.18.1 and
  matplotlib 3.11.2.
- A C++ toolchain. Tested on macOS (Apple silicon); `scripts/run_sweep.py` runs simulations
  in parallel (`--jobs`).

## Layout
- `HYPOTHESES.md`: expectations recorded before the main results, with their outcome
- `REVIEW_CHECKS.md`: the checks added after peer review, predictions and outcomes
- `sim/tdd-ai-uplink.cc`: the ns-3 scenario (symlinked into `ext/ns-3.48/scratch/`)
- `sim/patches/5g-lena-special-slot.patch`: 5G-LENA scheduler attribute for a special slot with
  a guard period (needed only for the `sslot*` runs; the default keeps the original behavior)
- `scripts/run_sweep.py`: parallel, resumable sweep runner (pattern x AI share x seed)
- `scripts/run_extra.sh`: capacity (saturation) runs and AI UL rate sensitivity runs
- `scripts/run_review.sh`: 25% and 75% shares, out-of-sample capacity, OFDMA PF comparison, larger cell
- `scripts/run_nr_check.sh`: capacity and reduced sweep with the NR error model
- `scripts/run_scheduler_check.sh`: traced TDMA PF and OFDMA PF runs, writes `results/sched_trace/summary.txt`
- `scripts/check_scheduler.py`: compares the two traced runs (used by `run_scheduler_check.sh`)
- `scripts/run_review_checks.sh`: all runs of `REVIEW_CHECKS.md`
- `scripts/tb_shares.py`: reduces transport block traces to per-UE resource shares (`shares.csv`)
- `scripts/check_review.py`: evaluates `REVIEW_CHECKS.md` and prints the results quoted in the paper
- `scripts/run_rem.sh`: UE drop and mean SNR map of both cells, then the scenario figure
- `scripts/run_replication.sh`: repeats stored runs, writes `results/replication.txt`
- `scripts/check_replication.py`: compares stored runs with their repetitions
- `scripts/summarize.py`: per-run and per-point summaries (`runs.csv`, `summary.csv`)
- `scripts/check_rule.py`: compares the capacity rule with every simulated point
- `scripts/plot.py`: result figures (vector PDF), `plot.py <sweep_dir> <fig_dir>`
- `scripts/plot_sat_cells.py`: satisfied users of both cells side by side (`figures/sat_cells.pdf`)
- `scripts/plot_scenario.py`: scenario figure (UE drop on the SNR map)
- `scripts/paper_numbers.py`: prints the results quoted in the paper from `results/`
- `scripts/demo.sh`: one run with a short summary
- `figures/`: baseline-cell figures and `scenario.pdf/png`; `figures/far/`: larger-cell figures
- `results/`: raw per-run CSVs (`<tag>-flows.csv`, `-slots.csv`, `-meta.csv`), `sweep.log`,
  summaries and run logs. Runs per directory (counted from the `-flows.csv` files):

| Directory | Runs | What it is |
| --- | --- | --- |
| `main` | 390 | main sweep: 3 patterns x 13 shares x seeds 1-10 |
| `main_rep` | 36 | repetition of a sample of `main` (shares 0, 25, 50, 80%; seeds 1-3) |
| `cap_dl`, `cap_ul` | 30 each | DL and UL saturation capacity, seeds 1-10 (first measurement) |
| `cap_dl_oos`, `cap_ul_oos` | 30 each | the same on seeds 11-20, used for the capacity rule |
| `sens_ul2`, `sens_ul6` | 90 each | AI UL rate 2 and 6 Mbps, 20% grid, 5 seeds |
| `sched_ofdma` | 10 | DDDSU, no AI devices, OFDMA PF scheduler, seeds 1-10 |
| `sched_trace` | 2 | traced TDMA PF and OFDMA PF runs and `summary.txt` (transport block traces are not kept) |
| `far` | 90 | larger cell (20-250 m), baseline rates, 20% grid, 5 seeds |
| `far_s60` | 440 | larger cell, all offered rates scaled by 0.6, 10% grid: 330 runs with the three patterns (seeds 1-10), 110 with DDSUU and 7:3 (seeds 6-10, not used in the paper) |
| `far_s60_rep` | 165 | repetition of `far_s60`, seeds 1-5 |
| `far_cap_dl`, `far_cap_ul` | 30 each | larger-cell capacity, seeds 11-20 |
| `far_cap_dl_rep`, `far_cap_ul_rep` | 30 each | repetition of the larger-cell capacity runs |
| `nr` | 650 | NR error model, five patterns x 13 shares x seeds 1-10 |
| `nr_cap_dl`, `nr_cap_ul` | 30 each | NR error model capacity, seeds 11-20 |
| `p_ddsuu`, `p_73` | 130 each | DDSUU and DDDDDDSUUU, main grid, seeds 1-10 |
| `cap_dl_new`, `cap_ul_new` | 20 each | capacity of DDSUU and DDDDDDSUUU, seeds 11-20 |
| `onoff50` | 650 | on-off traffic, 50 ms mean on and off times, five patterns, 10 seeds |
| `onoff500` | 325 | on-off traffic, 500 ms, five patterns, 5 seeds |
| `sslot10`, `sslot6` | 650, 325 | special slot 10:2:2 (10 seeds) and 6:4:4 (5 seeds), five patterns |
| `sslot10_cap_dl`, `sslot10_cap_ul`, `sslot6_cap_dl`, `sslot6_cap_ul` | 50 each | capacity with these special slots, seeds 11-20 |
| `cellscan_ofdma`, `cellscan_tdma` | 10 each | DDDSU, no AI devices, cell-scan beamforming, OFDMA PF and TDMA PF |
| `sat_tb_dl`, `sat_tb_ul` | 50 each | saturated runs for the per-user rule, seeds 1-10 (`shares.csv`; traces not kept) |
| `far_sat_tb_dl`, `far_sat_tb_ul` | 50 each | the same in the larger cell |
| `nr_sat_tb_dl`, `nr_sat_tb_ul` | 50 each | the same with the NR error model |
| `chan_check` | 2 | check that saturated and normal runs of a seed share the channel |
| `pilot` | 12 | one-seed pilot (shares 0, 25, 50, 75%) |
| `diag` | 6 | short diagnostic runs (schedulers, 5 UEs, lower rates) |
| `smoke` | 1 | first run of the scenario |
| `rem` | - | UE positions of seed 1 and the DL SNR maps of both cells |

  Top-level files in `results/`: `main-sweep.out`, `extra.out`, `review.out`, `far_s60.out`,
  `nr-check.out`, `replication.out` (console logs of the run scripts) and `replication.txt`.

## Reproduce (macOS, Apple silicon)
Run everything from the repository root.
```bash
# 1. Build ns-3.48 and 5G-LENA v5.1
brew install cmake ninja
mkdir -p ext && cd ext
git clone --depth 1 --branch ns-3.48 https://gitlab.com/nsnam/ns-3-dev.git ns-3.48
git clone --depth 1 --branch v5.1 https://gitlab.com/cttc-lena/nr.git ns-3.48/contrib/nr
cd ns-3.48 && ./ns3 configure -d optimized -G Ninja --enable-examples --disable-tests \
  --disable-python --enable-modules="nr;flow-monitor"
ln -sf ../../../sim/tdd-ai-uplink.cc scratch/tdd-ai-uplink.cc && ./ns3 build
cd ../.. && python3 -m venv .venv && .venv/bin/pip install numpy scipy matplotlib

# 2. Main sweep (11 shares x 3 patterns x 10 seeds = 330 runs, about 14 min on M-series)
.venv/bin/python scripts/run_sweep.py results/main --jobs 8

# 3. Extra runs: capacity (seeds 1-10) and AI UL rate sensitivity (waits for the main sweep to end)
scripts/run_extra.sh

# 4. Review runs: adds shares 25% and 75% to results/main (60 runs, 390 in total), out-of-sample
#    capacity, OFDMA PF comparison, larger cell
scripts/run_review.sh

# 5. NR error model check (about 6 min)
scripts/run_nr_check.sh

# 6. Scheduler check: traced TDMA PF and OFDMA PF runs (about 20 s)
scripts/run_scheduler_check.sh

# 7. Scenario map (about 4 min) and scenario figure
scripts/run_rem.sh

# 8. Replication of stored runs (writes results/replication.txt)
scripts/run_replication.sh

# 8b. Checks added after peer review (about 2,250 runs, 1.5-2.5 h with 8 jobs). The special slot
#     runs need the 5G-LENA patch and a rebuild
(cd ext/ns-3.48 && patch -p1 < ../../sim/patches/5g-lena-special-slot.patch && ./ns3 build)
scripts/run_review_checks.sh
.venv/bin/python scripts/tb_shares.py results/chan_check results/sat_tb_dl results/sat_tb_ul \
  results/far_sat_tb_dl results/far_sat_tb_ul results/nr_sat_tb_dl results/nr_sat_tb_ul

# 9. Summaries of every sweep (the NR directories were summarized by step 5)
for d in main cap_dl cap_ul cap_dl_oos cap_ul_oos sens_ul2 sens_ul6 sched_ofdma \
         far far_cap_dl far_cap_ul far_s60; do
  .venv/bin/python scripts/summarize.py results/$d > results/$d/summary.txt
done

# 10. Figures
.venv/bin/python scripts/plot.py results/main figures
.venv/bin/python scripts/plot.py results/far_s60 figures/far
.venv/bin/python scripts/plot_sat_cells.py results/main results/far_s60 figures/sat_cells.pdf

# 11. Capacity rule against the simulated points (baseline cell and larger cell)
.venv/bin/python scripts/check_rule.py
.venv/bin/python scripts/check_rule.py results/far_cap_dl results/far_cap_ul results/far_s60:4:0.6

# 12. The results quoted in the paper
.venv/bin/python scripts/paper_numbers.py
.venv/bin/python scripts/check_review.py
```
Steps 2-8 are the expensive ones; the stored `results/` already hold their output, so steps
9-12 alone reproduce the summaries, figures and numbers from the raw files. The simulation
binary is `ext/ns-3.48/build/scratch/ns3.48-tdd-ai-uplink-optimized`.

## Quick check
```bash
scripts/demo.sh                    # DDDSU, 50% AI devices, seed 1
scripts/demo.sh DSUUU 0.8 3        # pattern, AI device share, seed
```
It runs one scenario (about 10 s on an M-series Mac), writes `results/demo/` and prints the
satisfied users, carried traffic and idle resources. It needs the build from step 1 and the
Python environment.

## Notes

### Scheduler note
The main results use the TDMA PF scheduler. With ideal direct-path beamforming every UE has
its own beamforming vector, but all UEs carry the same beam identifier. The 5G-LENA OFDMA
schedulers therefore put them in the same symbols, while the gNB applies one beamforming
vector at a time, so most UEs are served through a beam formed for another UE.
`results/sched_trace/summary.txt` (DDDSU, no AI devices, seed 1) shows the effect:

| | TDMA PF | OFDMA PF |
| --- | --- | --- |
| DL transport blocks | 57118, 0 failed | 62629, 4578 failed (7.3%) |
| UEs receiving data in the same symbols | median 1, max 1 | median 18, max 20 |
| DL data resources left idle | 0.0% | 44.4% |

19 of the 20 UEs have a lower median DL SINR under OFDMA PF (by 2 to 43 dB), and 60% of the DL
slots carry a retransmission. Over 10 seeds (`results/sched_ofdma` against `results/main`,
DDDSU without AI devices) OFDMA PF carried 64.3 +- 0.65 Mbps of the 102 Mbps DL offer and left
41% of the DL data resources unused; TDMA PF carried the offer in full. The effect first
showed in the one-seed run `results/smoke`. `scripts/run_scheduler_check.sh` regenerates the
trace; the transport block traces (about 5 MB each) are not kept. See the paper's "OFDMA
Scheduling and Beamforming" subsection; with cell-scan beamforming (`results/cellscan_*`) both
schedulers carry 101.9 Mbps.

### Metric note
5G-LENA does not report UL slots in which nobody is scheduled in its slot trace.
`scripts/summarize.py` counts such slots as fully idle, so the idle UL ratio includes them.
The idle ratio is also a lower bound on spare capacity: the TDMA scheduler assigns all data
symbols of a slot whenever any UE has data. The capacity runs measure what is left directly.

### Repeatability
Repeated runs of the same binary with the same arguments and seeds were not always
bit-identical (`results/replication.txt`, written by `scripts/run_replication.sh`):
- `main` vs `main_rep`: 29 of 36 runs byte-identical (flow and slot files); no satisfied-user
  ratio changed.
- `far_s60` vs `far_s60_rep`: 110 of 165 flow files byte-identical; the satisfied-user ratio
  changed by one user in 2 of 165 runs; no S >= 95% verdict changed.
- `far_cap_dl` and `far_cap_ul` vs their repetitions: 20 of 30 flow files byte-identical in
  each; no verdict changed.

### Expectations
Expectations H1-H4 and their outcome are in `HYPOTHESES.md`.

## Citation
If you use this code or data, please cite the paper:

A. Yılmaz and Y. Özen, "Time Division Duplex Pattern Efficiency for Uplink-Heavy AI Device
Traffic in 5G New Radio," in *ForisConf December 2026 Proceedings Book*, online, 15-16 Dec. 2026,
pp. 72-77, ISBN 978-625-02-0202-9, doi: [10.5281/zenodo.25657053](https://doi.org/10.5281/zenodo.25657053).

```bibtex
@inproceedings{yilmaz2026tdd,
  author    = {Y{\i}lmaz, Ali and {\"O}zen, Yunus},
  title     = {Time Division Duplex Pattern Efficiency for Uplink-Heavy {AI} Device Traffic in {5G} New Radio},
  booktitle = {ForisConf December 2026 Proceedings Book},
  year      = {2026},
  month     = dec,
  pages     = {72--77},
  isbn      = {978-625-02-0202-9},
  doi       = {10.5281/zenodo.25657053},
  url       = {https://doi.org/10.5281/zenodo.25657053}
}
```

## License
GPL-2.0-only, the license of ns-3 and the 5G-LENA module that the simulation is built on. See `LICENSE`.
