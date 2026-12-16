# Checks added after peer review

Written on 2026-12-14 at 21:15 (+03), before any of the runs below. Only the smoke tests listed
at the end had run at that point (one seed each, run to check that the new options work).
Outcomes are added in a separate section after the runs and do not change this section.

Code changes made for these checks (the defaults reproduce the earlier runs: a default run of
DDDSU at a 50% share, seed 1, gave the same received bytes for all 40 flows as `results/main`):

- `sim/tdd-ai-uplink.cc`: `--traffic=onoff` (`--onMs`, `--offMs`), `--beamforming=cellscan`,
  `--sSlotDlSyms`.
- `sim/patches/5g-lena-special-slot.patch`: a scheduler attribute `SpecialSlotDlSymbols` for
  5G-LENA. With a value k > 0 the S slot carries DL control and DL data in its first k symbols,
  the UL control symbol at its end, and nothing in between (guard period and UL part of a real
  special slot). k = 10 models a 10:2:2 special slot (9 DL data symbols instead of 12), k = 6 a
  6:4:4 one (5 DL data symbols).
- `scripts/run_sweep.py`: patterns DDSUU and DDDDDDSUUU (7:3, 10 slots, 5 ms period).

Predicted capacities use the linear per-slot model fitted to the out-of-sample capacities of
the paper (seeds 11-20): 31.56 Mbps per DL data slot and 30.55 Mbps per UL data slot of a
5-slot period. The rule is D(a) <= C_DL and U(a) <= C_UL as in the paper.

## C1. DDSUU, the unshifted balanced pattern

- Runs: `results/p_ddsuu` (main grid, 13 shares, seeds 1-10); capacity in
  `results/cap_dl_new`, `results/cap_ul_new` (seeds 11-20).
- Prediction: capacity within 2% of DSUUD (94.5 / 61.1 Mbps). At every share, S equal to
  DSUUD within the seed confidence interval. Adequate (S >= 95%) from 10% to 70%, as DSUUD.

## C2. A 7:3 pattern (DDDDDDSUUU)

- Runs: `results/p_73` (main grid, seeds 1-10); capacity as C1.
- Prediction from the linear model, with no 7:3 run: C_DL = 110.5, C_UL = 45.8 Mbps (measured
  values within 3%). Rule: adequate for shares 0-49%, so at the grid points 0, 10, 20, 25, 30
  and 40%, not at 50% and above. The 50% point is a knife edge (U/C = 1.005).
  Load/capacity in the 80-100% zone at 0% (D/C 0.93), 10% (D/C 0.84) and 40% (U/C 0.85): there
  S may fall below 95%. At 20-30% both directions are below 80%: S = 100% expected.

## C3. On-off traffic

- Every flow (both classes, both directions) becomes an on-off source with exponential on and
  off times and the same mean rate as in the paper (duty 0.5, peak rate twice the mean).
- Runs: `results/onoff50` (mean on and off 50 ms, main grid, seeds 1-10) and
  `results/onoff500` (mean on and off 500 ms, main grid, seeds 1-5).
- Prediction: with 50 ms bursts the adequacy ranges stay those of CBR within one grid point.
  With 500 ms bursts, points whose more loaded direction is above about 80% of capacity miss
  S >= 95% more often than with CBR, so the rule needs about 20% headroom for 95%.

## C4. Larger cell with 10 seeds

- Runs: seeds 6-10 added to `results/far_s60` (10% grid).
- Prediction: adequacy unchanged within one grid point (DDDSU 0%, DSUUD 10-20%, DSUUU 50%);
  the largest 95% half-width of S falls from 18 to at most 12 points.

## C5. A per-user resource-cost rule for unequal links

- For seed s, pattern p and direction d, a saturated run on the same seed (same UE positions
  and channel) gives each UE i its delivered IP rate x_i and, from the transport block trace,
  its share s_i of the data resource units allocated in direction d (all transmissions,
  failed and repeated ones included). rho_i = x_i / s_i is the rate UE i would get with all
  resources of direction d. A UE that offers r_i (IP level) needs r_i / rho_i of them.
