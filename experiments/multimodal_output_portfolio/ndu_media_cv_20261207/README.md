# Media control variate for sampled multimodal NDU training

This independent research bundle contains the completed, frozen-snapshot media
control-variate diagnostic and the qualified implementation of a new matched
joint-training study. It is based on main commit
`494689d10dde0883f9140b9ed6c42f1c97833fac`. It does not amend the original
32-run study at `b596ab94e80ed343b9df2e8ffff857ba5dc89b05`, change main, or
deploy a model.

## Observed status

The diagnostic replayed all **36 snapshots × 16 batches × 5 requests = 2,880
previously executed requests**, with no new formal episodes and no optimizer
updates. The complete independent collector passed. Its full output is
[`inputs/CV_ANALYSIS.json`](inputs/CV_ANALYSIS.json), SHA256
`37ca117114a7be04fc648554fb7b65f1829a2baf0a834c78657e785948ad2a5c`.
The readable aggregate and per-snapshot tables are in `diagnostic/results/`.

Across the 32 trained snapshots, the median generator empirical-dispersion
ratio, media-CV divided by the original text-RB estimator, is
**1.6218624628773314e-6** for the risk term. All 512 original generator batch
norms exceed 5; all 512 corresponding media-CV norms are below 5, with maximum
0.197547889167. For the risk-plus-0.05-anchor diagnostic, the median dispersion
ratio is 6.283769948238406e-6 and the maximum media-CV generator norm is
0.394804987269. The actor dispersion ratio is exactly 1. These are observations
on the fixed diagnostic population. No clipping or Adam step was applied in
this diagnostic, and these norm comparisons do not establish an Adam update
ratio, an unbiased population-variance estimate, or a training/TEST advantage.

The diagnostic has two actual scientific qualification receipts: 30 requests
and 120 emitted media files on ROG, and the same population on Colab. Their
runtimes differ and their qualifications are not interchangeable. The complete
ROG diagnostic archive, 177,021,297 bytes and 1,812 files, was read back and
verified. The old Colab qualification's complete 44,309,815-byte archive has
**29 of 30 transport parts verified**; its original part00 transport remains
unresolved. The successful Colab scientific receipt is retained here without
claiming complete Colab archive retention.

The new training implementation passed its own **274-request qualification**:
40 real training requests, 196 fresh static-selection requests, 32 fresh TEST
requests consuming the actual selection, and six requests exercised by the
five inherited estimator tests. Five new analysis contract tests also passed.
All 1,096 media files and 420 core traces were retained and verified. Four
model/Adam/history checkpoint round trips, eight common-scalar gradient-block
comparisons, eight nonzero generator-to-action-score paths, frozen critics,
model packet export/import, and both real collectors passed. The receipt is
[`training/qualification/QUALIFIED.json`](training/qualification/QUALIFIED.json),
SHA256 `32ddcbfdeb6d391d27eb2c7d383b86740eb08dbc3d254e02dce61bb9f089543f`.
Its complete 162,982,760-byte archive was independently verified.

The full eight-run study is now complete: **256 optimizer updates and 1,280
training requests**, a strictly restored **44-model registry**, **34,496 fresh
SELECTION requests**, and **56,320 fresh TEST requests**. The original 274-request
qualification is separate. All formal requests were retained, with no failed
episodes discarded. The actual complete results, exact source/bootstrap
bindings, all eight raw per-run results, and independent checks are included in
`training/formal/` and `evaluation/`.

**The strong fixed-policy performance blocker remains open.** On the new TEST,
all eight CV endpoints have a lower dynamic service certainty equivalent than
their own independently selected fixed schedule; six paired source confidence
intervals are wholly negative. Media-CV minus text-RB is positive for all four
Hepta endpoints, with small positive conditional source intervals, but the
ordinary endpoints are mixed. CV minus anchor reverses with training replicate
for every ancestor: replicate 2026120701 is positive and 2026120702 is negative.
The reduction in estimator dispersion does not establish a strong-baseline
training advantage.

The following values use the **joint uniform-budget exponential moment followed
by one logarithm**, not an arithmetic average of per-budget certainty equivalents.

