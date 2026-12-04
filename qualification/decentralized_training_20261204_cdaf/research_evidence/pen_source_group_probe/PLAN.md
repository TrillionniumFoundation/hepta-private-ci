# Frozen historical source-group diagnostic

This probe is fixed before computing source-group performance. It does not fit,
select or edit any model. It analyzes the four already frozen seed-17 checkpoints:
original, ridge, CE L-BFGS and LDA. Their official-test outcomes were previously
published. Neither the historical test split nor a new partition of its rows is
fresh blind evidence. The encoder and final edited heads used the original
training population; all current training rows are historically exposed too.

The pinned archive is SHA256
`1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64`.
The original and candidate identities are hard-coded in the implementation.
Only outputs in this diagnostic's directory may be written. Use one CPU process,
one BLAS thread, no GPU, no downloads, no optimizer and a hard 30-second CPU limit.

## Source mapping before performance

Both archive splits have original UNIPEN trajectories and the normalized
17-column rows used by the checkpoint. Parse each original `.COMMENT` as its
literal three integer fields (label, source-group token, sample token), retaining
the archive order. Require a unique (source-group token, sample token) per split,
equal row counts, and exact label agreement with the normalized rows. Never infer
users from row indices or invent identities by random splitting.

Before seeing grouped model outcomes, freeze this coordinate corroboration:
concatenate recorded pen strokes in order, interpolate eight equal-arc-length
points including endpoints, floor the interpolated coordinates, normalize each
nonconstant coordinate axis to 0..100 and round to nearest even; a constant axis
remains zero. Require each reconstructed
row to match its ordered normalized row within one integer coordinate unit, and
to be the unique such match in the entire normalized split. Record exact matches
and all deviations. This is an empirical row-mapping check, not a claim that the
original preprocessing implementation has been recovered exactly.

The archive's `.names` files state 30 training writers and 14 test writers, but do
not define the three `.COMMENT` fields. Matching counts, sample ranges, cohort
separation and coordinate reconstruction can support the inference that the
second field is a writer identifier. Results must call it a source-group token
and label writer semantics as an inference. No authenticated user identity is
established by these files.

Identity correction before any grouped performance was displayed: attempt 1
completed its mapping and fixed forwards, then rejected a cross-file uniqueness
assertion. The test archive reuses tokens 1..14, while training uses 1..30. Retain
attempt 1's plan, script, lock and failure. The unchanged within-split grouping
is scoped by `(archive split, raw group token)`; bare token equality across
files does not identify the same person. No preprocessing, model, sample or
metric changes follow this metadata correction.

## Fixed evaluations and sensitivity calculations

For each split, run the four immutable checkpoints once through the existing
complete C F32 scalar forward; require identical features for all four. Require
the original official-test output to match the previous frozen output SHA256.
Record each group's sample counts, correct count, NLL and multiclass Brier, plus
paired fixes and breaks against the original and the fixed CE reference.

For each nontrivial comparison report the sample-pooled accuracy difference,
equal-source-group average difference, worst and median group difference, and
numbers of improving, tied and regressing groups. These are descriptive effects,
without confidence intervals or population-wide claims from repeated test use.

Keep predictions fixed for replication sensitivity: uniformly copy every row
ten times, or copy all rows of the worst observed group ten and one hundred
times, resolving a worst-group tie by the numeric group token. Compute the new
sample-weighted accuracy difference and the unchanged equal-group difference.
The worst-group choice is explicitly an outcome-dependent stress diagnostic,
not an independent test. Copies are repeated weights of existing data, never
new users, independent samples or additional training. No model is refitted.

Write complete row mappings, metrics, source/code/runtime hashes and cost scope.
Do not overwrite any prior experiment or candidate seal. If a required mapping
or replay check fails, report the failure instead of adapting the algorithm to
the observed test outcomes.