- Per-user rule: sum_i r_i^d / rho_i^d <= 1 in both directions. With equal links it reduces to
  the rule of the paper. It has no fitted parameter.
- Runs: saturated runs with the transport block trace on seeds 1-10, all three patterns, both
  cells: `results/sat_tb` and `results/far_sat_tb` (DL: 20 smartphones at 15 Mbps DL; UL: 20
  AI devices at 10 Mbps UL, as in the capacity runs).
- Check first that a sweep run and a saturated run of the same seed see the same channel (per-UE
  median DL and UL MCS equal): `results/chan_check`.
- Prediction: in the larger cell (10 seeds) the per-user rule agrees with the simulated 95%
  verdict at clearly more points than the rule of the paper; most points that the paper's rule
  calls adequate but that miss 95% are called inadequate. In the baseline cell it agrees at
  least as often as the paper's rule.

## C6. Which points of the 74-of-75 agreement are out of sample

- Not a run: the run logs (`results/*/sweep.log`) and the commit holding the first draft of the
  rule (2026-12-01 16:59) date each point.
- Known before writing this file: the 39 + 36 points were run on 2026-12-01 between 16:32 and
  16:57 (main grid without 25%/75%, and the two rate sweeps), except the 25% and 75% points
  (17:14-17:17), which were run after the rule was written. Capacities on seeds 11-20 were
  measured at 17:17-17:21. The NR check (18 points) was run on 2026-12-05.

## C7. NR error model on the full grid

- Runs: `results/nr` extended to the main grid and seeds 1-10 (the existing 18 points use
  seeds 1-5 and stay).
- Prediction: the rule with the NR capacities (`results/nr_cap_*`, seeds 11-20) agrees at no
  fewer than 36 of 39 points; adequacy about DDDSU 0-20%, DSUUD 10-60%, DSUUU from 40%; the
  order of the patterns and the DL resource mismatch of DDDSU are as with the LTE-based model.

## C8. OFDMA with cell-scan beamforming

- Runs: `results/cellscan_ofdma`, `results/cellscan_tdma` (DDDSU, no AI devices, seeds 1-10).
- Prediction: with cell-scan beamforming, where UEs in different codebook beams carry different
  beam identifiers, OFDMA PF carries the 102 Mbps DL offer in full (S = 100%) in every seed,
  as TDMA PF does. This would confirm that the capacity loss in the paper comes from the shared
  beam identifier of ideal direct-path beamforming.

## C9. A realistic special slot

- Runs: `results/sslot10` (S = 10:2:2, main grid, seeds 1-10), `results/sslot6` (S = 6:4:4,
  main grid, seeds 1-5); DL and UL capacity on seeds 11-20 for both
  (`results/sslot10_cap_*`, `results/sslot6_cap_*`).
- Prediction: DL capacity falls in proportion to the DL data symbols: by 5.9%, 7.9% and 12.0%
  (10:2:2) and by 13.7%, 18.4% and 28.0% (6:4:4) for DDDSU, DSUUD and DSUUU, to 119.4, 87.0,
  54.7 and 109.5, 77.1, 44.8 Mbps. UL capacity unchanged. Rule ranges: 10:2:2: DDDSU 0-28%,
  DSUUD 17-70%, DSUUU 52-100% (grid: DDDSU 0-20%, DSUUD 20-70%, DSUUU 60-100%); 6:4:4: DDDSU
  0-28%, DSUUD 28-70%, DSUUU 63-100% (grid: DSUUD 30-70%, DSUUU 70-100%; no pattern adequate
  at 25%).

## Smoke tests run before this file (seed 1)

- DDDSU, 50% share, default options: identical to `results/main` (40 of 40 flows).
- DDDSU saturated DL, 10:2:2: 119.3 Mbps carried (default S slot: 126.7); the last DL data
  symbol of the S slot is 9 instead of 12.
- DSUUD, 50% share, on-off 50/50 ms: S = 100%.
- DDDSU, no AI devices, OFDMA PF with cell-scan beamforming: 102.1 Mbps DL carried, S = 100%.
- DDDDDDSUUU, 30% share: S = 100%.