| Ancestor | Replicate | Dynamic CE | Selected-fixed CE | Dynamic − fixed | Paired source 95% CI |
| --- | ---: | ---: | ---: | ---: | --- |
| hepta-17-32 | 2026120701 | 0.786498731 | 0.790823548 | -0.004324817 | [-0.011107365, +0.002284109] |
| hepta-17-32 | 2026120702 | 0.776680338 | 0.790974649 | -0.014294312 | [-0.021335624, -0.007041843] |
| ordinary-17-32 | 2026120701 | 0.752300182 | 0.765650824 | -0.013350643 | [-0.019876689, -0.006785512] |
| ordinary-17-32 | 2026120702 | 0.745106171 | 0.765722099 | -0.020615928 | [-0.031922334, -0.011855055] |
| hepta-29-32 | 2026120701 | 0.834872840 | 0.836506620 | -0.001633780 | [-0.005586030, +0.002253975] |
| hepta-29-32 | 2026120702 | 0.825752213 | 0.836567115 | -0.010814902 | [-0.016170154, -0.005864943] |
| ordinary-29-32 | 2026120701 | 0.828408702 | 0.834068590 | -0.005659888 | [-0.010629418, -0.001529543] |
| ordinary-29-32 | 2026120702 | 0.822475065 | 0.834733339 | -0.012258274 | [-0.019042306, -0.006430258] |

The 2,000 paired bootstrap resamples use the fixed 16 TEST sources and fixed seed
202612080503. These are conditional source intervals, not training-seed coverage
or multiplicity-adjusted intervals. Every endpoint, both replicates and the
negative results remain visible. Greedy comparisons are descriptive. The
secondary metric is `net_with_audit_close`, with measured physical settlement;
it also leaves all eight dynamic-minus-fixed point estimates negative.

The independent SELECTION audit rebuilt all 34,496 exact cases, 2,156 candidate
summaries and 220 budget-filtered choices without calling the scientific selector.
The independent TEST audit read all 56,320 exact rows, rebuilt summaries with
50-digit Decimal arithmetic, and independently reproduced the complete 2,000
source-bootstrap contrasts. It did not import the scientific analyzer, invoke
Torch, run a model or update parameters. Complete CSVs, including all endpoint
and budget summaries, are retained without truncation. See
[`evaluation/TEST/independent_review/INDEPENDENT_TEST_REVIEW.zh-CN.md`](evaluation/TEST/independent_review/INDEPENDENT_TEST_REVIEW.zh-CN.md).

This evidence update does not change any sealed scientific source bytes. The
original README is preserved in `provenance/README_AT_PUBLICATION_V1.md`.
`STATUS_AT_PUBLICATION.json`, `BUNDLE_MANIFEST.json`, and early receipts remain
historical records of the first commit; the current status and complete inventory
are `STATUS_AT_EVIDENCE_UPDATE_V2.json` and `BUNDLE_MANIFEST_V2.json`.


## What the estimator changes

The terminal service-return moment remains

\[
M(\theta)=\mathbb{E}\left[(\exp(-2R_{\rm service})-1)/2\right].
\]

The training objective remains `M + 0.05 A`, where `A` is the original complete
supervised anchor objective. The raw-emission proxy changes the gradient
estimator of the media likelihood-ratio component. It does not replace the
actual decoded service objective with a proxy reward. The exact observer's
text-RB contribution and the complete prefix action/core score remain in the
graph. The estimator adds the matching differentiable proxy correction under
the fixed emission law, with `lambda = 1`; `lambda = 0` preserves the reference
graph's zero/unused-parameter semantics. The source verifies original owned
emission/RNG hashes, fixed sigma 0.035, original snapshot/history bindings, and
canonical reference statistics. The derivation and its assumptions are in
[`reviews/NDU_EMISSION_CONTROL_VARIATE.md`](reviews/NDU_EMISSION_CONTROL_VARIATE.md).

The independent collector rebuilds all 36 complete 48-by-48 core Gram matrices
from actual raw core tensors, verifies reference text-RB and anchor tensor/None
patterns in all 576 batches, and checks every saved group Gram against the
original b950 result. It does not claim to reconstruct missing full raw vectors
for other groups. It verifies original TRAJECTORY/AUDIT_CLOSE JSON pins; their
media and core-file bytes were checked by the original strict collector and
retention verification, not reread by this particular independent collector.

