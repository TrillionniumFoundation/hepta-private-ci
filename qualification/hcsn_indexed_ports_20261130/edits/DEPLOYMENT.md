# Complete deployment and held-out scoring time

The comparison uses 288 fresh Python processes. Each seed/fold runs four candidates in deterministic randomized order. All candidates start from the same raw archives, sample identities and fitted 64-wide parent. The inputs supplied to each edit, and argmax labels implied by its parent anchors, were hashed and checked equal. The soft BP comparator uses full parent score targets, the hard BP comparator uses exactly the same hard labels as QDA. The QDA and BP objectives differ because modeling class-conditional distributions and discriminative regression are different operations.

Timing starts in the driver before Python startup. It includes imports, archive hash checking and decoding, pixel reduction or text parsing, sample selection, normalization, parent construction, target preparation, fitting, conversion into deployable parameters, full held-out inference, model writing with fsync, SHA-256, model reload, a second full held-out inference and exact before/after equality verification. Each process writes its own NPZ in a new temporary directory. File-system cache is under normal OS management; repeated starts do not ensure physically cold disks. The three per-corpus drivers ran on the shared ROG host. No extrapolation to other hardware follows from single-host wall times.

| Corpus | Quadratic boundary, total ms | BP soft, total ms | BP hard, total ms | Paired soft-BP / quadratic median (seed-bootstrap 95% interval) | Both quality and faster, vs soft / vs hard |
|---|---:|---:|---:|---|---:|
| UCI Optical Digits | 320.65 | 388.60 | 405.84 | 1.165 (1.111–1.266) | 20 / 20 out of 24 |
| MNIST | 785.85 | 849.30 | 830.04 | 1.079 (0.983–1.140) | 15 / 17 out of 24 |
| USPS | 1,928.21 | 2,028.42 | 2,045.54 | 1.014 (0.966–1.191) | 11 / 14 out of 24 |

A qualifying pair has new and old 10-way accuracy each within one absolute percentage point or better, plus shorter fresh-process duration. Ratios use matched per-run clocks; taking a ratio of independent marginal medians gives a different statistic. The intervals are descriptive conditional on this one run. They use 20,000 paired bootstraps over the 12 seeds, keeping both class orientations together (random stream 9331; sequential corpus order UCI, MNIST, USPS). Hard-BP ratios were 1.227 (1.126–1.337), 1.051 (1.030–1.095), and 1.078 (1.035–1.213).

| Boundary network stage median in ms | UCI | MNIST | USPS |
|---|---:|---:|---:|
| Raw archive checks and decode | 18.03 | 459.71 | 1,642.08 |
| Parent fit | 4.84 | 3.29 | 3.37 |
| Statistics and new parameters | 1.51 | 1.45 | 1.58 |
| Assemble deployable boundary parameters | 0.08 | 0.08 | 0.08 |
| Persist and fsync | 0.71 | 0.77 | 0.77 |
| Hash and restore | 0.65 | 1.04 | 1.08 |
| Restored full-test inference | 3.15 | 16.41 | 3.71 |
| Verify predictions and score | 0.24 | 0.74 | 0.29 |

Stage medians need not add to the overall median. The saved classifier occupied 64,384 bytes with QDA versus 45,104 bytes with the 64-wide BP model. With identical stored QDA parameters, evaluating squares arithmetically matched the boundary transport's output decisions on every held-out observation and used 1.09, 5.29 and 1.26 ms for restored full-set inference. The comparison supports fast statistical parameter construction, with a roughly 3× inference cost relative to ordinary quadratic arithmetic for these implementations. The raw-to-deployed speed benefit varied by corpus and process. Under identical hard supervision, mean BP new/old accuracy was 87.97%/83.91% on UCI, 78.12%/67.79% on MNIST, and 83.95%/78.13% on USPS.

The complete stage breakdowns and score digests are in e2e_trials.json.gz, SHA-256 167c8cb30658f979dc77ecb815d98a81cd18180c892c347b0d5593b2693fc4f1. Run e2e.py once per corpus and summarize_deployment.py e2e to regenerate.
