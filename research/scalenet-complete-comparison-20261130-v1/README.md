# Actual ScaleNet: complete direct-edit and gradient comparison

**Evidence date: 2026-11-30. Status: both studies completed; direct-edit DEV admission failed.**

This report preserves the complete fixed-budget comparison on two authentic
ScaleNet parents. The 30-program direct-edit selection per parent improved its
declared TRAIN objective but failed the fixed DEV gate on both parents.
Of 36 gradient trials, four passed that same DEV comparison at the primary
128-step endpoint: three full-parameter trials on the full parent with original
centers, and one scale-aware head trial. The historical held split does not
show a consistent two-metric gain across the successful full-parameter group.
These results do not establish an advantage for direct editing over training.

The report contains aggregate scores and integrity commitments. Original
weights, features, data, private source and host paths are not included.

## 1. Actual inputs, measures and interpretation

Both parents contain 30 F32 state tensors and 1,047,612 stored words.
The fixed representation pools 692 coordinates, projects to 64, subtracts
view-specific centers and applies three 64-to-16 normalized retrieval heads.
The three views are image, text and audio. These are retrieval experiments;
neither their labels nor their metrics represent financial profit.

The full checkpoint is 4,200,045 bytes, SHA256
`79afa01977a492080f97022849071cdb5af9e29abea5445a7a51301a3de1fdd3`.
The noprice checkpoint has the same byte length, SHA256
`b454fc2115e0be1b5df7e2ac0d7a2ad2e638a178fcad989e7b7601261e267a19`.
The complete private original source is committed by SHA256
`434c0cab40491d6049b44ee74d3b7ab57b07bd2676d2a6e365a7f2caf96ae3bb`.

All methods share the same frozen 2,048 TRAIN photo pairs. DEV contains the
same 1,000 photo IDs with one caption per view; the historical held split
contains the same 1,000 other photo IDs with all five captions. The original
six retrieval directions, original tie ordering and original metric formulas
are reused. R10 and MRR below are fractions, averaged over those six directions.

The DEV rule is **strictly higher mean R10 and nondecreasing mean MRR** against
the original parent. It is a deterministic engineering rule, not a statistical
test or evidence of population generalization. The held split was observed in
earlier work and is descriptive throughout. No held-result selection, early
stopping, seed replacement or automatic scientific retry occurred.

| Parent | Original DEV R10 | Original DEV MRR | Historical held R10 | Historical held MRR |
|---|---:|---:|---:|---:|
| full | 0.02950000 | 0.01745401 | 0.02026667 | 0.01184659 |
| noprice | 0.03016667 | 0.01802095 | 0.02096667 | 0.01226829 |

## 2. Gradient factorial: every primary endpoint

The design is 2 parents x 2 center conditions x 3 update methods x 3 fixed
order seeds = 36 trials. ORIGINAL retains each parent center. TRAIN_MEAN uses
the already frozen TRAIN-only center from the earlier direct fit. Original
head weights are retained at step zero; heads are not reinitialized.

HEAD_BP updates the original heads on the frozen qualified 64-dimensional
cache. HEAD_SCALE_AWARE_BP uses the declared scale compensation. FULL_BP
updates the originally trainable full model, while its projection buffer
remains fixed. Each trial uses AdamW, learning rate 0.002, betas (0.9,0.999),
epsilon 1e-8, weight decay 0.01, clip 1, batch 24 and microbatch 8, with
foreach disabled. The primary endpoint is 128 updates; step 32 is a retained
secondary description and cannot replace a failed primary endpoint.

The scale-aware variant uses the frozen factors 59.38393 and 60.58692
(rounded here), transforming learning rate, epsilon, decay and clipping as
specified in its source. The clipping implementation's additive stabilizer
prevents a claim of exact scale equivalence. It remains a declared empirical
control, not a proof that AdamW is scale invariant.

Every row below is the mean of **all three** fixed order seeds.
Order seeds are not independent trained parents.