The first independent collector failed because it compared the old risk-only
receipt's zero anchor placeholder with a newly computed anchor diagnostic.
That failed result and both original receipts are preserved under
`diagnostic/collector/evidence/collector_v2_first_failure/`. The v3 correction
requires the old zero placeholder and a finite nonnegative new diagnostic,
while retaining the actual objective, reference-gradient, raw anchor/None,
and Gram checks. Historical pre-execution documents still say "pending";
the later full 37ca result is the completion evidence. Scientific source
`fffcae...` was not changed by this collector correction.

## Frozen new study

The complete protocol is [`training/PROTOCOL.json`](training/PROTOCOL.json),
canonical SHA256
`5aa0b2973f22db715c646c8c86bd1017fa6c8ff6f9d8fc4e34a12d32bb8914e4`.

| Population | Frozen size | Purpose |
| --- | ---: | --- |
| TRAIN | 4 ancestors × 2 original training replicates × 32 updates × 5 budgets = 1,280 | Eight new `joint_media_cv_anchor` endpoints |
| SELECTION | 44 models × 49 static candidates at budget 190 × 8 sources × 2 particles = 34,496 | Select the best affordable candidate in the frozen library before TEST |
| TEST | 44 models × 16 sources × 4 particles × 5 budgets × 4 policies = 56,320 | Dynamic, greedy, frozen selected-fixed, STOP0 |
| Formal total | 92,096 | Qualification requests are additional and separate |

The 44-model registry consists of the original four initial models, all 32
original trained endpoints, and all eight new CV endpoints. Old TRAIN source
identities and owned innovation keys are matched to the original text-RB arm,
while the new case/study identities and residual histories remain explicit.
The new namespace is `ndu-media-cv-training-20261208-456586-v1`, with independent
`/selection` and `/test` roles. The old DEV results motivated this new study;
they are not reused as confirmatory TEST evidence.

SELECTION executes every fixed schedule at budget 190. For each target budget,
the selector filters this library by its declared required credits, then picks
the smallest empirical service exponential moment, breaking ties by the fixed
candidate order. This is a declared budget-filtered fixed-path selection
procedure, not a claim that 49 schedules were rerun at every smaller budget or
that the globally optimal schedule was found. TEST actually executes the
selected schedule at each of its five budgets.

Both parameter groups use the gradient of the same `M + 0.05 A` scalar before
any optimizer update. Actor learning rate is 1e-3, generator learning rate is
1e-5, and Adam uses the inherited settings with separate clip norm 5 for the
two groups. Critics remain frozen. Missing gradients remain `None`, distinct
from numerical zero gradients. Generator gradients retain the live-state path
through action log probabilities. There is no automatic restart/resume CLI;
formal dispatch uses complete 32-update runs, retaining recovery checkpoints
and failed prefixes without representing them as complete endpoints.

The analysis predeclares 24 matched CV-minus-text-RB/score/anchor contrasts
and 88 within-model dynamic-minus-selected-fixed/STOP contrasts. Greedy
comparisons are descriptive. The 2,000 paired source bootstrap replicates use
fixed seed 202612080503 and common source indices. They quantify conditional
source uncertainty, not training-seed coverage, independent population
variance, multiplicity-adjusted confidence, natural semantic quality, or
global portfolio optimality. Both training replicates and all negative or
failed outcomes remain in the declared population.

## Source and runtime identities

| Directory | Source manifest SHA256 | Inventory |
| --- | --- | ---: |
| `diagnostic/source` | `fffcae7b6ed47631e2c434e3da9b55069cc522b5592cc15d6706a8951b49f78d` | 101 declared files + manifest |
| `training/source` | `d78d883473beba7f40c20aaf62cef3aadf545094df0f68c4d4344a3a9cac4f09` | 110 declared files + manifest |

Each source root retains its original relative paths and exact bytes. All 101
diagnostic inherited files remain byte-identical in the new training source.
The extra enclosing publication directory is not part of source verification.
Use the appropriate source root as the Python package root and source-manifest
root; do not copy modules over a different version or format sealed source.