## C10. Per-user rule under the NR error model (added 2026-12-14 23:30, after C7, before these runs)

- Why: on the full NR grid (C7) the rule of the paper agrees at 33/39 points; all six misses
  are points it calls adequate at loads of 0.77-0.95. The NR tables reach a higher MCS, which
  fewer UEs may reach, so the links may be less alike than with the LTE model. This hypothesis
  was formed after seeing C7; the test below is new.
- Runs: saturated runs with the transport block trace and the NR error model, seeds 1-10,
  all patterns, both directions: `results/nr_sat_tb_dl`, `results/nr_sat_tb_ul`.
- Prediction: the median min/max full-resource rate per run is lower than with the LTE model
  (DL 0.93, UL 0.75); the per-user rule calls at least 4 of the 6 missed points inadequate and
  agrees at no fewer than 33/39 points.

## Outcomes

Added on 2026-12-14 after the runs (about 2,150 runs, none failed); the sections above are
unchanged. Numbers come from `scripts/check_review.py` (per-UE shares from
`scripts/tb_shares.py`). The sweeps with new options ran all five patterns, so DDSUU and 7:3
also appear in C3, C7 and C9.

A note that applies to several items: the rule misses some points on the safe side, where one
direction is loaded 1-3% above capacity and S still reaches 95% (7:3 at 50%, U/C 1.01; DSUUD
and DDSUU at 25% with 6:4:4, D/C 1.03). A UE counts as satisfied with 95% of its bytes, so
a load slightly above capacity can leave every UE above the threshold.

- C1 (DDSUU): holds. Capacity 94.5 / 61.1 Mbps, equal to DSUUD (linear model 94.7 / 61.1).
  Seed-paired S difference to DSUUD at most -0.5 +- 1.1 points (at 70%). Adequate at 10-70%,
  as DSUUD.
- C2 (7:3): holds, with the 50% knife edge on the adequate side. Capacity 111.9 / 45.8
  (predicted 110.5 / 45.8, +1.3% in the DL). Adequate at 0-50%; at 50% S = 95.5% with
  U/C = 1.01. The rule with predicted capacities agrees at 25 of the 26 DDSUU and 7:3 points
  (miss: 7:3 at 50%, safe side). S at 0, 10, 20-30 and 40%: 98.5, 99.5, 100 and 100%.
- C3 (on-off): 50 ms holds. Adequate: DDDSU 0-20%, DSUUD 20-60%, DSUUU 50-100%, 7:3 0-40%
  (CBR: 0-20, 10-70, 50-100, 0-50), so no range end moves by more than one grid point. Rule
  60/65 (5 patterns); misses at loads 0.92-0.99, all called adequate. Lowest load with
  S < 95%: 0.92, as with CBR. 500 ms (5 seeds): adequate DDDSU 0-20%, DSUUD 25-60%,
  DSUUU 60-100%, 7:3 10-40%; rule 56/65, misses at loads 0.89-0.99; every point at load
  <= 0.80 reaches S >= 98%. So 20% headroom is enough for 95% with both burst lengths; the
  lowest failing load is 0.89 (500 ms). Only the long bursts cost delay: 95th percentile of
  the mean delay of satisfied flows 27.1 ms (CBR), 24.9 ms (50 ms), 67.2 ms (500 ms),
  over the five patterns.
- C4 (larger cell, 10 seeds): the confidence part holds (largest half-width 8.4 points, was 18),
  the adequacy part fails. Seeds 6-10 are less favourable than seeds 1-5 (S, seeds 1-5 / 6-10:
  DDDSU at 0% 98 / 92, DSUUD at 20% 95 / 91, DSUUU at 50% 95 / 86). With 10 seeds only
  DDDSU at 0% reaches 95% (95.0); DSUUD peaks at 93.0% (20-30%), DSUUU at 90.5% (50%). The
  paper's "DSUUD at 10% and 20%, DSUUU at 50%" rests on seeds 1-5 and does not hold with 10.
  The cost of a wrong pattern stays: at 50%, S = 47.0, 83.5, 90.5% for DDDSU, DSUUD, DSUUU.
  The paper's rule agrees at 16/33 points; all 15 points that violate it miss 95%.