| Parent | Center | Method | DEV R10 | DEV MRR | Held R10 | Held MRR | DEV passes |
|---|---|---|---:|---:|---:|---:|---:|
| full | ORIGINAL | FULL_BP | 0.03055556 | 0.01788485 | 0.02050000 | 0.01162852 | 3/3 |
| full | TRAIN_MEAN | FULL_BP | 0.02877778 | 0.01639802 | 0.02032222 | 0.01210515 | 0/3 |
| full | ORIGINAL | HEAD_BP | 0.02927778 | 0.01742211 | 0.02056667 | 0.01177689 | 0/3 |
| full | TRAIN_MEAN | HEAD_BP | 0.02594444 | 0.01472185 | 0.01832222 | 0.01082888 | 0/3 |
| full | ORIGINAL | HEAD_SCALE_AWARE_BP | 0.03116667 | 0.01727554 | 0.02052222 | 0.01230664 | 1/3 |
| full | TRAIN_MEAN | HEAD_SCALE_AWARE_BP | 0.02633333 | 0.01434863 | 0.01715556 | 0.01028622 | 0/3 |
| noprice | ORIGINAL | FULL_BP | 0.02755556 | 0.01605119 | 0.01960000 | 0.01099885 | 0/3 |
| noprice | TRAIN_MEAN | FULL_BP | 0.02838889 | 0.01564414 | 0.01920000 | 0.01138950 | 0/3 |
| noprice | ORIGINAL | HEAD_BP | 0.03061111 | 0.01773547 | 0.02041111 | 0.01235549 | 0/3 |
| noprice | TRAIN_MEAN | HEAD_BP | 0.02600000 | 0.01423358 | 0.02166667 | 0.01248484 | 0/3 |
| noprice | ORIGINAL | HEAD_SCALE_AWARE_BP | 0.03183333 | 0.01760909 | 0.02047778 | 0.01247585 | 0/3 |
| noprice | TRAIN_MEAN | HEAD_SCALE_AWARE_BP | 0.02622222 | 0.01437914 | 0.02041111 | 0.01146677 | 0/3 |

The full/original FULL_BP group improves both DEV averages, but its historical
held MRR mean is below the original parent's. The noprice FULL_BP groups fail
the DEV rule. Recentring frequently hurts DEV despite being an exact
TRAIN-mean computation. These observations argue against identifying stale
centers as a defect solely from their distance to the current TRAIN mean.

All 72 measured step-32/step-128 endpoints are in
[gradient_endpoints.csv](gradient_endpoints.csv). The machine-readable
[comparison_scalars.json](comparison_scalars.json) preserves their original
six-direction scores, snapshot commitments, all group means and failure flags.

## 3. Finite direct-edit program: exact scope of optimization

This follow-up was designed after earlier negative direct edits and partial
gradient evidence. Its own source, candidate family, TRAIN selector and
cost limits were frozen before execution. It is exploratory follow-up work,
not an experiment preregistered before all earlier observations.

For each parent, the existing three-view CCA proposal is aligned to the
original heads using one common 16-by-16 SVD rotation. Each aligned view head
is scaled to the original head's Frobenius norm. The fixed grid contains:

- center interpolation alpha in {-0.5, 0, 0.25, 0.5, 1};
- head interpolation beta in {0, 1/16, 1/8, 1/4, 1/2, 1};
- exact untouched KEEP at alpha=0, beta=0.

All 30 candidates use the complete original 2,048-pair normalized InfoNCE
objective, temperature 0.15 and all six directional cross-entropies.
The winner minimizes the computed finite F32 loss; ties prefer KEEP, then
the fixed index. The selection receipt is committed before any selected
candidate's DEV or held evaluation. A failed DEV gate has no fallback to
another candidate. The unmodified CCA reference is retained separately.

This is the optimum over the **declared 30 computed candidate losses**.
It is not a global optimum of the continuous weight space. In particular,
CCA optimizes a spectral surrogate and normalization makes the original
InfoNCE objective different.

| Parent | Selected alpha | Selected beta | KEEP TRAIN loss | Selected TRAIN loss | DEV R10 | DEV MRR | DEV gate |
|---|---:|---:|---:|---:|---:|---:|---|
| full | 0 | 1/16 | 7.3486204147 | 7.3455419540 | 0.0293333333 | 0.0177122176 | FAIL |
| noprice | 0.25 | 0.25 | 7.3676271439 | 7.3606925011 | 0.0298333333 | 0.0161062763 | FAIL |

