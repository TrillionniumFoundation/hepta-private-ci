# Independent validation plan: exact-source eight-arm seed65029 replay

This plan and both validator modules are frozen before this reviewer accesses
the new cloud result.json or predictions.npz, including scientific summaries.
The cloud collector has been asked to withhold those summaries until sealing.
Lifecycle status alone is not a scientific result.

## Original experiment identity

Target the recovered original seed 65029 executable source, SHA256
31d254423f84a1e664d1ecf336ebf4521d7e64f12a0719649af7253e7745ac2b.
The new cloud execution is not submitted at this seal. Its kernel/task identity
will be added to a separate execution receipt without changing this plan.
The original ROG bytes were recovered with version-pinned binary reads;
this is not a launcher newly constructed by replacing the seed. The producer
source differs from the seed65003 source only in its original line 19 seed
argument; MODULES, META, TRAIN and MATH are exactly identical.
The original prose protocol is unavailable; its bound hash
8fcfd3eb6f2a2ffaa0f8a4d40f879e21c6d0c0ec75614069669dc76f1649e584 and the recovered
executable contract are preserved. Do not claim to possess the prose bytes.

Use AST literal parsing, base64 decoding and zlib/JSON decoding to recover
TRAIN, MATH, META and the three original module texts. Do not execute any
original module or launcher. Verify the whole source, all three modules,
both embedded archives, and all 29 archive arrays against fixed hashes and
the original metadata. Require exact result.build equality to embedded META.

This replay is one seed, 65029, with the original eight arms, not completion
of the registered three-seed/24-run study. The 7494 original training examples
retain the 6744/750 fitting/validation split and 3498 official test rows.
The official test was exposed in earlier research; this is a development
benchmark, not a new holdout. Verify split disjointness, full coverage, and
fit-only two-coordinate mean/std against the original arrays within 1e-12.
Keep label identities; no training or reselection occurs in this validator.

## Device, budget and failure behavior

Require the original CUDA request, float32 training, actual-device matrix
product 10416, reported device identity, finite model gradients and the
preflight's original FP32/FP64 numerical gates. Those GPU gradients are
reported scalars rather than archived full derivative arrays; verify their
registered gates and provenance without claiming independent gradient replay.
TF32 disabling is established by the unchanged source, not a new device probe.

Recompute synthetic timing estimates from all eight arms' three timed updates
following two warmups, plus 512-example inference time. Original formulas:
128*max(step_times)+19*inference_time, with 18 extra inference equivalents for
each RK4 arm; gate is strictly 2*sum(estimates)+60 < 600. No budget enlargement,
changed resolution, altered threshold or additional training is authorized here.

Preserve PREFLIGHT_FAILED, PREFLIGHT_ONLY_BUDGET_INSUFFICIENT, incomplete arms,
and numerical/quality failures. A faithful failure/refusal artifact may pass
integrity validation without any completed model or scientific success.
An eight-arm training completion and passing all numerical gates are distinct
fields. Never substitute a failure or capped duration for time-to-quality.

## Predictions and archived parameters

The original source schema saves all named parameters at checkpoints
0,16,32,64,96,128, including shape, little-endian float32 bytes, base64 and SHA.
Price/inverse-table buffers are in the immutable fixture. Thus independent
checkpoint inference is possible if these required artifacts are present.
Do not silently claim inference replay if weights are missing or malformed.

Require all eight complete arms to have 128 trace entries and six checkpoints.
Verify parameter shapes, byte hashes, finiteness, 2194 parameters except
tanh_full_bias with 2230. Verify actual checkpoint-zero shared circle weights
and shared tanh weights excluding the deliberately different bias shapes.
Recompute the registered PCG64 minibatch draws (seed+200000, 128x192) and their
hash; do not regenerate or replace any data split.

