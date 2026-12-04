# Historical PenDigits source-group diagnostic

The fixed ridge head improves pooled historical-test accuracy by 3.0017
percentage points, while five of fourteen original source groups regress.
The fixed CE head improves all fourteen groups in net accuracy. Thus the
previous pooled gains do not imply the same distribution of benefit across
sources, and an analytic solver is not itself a retention policy.

This is a new disaggregation of **previously exposed historical data and already
frozen candidates**, not new training, fresh blind evidence, live user data or
an experiment measuring the effect of adding new training users. Every reported
forward uses the unchanged full 24-cell F32 physical model with one of four
previously sealed heads. No hyperparameters or candidates were selected here.

## What the source identity actually establishes

The pinned UCI ZIP contains original UNIPEN trajectories as well as the
normalized rows. Each original record contains three integers in `.COMMENT`.
The first matches its digit label; the other two are preserved as the literal
source-group token and sample token. Training has 30 groups of 247–250 records;
the historical test file has 14 groups of 249–250 records. Each within-split
(group, sample) pair is unique and sample tokens range from 1 through 250.

All 7,494 training and 3,498 historical-test labels agree in archive order.
An independently specified geometric reconstruction of each original trajectory
has exactly one normalized-row match within one integer coordinate unit in its
entire split. It reproduces 7,482 training and 3,487 test rows exactly; all
remaining coordinate deviations, each at most one unit, are retained in the
results. This corroborates the row mapping without pretending to have recovered
the original preprocessing implementation byte for byte.

The archive metadata and [official UCI page](https://archive.ics.uci.edu/dataset/81/pen-based+recognition+of+handwritten+digits)
describe 30 training writers and 14 different test writers. However, the metadata
does not explicitly define these `.COMMENT` fields. Their interpretation as
writer identifiers is a strong inference, not an authenticated identity fact.

**Identity is `(archive split, raw group token)`.** The test file restarts at
tokens 1–14, so bare tokens are reused across splits. Attempt 1 incorrectly
asserted global token disjointness and failed after its fixed forwards, before
displaying grouped outcomes. Its complete script, plan, lock and failure remain
under `attempt_1/`. The corrected run retains the exact same within-split
grouping, candidate set, preprocessing and metrics. It does not relabel sources
to fabricate global identities.

## Paired historical-test results

Changes below compare each fixed candidate with the original checkpoint.
All differences are percentage points. Group mean weights every source group
equally; sample pooled weights each row equally.

| Fixed candidate | Pooled change | Group mean | Median group | Worst group | Regressing groups |
|---|---:|---:|---:|---:|---:|
| Ridge | +3.0017 | +2.9999 | +3.6000 | −5.2209 | 5 / 14 |
| CE | +10.4917 | +10.4912 | +10.8201 | +2.0000 | 0 / 14 |
| LDA | +3.7736 | +3.7720 | +2.4000 | −2.8112 | 1 / 14 |

Each cell below is `old errors fixed / old correct predictions broken`.
Group tokens in this table belong only to the historical-test file.

| Group | Rows | Ridge | CE | LDA |
|---|---:|---:|---:|---:|
| 1 | 250 | 9 / 16 | 34 / 4 | 14 / 13 |
| 2 | 249 | 13 / 1 | 29 / 4 | 14 / 2 |
| 3 | 250 | 9 / 1 | 24 / 3 | 8 / 3 |
| 4 | 250 | 32 / 2 | 31 / 2 | 27 / 8 |
| 5 | 250 | 12 / 19 | 22 / 8 | 15 / 12 |
| 6 | 250 | 9 / 5 | 46 / 1 | 11 / 4 |
| 7 | 250 | 32 / 2 | 37 / 2 | 31 / 3 |
| 8 | 250 | 12 / 17 | 12 / 7 | 11 / 7 |
| 9 | 250 | 15 / 5 | 29 / 0 | 7 / 5 |
| 10 | 250 | 17 / 5 | 20 / 2 | 14 / 1 |
| 11 | 250 | 4 / 9 | 28 / 4 | 8 / 6 |
| 12 | 250 | 29 / 13 | 43 / 3 | 34 / 9 |
| 13 | 250 | 30 / 10 | 37 / 8 | 23 / 5 |
| 14 | 249 | 1 / 14 | 27 / 4 | 1 / 8 |

CE's positive net change in every group does not preserve every individual old
success. For example, group 8 fixes twelve errors but breaks seven successes.
All per-group accuracies, NLL, multiclass Brier scores and paired comparisons
against both the original and fixed CE checkpoint are in `results.json`.

The exposed training split also has regressions: ridge improves its pooled
accuracy by 4.0833 points but regresses on 6 / 30 source groups; LDA improves
by 5.0707 points but regresses on 4 / 30, with one tie. CE improves all 30 groups.
These are training-population diagnostics, not held-out generalization measures.

## Repetition changes counting, not independent information

Keep all predictions fixed and repeat each candidate's worst observed source
group. The worst-group selection is an explicitly outcome-dependent stress
diagnostic. It is not a claim about how often any real source appears.

| Candidate | Ordinary pooled change | Worst group ten copies | Worst group 100 copies | Group mean, unchanged |
|---|---:|---:|---:|---:|
| Ridge | +3.0017 | −0.2091 | −4.1991 | +2.9999 |
| CE | +10.4917 | +7.1677 | +3.0515 | +10.4912 |
| LDA | +3.7736 | +1.2023 | −1.9930 | +3.7720 |

Uniformly repeating every row ten times leaves every pooled difference exactly
unchanged. None of these copies is a new independent observation or a new user.
No model was refitted under different source weights. The calculation exposes
metric sensitivity to population weighting; it does not establish the result
of a differently weighted training objective.

## Reproducibility and cost

The original test output exactly reproduced the frozen scalar-output SHA256
`cd6ae86eb645f766f369b1eb0ea675a6e3c1f9cf17de91e94b55662ff7096abb`.
All four models have identical encoder prefixes and produce identical feature
bits. Complete model hashes, original/normalized member hashes, coordinate
deviations and runtime identities are recorded in `MANIFEST.json` and the results.

The successful run used 2.6033 process CPU seconds plus 0.0453 seconds in gzip
children and 2.6419 measured wall seconds. The scope includes imports, mapping,
eight complete model forwards, metrics and result writes. It excludes interpreter
startup, final manifest writing and research. Attempt 1's measured tool wall
time was 2.7410 seconds; its CPU time was not separately instrumented. Both runs
used one BLAS thread and no optimizer or accelerator. The complete probe was
bounded by a 30-second CPU limit per process and stayed far below the requested
budget. Metadata exploration before the sealed probe was separate read-only work.

`results.json` SHA256:
`e7ad0e422ef74226d9d284f558c555855385bbc55064adf47335af1e3c7b8339`.

Reproduce by copying `PLAN.md`, `probe.py` and the retained `attempt_1/` evidence
to a fresh result directory and
providing the same pinned source files at the recorded path. The script refuses
to overwrite its plan lock or result files. Original source files, prior
candidate seals and previous experiment directories are never modified.