The selected full candidate's historical held R10/MRR are
0.0212666667/0.0118993651; the noprice values are
0.0208666667/0.0124992931. These descriptive observations do not override
either failed DEV decision.

Every candidate loss and selected index appears in
[finite_grid_train.csv](finite_grid_train.csv). All 60 candidate losses,
both selected evaluations and complete parent-restoration flags are
retained in the JSON. Measured raw head norms stay far above epsilon; none
of the evaluated conditions has a zero or below-epsilon raw norm. Thus the
observed failures cannot be attributed to a sampled near-zero normalization
exception. This does not prove a bound for unobserved inputs.

## 4. Complete compute accounting and fair-comparison limits

The studies match starting parents, TRAIN pair population and recorded
scientific endpoints. They do **not** have equal total compute or identical
negative-gallery grants: the finite grid evaluates 2,048 negatives at once,
whereas gradient updates use batches of 24.

| Work scope | CPU seconds | Wall seconds | Other measured work |
|---|---:|---:|---|
| Complete 36-trial gradient owner | 3338.037719 | 2525.846434 | 4,608 optimizer updates |
| HEAD_BP training bodies, all 12 trials | 42.393275 | 44.577908 | 1,536 updates; 0 encoder calls |
| Scale-aware head training bodies, all 12 trials | 39.946450 | 41.605520 | 1,536 updates; 0 encoder calls |
| FULL_BP training bodies, all 12 trials | 1738.510072 | 1368.595286 | 1,536 updates; 27,504 encoder forward calls |
| Complete finite-grid owner, both parents | 50.302180 | 53.321311 | 2 SVDs; 0 encoder calls; 0 gradient calls |

Training-body times are nested inside the complete gradient measurement and
must not be added to it again. Every method's twelve training bodies include
13,752 no-grad and 13,752 grad readout passes, 220,032 forward rows and 36,672
paired row presentations. FULL_BP has 13,752 encoder-backward entries.
Full-model snapshot acquisition adds 10,608 encoder calls and 336,000 rows;
the complete gradient study therefore makes 38,112 new encoder calls across
556,032 encoder rows. Evaluation has 5,472,000,000 rank-score entries.

The finite-grid study records 12,788 evaluated head calls (408,928 rows),
11,904 extra raw-head norm/parity calls (380,928 rows), 62 full TRAIN-objective
calls, 1,712,281,088 rank-score entries and 780,140,544 TRAIN-objective score
entries. There are no new encoder calls, eigensolver calls or optimizer
updates in that study. Previously acquired qualified features and the CCA
fit are reused; their earlier cost is not silently charged as zero for the
whole research project.

Original checkpoint creation and the earlier normalization, cache
qualification and CCA experiments are separate prior work. This report's
CPU totals are the new owners' measured process scopes, not project-wide
energy consumption or provider billing.

## 5. Protection, receipts and remaining scientific blockers

Both completed studies verified the original inputs and all 30 state tensors.
Every candidate/trial restores the complete original parent. The original
checkpoint files remain unchanged; there is no production adoption or broker
operation. Engineering PASS means source/execution/protection checks passed,
not that a scientific quality gate passed.

| Complete private artifact | Bytes | SHA256 |
|---|---:|---|
| Gradient RESULT.json | 606001 | 1f60e920325266d17990ed697127d61cea8e6f6ef7c948373966a53dee4811d6 |
| Finite-grid RESULT.json | 705229 | 8b688081d176838f5a812ac0ca08ea47d5cb0a7a4854142911345564ce92e673 |

Root independently reconstructed both complete JSON byte streams from their
bounded parts and verified these SHA256 commitments before extracting the
public scalar tables. Commitments establish byte identity; they are not
external signatures or independent model efficacy evidence.

The current results leave three concrete research tasks. First, test whether
the fixed projection discards useful information already present in the
692-dimensional pooled state. Such an experiment needs actual new pooled
captures and a gradient comparator with the same writable P/W/c family.
Second, test state-path and reset hypotheses without changing the original
operator semantics or concealing failed interventions. Third, obtain
independent future observations for any claim of deployed financial value;
reusing this retrieval split cannot close that blocker.

The concurrently running four-arm trunk experiment is outside these
completed results. Its results will be reported separately without changing
these candidate sets or selection decisions.
