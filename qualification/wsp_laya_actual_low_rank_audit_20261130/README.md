# Actual HeptaTrader Laya checkpoint: geometry, data eligibility and compilation limits

This record concerns the original Laya resident candidate, not the separate
ScaleNet checkpoint and not the 85–48–4 Renewal research network. Collection
and analyses occurred on 2026-11-30 UTC. All private originals are retained
with this record. No production model was changed.

## What was actually established

The resident feed, trainer and evaluator services were active, but the sampled
control state had zero running training jobs, 114 completed jobs and two failed
jobs. The last candidate remained the one created on 2026-11-04 UTC. The
contemporaneous control/admission records identified memory-pressure and
training/future-window-fit restrictions. These are independently read files,
not an atomic distributed snapshot. The source-readiness snapshot also retained
24 unavailable inputs and an old latest quote. The old evaluator admission file
has an older timestamp and must not be presented as a current admission result.

Complete current and parent adapter files were read and hashed, together with
complete candidate manifests, the exact original job, current runtime files,
and selected original base-tensor ranges. The complete 643,835,514-byte base
file SHA was independently streamed by the remote read-only file-info tool.
Only 1,182,214 selected base bytes were transferred for the tensor analysis;
the full encoder payload has not been transferred or executed in this study.

| Object | Bytes | SHA-256 |
|---|---:|---|
| Current adapter | 9,988 | `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` |
| Parent adapter | 9,572 | `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73` |
| Whole frozen base, remote hash | 643,835,514 | `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204` |
| Whole original job dataset | 6,280,109 | `3d433188692b36ae93cef13192a79397f64e256a6788e0adc401b188e47452e9` |

The historical job and current service point to different runtime releases.
The two collected model.py versions differ in tokenizer loading, while the
resident adapter implementation and the current probability-calibration
implementation have identical pins. The historical training-v8 changes concern
parent screening/configuration. This does not establish complete release
equivalence. Future replay must bind the original job source, not silently
substitute the current service tree.

## The editable model is small, but its coordinates are redundant

The current adapter contains six finite F32 matrices and 2,379 scalar factors:

| Component | A | B | Effective mask | Measured factor ranks | Relative layer change |
|---|---|---|---:|---|---:|
| scorer.1 | 2 × 768 | 4 × 2 | 3,072 | 2, 2 | 0.000308449516 |
| scorer.3 | 1 × 768 | 1 × 1 | 768 | 1, 1 | 0.004688384198 |
| act_head.2 | 1 × 64 | 2 × 1 | 128 | 1, 1 | 0.001662791511 |

Relative changes above reconstruct original F32 factors and F16 base values
in F64. They describe geometry; they are not a replay of the original GPU
norm admission. The action head means ACT versus ESCALATE, trained on answer
correctness. Its two channels are not BUY/SELL or the Hepta Neuron Call/Put pair.

For a full-rank factorization BA, transformations (B,A) → (BG,G⁻¹A)
preserve the real-valued matrix. The generic continuous dimension is therefore
2(4+768−2) + (1+768−1) + (2+64−1) = 2,373. This subtracts six gauge dimensions
from 2,379 factor coordinates. It is not a count of distinct F32 programs.
Separate matrix products and base additions can break exact floating-point
invariance, so a factor-gauge edit still requires execution validation.

The final price row is 1 × 768. Rank one does not constrain its real-valued
matrix expressivity: any row can be factored with B=1. It does change optimizer
geometry. For w = w₀ + ba and ordinary Euclidean factor SGD, the first-order
effective update is −η(b²I+aaᵀ)∇wL. Exact dyadic evaluation gives condition
numbers 88,653.407987 for the parent and 1,937.764016 for the current adapter.
This is a concrete motivation to test direct effective-row editing. The
original optimizer is AdamW, however; these numbers are not a measurement of
its actual conditioning, convergence rate, or a causal explanation of failure.

## A scalar temperature edit cannot repair this training result

The original manifest retains paired raw probabilities for exactly 32 actual
training rows. This study reanalyzes those saved outputs; it performs zero
new model forwards.

| Output or counterfactual | TRAIN NLL | TRAIN Brier |
|---|---:|---:|
| Parent raw | 2.352706020 | 0.983678973 |
| Current raw | 2.350429452 | 0.982979090 |
| Uniform probabilities | 1.945910149 | 0.857142857 |
| Same-row training prior | 1.683888022 | 0.795036160 |
| Existing calibrated current output | 1.683437193 | 0.794982583 |
| Best ideal scalar path inside the final-layer real ball | 2.349277449 | 0.982623189 |

With current prefix features fixed, let z denote the cached logits up to a
per-example additive constant. For w′=sw_current, the ideal output is
softmax(sz). The parent-centered final-layer real constraint is

    ||s w_current − w_parent||² ≤ (0.005)² ||w_parent||².