A complete original archive contains 68 arrays: 48 checkpoint validation
predictions, 16 final validation/test logits and four RK4 refined logits.
Recompute every available prediction array's accuracy against the fixed original
labels, including partial failed-arm predictions. Validate all complete
checkpoint scores, final logit hashes and official-test-only-at-update128.
Recompute cross entropy from retained logits in float64; absolute tolerance
2e-6 accounts for the original FP32 loss reduction.

## Independent full forward path

independent_forward.py uses NumPy/SciPy only, not Torch or imported production
operators. It normalizes inputs in FP32 as the source does, then independently
evaluates the archived FP32 weights in float64: affine current, sigmoid drive,
canonical two-state flow, the original interpolated price/inverse tables,
23-step RK4, tanh recurrence, concatenated mean/final features, layer
normalization with epsilon 1e-5, and the linear head.

For every complete checkpoint, replay validation inference. For every final
checkpoint replay test inference. For both RK4 arms, reuse the same final
parameter bytes and repeat both splits with 46 steps.

Freeze independent CPU-vs-GPU max logit tolerance at 2e-4. This is a reviewer
replay tolerance, not a change to a training/quality gate. Recomputed forward
CE must be within 5e-4 of the original score. Any prediction disagreement is
reported; it is permitted only when the independent CPU top-two margin is at
most 4e-4. For earlier checkpoints only predictions, score and logit hash are
archived, not full logits, so they cannot receive a full logit-difference test.
Do not claim bitwise floating-point equality across CPU and CUDA.

Independently inspect circular-state norm error <=5e-13 in this NumPy replay,
and effective rank from validation features within absolute 5e-4. The original
raw GPU phase states and per-step full gradient arrays are not archived.
Accordingly this validates the replay's state and recomputed observable
diagnostics, not each raw GPU state or the entire optimizer trajectory.
No Adam states or intermediate weights between checkpoints are reconstructed.

For the four original same-weight RK4 comparisons, recompute from archived
coarse/fine logits: max/RMS differences, argmax disagreement indices, original
margins, accuracy differences and CE differences. Preserve the original strict
max difference <2e-4 gate even when it fails. Difference-score tolerances are
1e-12 max, 1e-10 RMS, 1e-15 accuracy and 4e-6 CE. Independently recompute both
resolutions from the archived weights too, and report their numerical
differences without treating a grid comparison as a rigorous continuous-ODE
error bound.

## Timing interpretation and retained boundaries

Verify 128 update wall/CUDA-event times sum to their registered totals; verify
checkpoint cumulative clocks, clip flags, finite logged losses and norm values.
These checks do not independently measure original elapsed times. Preserve
initialization, update loop, fit including evaluation, entire arm including
refinement, preflight, bootstrap and cloud lifecycle as different scopes.

For .80 and .85 validation quality, use the first registered checkpoint reaching
the threshold. This is a first observed checkpoint, not necessarily the first
unobserved training step that attained that accuracy. Recompute reached/right-
censored flags. When a threshold is not reached, retain the 128-update budget
and observed duration without manufacturing a successful time-to-quality.
No test-favored checkpoint, new hyperparameter, extra update or method is added.

The priced conjugate flow is an alternative readout/canonical-flow model, not
an exact integration of the additive-price ODE. All eight arms use ordinary BP;
this experiment cannot establish BP-free training. One historical development
seed cannot establish broad multimodal, long-context or foundation-model
advantages. The earlier no-CUDA failures remain valid history.

Before sealing, self-test only the recovered input identities, mathematical
reference arrays, zero-head inference, state normalization, parameter shapes,
and corrupt-parameter rejection. Do not access actual cloud scientific outputs.
Archive source/plan SHA values, all checks, every recomputed score, all failure
records, replay differences, original gate outcomes and precise scope limits.

## Reviewer-code identity

This seed has a separate validator seal. The validator differs from the first
seed65003 reviewer only in its one-line description, required source SHA and
expected SEED constant. The independent numerical forward implementation and
all tolerances and scientific gates are byte-identical. The first seed seal is
not being treated as an automatic seal of this different source identity.
The separate THREE_SEED_AGGREGATION_PLAN.md governs descriptive aggregation.