The new study requires the nine actual runtime fields to match the accepted
ROG diagnostic: Python 3.12.3, Torch 2.10.0+cpu, NumPy 2.2.6, CPU float64 model
execution, one intra-op thread, 32 inter-op threads, default dtype
`torch.float32`, and deterministic algorithms false. Kernel and CPU identity
are recorded as execution-envelope information; they are not substituted for
these fields or used to claim cross-hardware bitwise identity. The source
observes inter-op/default/determinism settings rather than silently changing
them. Pillow is needed for the actual PNG/GIF codec. The source/runtime
qualification must succeed before formal dispatch. The earlier Colab profile
(Python 3.13.18, Torch 2.14.1+cpu, NumPy 2.4.6, inter-op 1) does not satisfy this
new study's runtime contract.

## Reproduction entry points

The code is self-contained; checkpoint/model inputs are explicit. The four
original ancestor file identities and fixed repository URLs are in
`inputs/CHECKPOINTS.json` and `inputs/PUBLIC_SOURCES.json`.
`transport/ndu_checkpoint_download.py` implements bounded TLS downloads,
exact-byte SHA verification and bounded sidecar verification. It exposes
`download_ancestors(input_directory, destination, labels)` and
`verify_cached_ancestors(input_directory, root, labels)`. Put the original
CHECKPOINTS bytes at the cache root and each model at its manifest-relative
path. Do not reuse a V3 packet as a different JointGeneratorV4 architecture.

The original 36-model registry is provided in `inputs/MODEL_REGISTRY.json`,
SHA256 `44c95abc1533f09d4edf01b315823af08116c5195531078887b0e9c8ff024799`.
Its exact `.pt` packets are separate retained inputs; reproduce/export them
with the original published c1/b950 study or stage the verified retained
packets beside this registry. This Git bundle does not pretend to contain the
full old/new model, media, optimizer or tensor archives. Archive locations,
sizes, identities and verification receipts are retained here; their large
payloads remain in the named ROG task storage.

For a new independent execution, use fresh output directories. From the
`training/source` directory, with `NDU_PY` pointing to a matching qualified
interpreter and the other variables pointing to the stated inputs:

```bash
"$NDU_PY" -B -m experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_media_cv_training_entry_v5 qualify \
  --source-manifest "$PWD/SOURCE_MANIFEST.json" \
  --source-sha256 d78d883473beba7f40c20aaf62cef3aadf545094df0f68c4d4344a3a9cac4f09 \
  --checkpoint-manifest "$NDU_CHECKPOINT_CACHE/CHECKPOINTS.json" \
  --old-registry "$NDU_OLD_MODELS/MODEL_REGISTRY.json" \
  --prior-cv-analysis "$NDU_BUNDLE/inputs/CV_ANALYSIS.json" \
  --output "$NDU_OUTPUT/qualification"
```

The same module provides `train`, `export`, `evaluate`, and `analyze`; `--help`
lists their arguments. Training requires the exact qualification file and its
SHA, the ancestor manifest, and the original complete CV analysis. Export
requires a complete eight-run collection with exact result pins. Evaluation
accepts explicit `[start, stop)` slices of the frozen ordered population;
collect every slice exactly once. SELECTION analysis must finish and its
complete result must be frozen before TEST. TEST execution and analysis both
require that exact selection path and SHA. `collection()` constructs the
strict shard descriptor; `analyze()` verifies all declared rows and actual
media/core/ledger records before computing results. CLI sharding is transport,
not permission to omit or replace failed cases.

The diagnostic root similarly exposes
`sampled_media_cv_entry_v4 qualify` and `replay`. Replay requires the original
36-model registry, full frozen-gradient snapshot mapping, its SHA, and a
qualification from the same source/runtime. Its independent collector and
exact original command are in `diagnostic/collector/` and
`diagnostic/results/CV_ANALYSIS_COMMAND_V3.json`.

`BUNDLE_MANIFEST_V2.json` pins the complete updated bundle except itself. The
original v1 manifest is retained as historical evidence. Files are copied
byte-for-byte, including CSV line endings. No credential, signed download URL,
external message, deployment, or main-branch merge is part of this bundle.