All coefficients of this scalar quadratic were formed as exact dyadic
rationals. Interior F64 endpoints were checked with exact rational residuals.
The resulting interval is approximately [0.99811016112824,
1.0015970868290895]. Other mathematical layer/global gates can only narrow
this real-geometry interval. Emission through F32 factors and original GPU
rounding were not certified. The calculation is not an operational GPU
acceptance certificate.

Cached NLL is convex in s, because its second derivative is the average
softmax-weighted logit variance. Its derivative is positive at the lower
endpoint and at zero. The constrained ideal minimum is at the lower endpoint;
the nonnegative ideal-temperature minimum is the uninformative uniform output
s=0. Every positive scalar preserves argmax ordering. The measured NLL gain
available from the permitted scalar interval is only 0.001152003211. This
excludes this narrow repair strategy on these saved TRAIN outputs; it excludes
neither non-scalar row edits nor changes to the preceding representation.

## Existing probability calibration is a different computation

The current calibrator uses q_j = prior_j + α(p_j−mean_j), followed by
normalization for roundoff. Here α=0.0397510467570488. Every affine intercept
a_j=prior_j−α mean_j is strictly positive; the smallest is approximately
0.01435312777866. Its tiny improvement over the training prior is
0.000450828928 NLL and 0.0000535776824 Brier, all on the same training data.

There is a useful exact distinction. No fixed finite affine transformation
Az+c of all possible class-logit vectors can globally implement this
nonconstant probability-affine map. To prove it, take z=tv for any direction
v. The calibrated probabilities remain bounded away from zero. If any two
rows of A have different products with v, softmax(Atv+c) drives at least one
coordinate to zero as t grows, a contradiction. Thus every row difference of
A is orthogonal to every v, so all rows are equal and the output is constant.
That contradicts α>0. Normalizing the fixed positive intercept sum does not
change the argument.

An exact real-arithmetic output program can instead compute the existing
affine probability map directly, or its log-sum-exp equivalent. Adding that
program changes the execution graph. It must be evaluated as an output
calibrator, not reported as a same-architecture weight-only edit. The proof
does not exclude fitting finitely many examples or arbitrary nonlinear
weight/circuit modifications.

## Temporal overlap closes a misleading evaluation shortcut

The second bounded study executes byte-identical original dataset parsing,
identity and row-accounting code, without importing Torch or tokenizers.
All 512 original primary rows pass input identity, causal availability and
selected-history gap checks. The exact 32 used row IDs, original labels and
paired raw input digests match the candidate receipts. All source input events
postdate the parent's recorded training cutoff. This checks the retained data;
the upstream raw source-prefix files were not independently replayed.

Of the 480 primary rows absent from this candidate's price-gradient receipts,
470 overlap a used training information interval. Each interval conservatively
extends from the earliest input quote event through the 300-second outcome's
availability. Only ten historical rows are disjoint, and zero have their whole
input interval after every used training label. Disjointness does not prove
stochastic independence. These 480 rows cannot be presented as 480 independent
future validations. The ten purged rows may be used for a clearly labeled
small historical replay; they cannot close the live/future-efficacy blocker.

## Next actual experiment and unresolved questions

The justified next experiment is a source-pinned feature extraction from the
actual base and parent/candidate adapters, followed by direct effective-row
edits and matched frozen-feature gradient baselines. It should include KEEP,
the historical trained candidate, closed-form or constrained direct edits,
and a comparable gradient arm with data, mask, radius, selection feedback and
compute all recorded. A fixed linear calibration target is implementable in
the existing final row only when its joint feature equations are consistent
and its minimum required displacement fits the original admissible region.
Actual feature matrices are required to decide this; the current analysis has
not executed that experiment.

Current GPU replay count is zero. Original full-encoder/tokenizer parity,
source-prefix replay, independent future price outcomes, native integration
for this Laya architecture, and matched-quality evidence remain open. No
economic PnL improvement or production-adoption authority follows from the
training Brier/NLL diagnostics.

## Cost and reproducibility

The tensor/cached-output study used 0.200434 inclusive waited CPU seconds and
0.214323953 seconds of external wall time. The original-data/geometry study
used 0.491898 CPU seconds and 0.518239134 wall seconds. These include the
original owner and its reaped science child; do not add their inner CPU figures
again. Remote read, transfer, source review and packaging costs are separate.
Each run has a frozen protocol, complete source hashes, a fresh output root,
original unchanged 9bc0f7… process owner, complete archive and independent
stored-byte readback. No neural forward, optimizer or weight write occurred.

Nine failed dataset read replies and the two local filename-assembly failures
are retained. The latter failed before a complete dataset was written and did
not run science. Corrected reconstruction verifies all 96 original chunk
ranges, the original version token and the complete original job SHA. The
preexecution-v0 scalar audit draft is also retained; it was corrected before
its first execution and produced no scientific results.
