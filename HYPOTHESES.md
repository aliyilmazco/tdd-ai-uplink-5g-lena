# Expectations recorded before the main results

When this file was written (1 December 2026, times in Europe/Istanbul):

| Time | Event |
| --- | --- |
| 16:25 | ns-3 build and the stock `cttc-nr-demo` check finished |
| 16:27 | this file written, before `sim/tdd-ai-uplink.cc` was run for the first time |
| 16:28-16:29 | first run of the scenario (`results/smoke`) |
| 16:30 | six short diagnostic runs (`results/diag`) |
| 16:31 | one-seed pilot of the 12 design points listed below (`results/pilot`) |
| 16:32:44 | main sweep started |
| 16:33:00 | this file put under version control together with the code |
| 16:33:15 | first output of the main sweep |

The diagnostic runs and the pilot fixed the scheduler (TDMA PF, see the scheduler note in the
README) and the offered rates. The statements H1-H4 below were not changed by them and have
not been changed since.

These times cannot be checked from outside. This repository was published as a single snapshot,
so its history does not show them; they come from the author's working logs and file
timestamps. The first version of this header gave the writing time as "16:50" by mistake; it
was corrected to 16:27 on the same day. These are therefore expectations recorded before the
main results, not a formal preregistration.

## Research question

In a single 5G NR TDD cell with a fixed number of users, as the share of uplink-heavy AI
devices grows, which TDD frame pattern satisfies the demand of more users?

## Fixed design

- Patterns: DDDSU (`DL|DL|DL|S|UL|`), DSUUD (`DL|S|UL|UL|DL|`), DSUUU (`DL|S|UL|UL|UL|`).
  In 5G-LENA an S slot carries DL control, DL data and UL control, so the DL:UL data slot
  ratio is 4:1, 3:2 and 2:3.
- AI device share: 0, 25, 50, 75 % of a fixed user count (more levels may be added for
  resolution, never removed).
- Two device classes: smartphone (DL-heavy, about 10:1) and AI device (UL-heavy, about 1:8).
- Seeds: 10 independent runs per point; mean and 95 % confidence interval.

## Metrics

- Primary: satisfied user ratio, per direction and for both directions together. A flow is
  satisfied when it delivers at least 95 % of its offered bytes inside the application window.
- Secondary: idle data resource ratio per direction (unused RE share in DL-data slots and in
  UL-data slots), and total carried cell traffic (Mbps).

## Expectations

- H1: With 0 % AI devices, DDDSU satisfies the most users.
- H2: As the AI share grows, uplink satisfaction under DDDSU falls first and fastest.
- H3: There is a crossover share above which a UL-heavier pattern (DSUUD or DSUUU) satisfies
  more users than DDDSU; we expect it between 25 % and 50 %.
- H4: At high AI shares DDDSU leaves a large part of its DL data resources idle while its UL
  resources are saturated (pattern–demand mismatch).

A result against any of these will be reported as it is.

## Outcome

H1 and H4 hold. H2 holds in part: uplink satisfaction under DDDSU is the first to fall, but
the steepest fall belongs to DSUUD (between 75 % and 80 %). H3 is not met as stated: DSUUD
overtakes DDDSU between 20 % and 25 %, just below the expected range. The numbers are printed
by `scripts/paper_numbers.py`.
