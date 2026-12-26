# Two visible bits and the same 539-byte allowance

Use [the existing exposed telecom sample](../direct_few/PLAN.md),
[prior duplicate sensitivity](../direct_affine/EXCLUSION.md) and
[previous one-bit benchmark](../direct_branch/PLAN.md). No new tasks
or external actions. Keep the original held middle 50 and all twelve
teacher, direction and 8/16/32 support-size combinations. Do not train
or select a vocabulary, threshold, support pattern or prior by scores.

## States and comparisons

Keep the old last assistant call flag as the high bit. Use each of
these three low bits independently.

1. Primary. The first visible user flag as in the one-bit benchmark.
2. Whether the second most recent visible assistant action was a call.
   Use historical index 6, treating the missing action as zero.
3. The fixed lexical projection from the earlier negative control.
   It can carry real information from the current visible user. The
   signs and hashed token mapping do not use fitted vocabulary.

Use the original prefix filters. Validate that changes of the current
assistant output, tool arguments and future cannot affect these bits.
Report distinct observed states, missing and unrepresented query cases.
Run each setting with only local support and with shared support. In
each use unsmoothed conditional proportions and a separate fixed parent
prior of one task (or one event in event-weighted mode) at the
corresponding high-bit rate. Empty children use that parent, and an
empty parent uses the overall prevalence. No credit for either local
recipient or a version that does not affect predictions.

## Wire

The owner with the most data can hold at most four whole support tasks
with 32 decisions each. Check counts at each receiver and reject overflow.
Pack eight joint branch-label event counts in one byte each. Produce
these counts and the 8-byte body with a compiled HIA v9 counting
kernel, checked against C, Python and HIA Core. For task weighting
use each whole task's exact rates, then round each owner's eight local
means to the nearest multiple of 1/255, ties to even. The root keeps
its own exact values. Transmit an actual four-entry Q16 probability
table in the original return frame. Keep the 7 confirmations.
Cross-check each compressed prediction against uncompressed exact
conditional proportions with the same prior, including any fallback.
Bound the effect on target Brier conditional on observed cell masses,
and compare bound to actual differences. Explicitly test 128 events in
one cell and rejection of 129 events, malformed state and padding.

## Criterion

The primary choice uses shared task weighting, the first-user bit and
one-task parent prior. Compare to the shared one-bit task-weighted
version, the shared two-bit random control with the same smoothing and
weighting, and local-only identical states and prior. Average events
per task, report Brier and hits at strict >.5. Resample 50 paired tasks
20,000 times using seed 24123131 and Bonferroni tails .025/36.
Require negative upper bounds on all 36 loss differences. Keep all
raw alternative comparisons including the other structural cue, the
compressed affine calibration and cold distributed single direction.
Report post-exposure limits, construction, application bytes, fit and
scoring times. Two independent runs must match on every non-clock field.
