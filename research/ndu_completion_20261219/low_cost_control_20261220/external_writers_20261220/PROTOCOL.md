# Frozen external-writer evaluation: UCI optdigits training partition

Fixed before acquiring or examining the external archive. Evaluation only:
no training, fitted preprocessing, policy/seed selection or modified helpers.

## Source and inclusion

Official source: https://archive.ics.uci.edu/dataset/80/optical+recognition+of+handwritten+digits
DOI: 10.24432/C50P49. License: CC BY 4.0; credit UCI and dataset creators.
UCI describes 30 writers in `optdigits.tra` and 13 different writers in
`optdigits.tes`; individual writer ids are not exposed. scikit-learn's
`load_digits` is the 1797-row test partition. This is a new source partition
for these frozen models, separate from the reused 360-row development cohort.

After all sources and SOURCE_FREEZE.json are published, root downloads the
original ZIP through the official page and retains resolved URL, bytes, SHA256
and acquisition receipt via acquire_source.py. Preparation, export and scoring
never download data. Required ZIP members are
exactly `optdigits.tra` (3823 rows) and `optdigits.tes` (1797 rows), 65 integer
columns: 64 pixels in [0,16] plus a label in [0,9]. Malformed structure, missing
or duplicate members, source mismatch or empty retained cohort fails the entire
preparation; these are not sample exclusion choices.

First reconstruct all original clean pixels and labels from the frozen bundle
in original id order, demanding exact agreement with every `.tes` row. Exclusion
of `.tra` uses ONLY 64 integer pixels: exclude any exact match to the original
1797 images and any repeat of an earlier external row; retain the first external
occurrence unless it overlaps the original set. Preserve every raw-row mapping,
reason, first duplicate row and matching original ids. Labels never decide
exclusion. Evaluate all retained rows without class balancing or outcome filters.

Input id = 1000000 + zero-based original `.tra` row, unchanged by exclusions.
Normalize pixels to float32 /16; then the existing corruption algorithm exactly:
PCG64 default_rng(SeedSequence([20261220,id])); choose sigma from [.05,.2,.4],
add Gaussian noise, clip to [0,1], draw visibility >=.3, and mask. Inputs contain
64 observed pixels and 64 visibility bits. One corruption per original row;
no external mean/std, augmentation search or resampling. Save separate inputs,
targets, corruption metadata and the complete exclusion map.

## Frozen models, output laws and scoring

Freeze all nine preconditioned raw actors, three joint generators (1103,2207,
3301), the retained external classifier and existing validation selection.
Modes remain greedy for confidence/state/blind/original; static_T is the primary
comparator. Keep all five static diagnostics STOP/T/TI/I/IT: nine policies per
seed, all reported. No target can choose a mode or route. Features, masks,
penalties, 18000 budget, 288/1536 actor MACs and generator costs are unchanged.

Export reads only external inputs, models and identity metadata. Fixed batches
of 64 save generator probabilities, one shared set of continuous payloads and
four selected actor laws, sufficient to reconstruct all 320 terminal leaves.
No quantization or lossy compression. Validate mass normalization and budgets.
Retain the completed export manifest before a separate scoring process opens
targets. Scoring performs no neural generation or actor selection.

Report complete retained-cohort expected G/J/MAC, each seed's paired differences
against validation-selected static_T and the three-seed mean. Retain every
input's metrics, routes, positive/negative/zero paired-difference counts and all
ten label-class diagnostics. Retain text/image accuracy, weighted MSE,
consistency and joint success. The unchanged external classifier is an imperfect
diagnostic; also report its clean-target and corrupted-input accuracy.
No external bootstrap: unavailable writer ids prevent writer-level resampling
or writer-population confidence intervals.

A separate fixed single-path stage uses existing checked_rollout for five
selected strategies x three seeds x every retained input. Text draws use
SeedSequence([20261220,model_seed,input_id]) as before, shared across arms.
Keep payloads, actual Linear inventories, route/STOP checks and random seeds.
Sampled paths and the exact terminal law remain separate estimates. No HIA
execution or wall-clock acceleration claim is part of this protocol.

## Execution and retention

Stages: prepare_cohort.py -> export_laws.py -> score_laws.py -> analyze.py;
optionally run_paths.py export -> run_paths.py score -> analyze.py, unchanged choices.
Use OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 and the retained NumPy environment.
Every destination is new. Preserve source freeze, official archive, acquisition
metadata, exclusions, arrays, manifests, stdout/stderr and exit status. Retain
failures; do not overwrite, tune or silently retry. Changed source/protocol
requires a separately identified run. Do not execute before the full source
freeze is published; intermediate staged commits alone are insufficient.