- C5 (per-user rule): holds. Channel identity: per-UE median MCS equal for 80/80 UE-directions.
  Spread of full-resource rates (median over runs of slowest / fastest UE): baseline DL 0.93,
  UL 0.73; larger cell DL 0.125, UL 0.025. Baseline cell: 74/75 points, as the paper's rule, with
  a different miss (it fixes DDDSU at 25% and misses DSUUD at 70%, S = 96.5%, where 3 of 10
  seeds have a cost of 1.03-1.06). Larger cell: 32/33 points against 16/33. As only one of
  these points is adequate, the run level says more: the paper's rule calls 180 runs adequate
  and 51 of them reach 95%; the per-user rule calls 39 adequate and 31 reach 95%. Runs right
  per rule: 201/330 against 302/330. Every run with a per-user cost <= 0.9 is adequate
  (27/27). Of the 291 runs it calls inadequate, 20 reach 95%, all at exactly S = 95%: one
  UE of 20 is not served, which S allows and the rule, a condition for serving every UE,
  does not.
- C6: points run before the rule was written: 69/69; after: 5/6 (miss DDDSU 25%); first NR
  check (2026-12-05): 17/18. Out of sample in time: 22 of 24 points.
- C7 (NR, full grid, 10 seeds): fails. The rule agrees at 33/39 (predicted >= 36). All six
  misses are points it calls adequate, at loads 0.77-0.95, with S 89.0-94.5%. Adequate:
  DDDSU 0-20%, DSUUD 20-75%, DSUUU 40-100%, 7:3 0-50% (predicted DDDSU 0-20, DSUUD 10-60,
  DSUUU from 40). The order of the patterns and the idle DL of DDDSU (42.6% at 50%) are as
  with the LTE-based model. NR capacities: 160.4 / 36.5, 119.5 / 73.1, 78.6 / 109.7 Mbps.
- C8 (cell-scan): holds for the carried rate, not for "S = 100% in every seed". OFDMA PF carries
  101.9 +- 0.4 of 102.3 Mbps (direct-path: 64.3), S = 99.0% (two seeds at 95%); TDMA PF
  101.9 +- 0.2, S = 99.5% (one seed at 95%).
- C9 (special slot): the capacity part holds to the third decimal. DL capacity relative to
  the default S slot: 0.941, 0.921, 0.881 (10:2:2) and 0.864, 0.815, 0.721 (6:4:4) for DDDSU,
  DSUUD, DSUUU (predicted 0.941, 0.921, 0.880 and 0.863, 0.816, 0.720); DDSUU and 7:3 follow
  the same formula; UL unchanged. 10:2:2: adequate DDDSU 0-20%, DSUUD 20-70%, DSUUU 60-100%,
  as predicted; rule 63/65. 6:4:4: DSUUD 25-70% (predicted 30-70), DSUUU 70-100% as
  predicted; "no pattern adequate at 25%" fails (DSUUD 96%, DDSUU 98%, at D/C 1.03); rule
  61/65.
- C10 (per-user rule, NR error model): holds. The NR tables spread the links more: median
  slowest / fastest full-resource rate DL 0.57, UL 0.40 (LTE-based model: 0.93, 0.73). The
  per-user rule calls 4 of the 6 points missed by the paper's rule inadequate and agrees at
  35/39 points (paper's rule 33/39), but it misses 2 adequate points that the paper's rule
  gets right, and at the run level the two rules are close (355/390 against 349/390 runs
  right). So link spread explains part of the NR misses, not all.

Correction (2026-12-15): `check_review.py` took the upper middle value of an even-sized list as
the median, and compared the CBR delay of three patterns with the on-off delay of five. The C3
delay and the C5 and C10 spreads above are the corrected values (before: 23.6 ms; 0.75; 0.15 and
0.04; 0.61). The figures quoted in the predictions are left as written. No verdict changes.
