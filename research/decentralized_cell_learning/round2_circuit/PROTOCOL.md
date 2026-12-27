# Physical conditional Cell execution: predeclared protocol

Date: 2026-12-27. This protocol is fixed before the new held-out scoring or
timing runs. The existing MASSIVE-derived test panel is public and has already
been evaluated; this experiment does not call it a new hidden test or real-user
trial. It tests the next execution gap identified in `../CIRCUIT_RESULTS.md`.

## Hypotheses and boundaries

1. With immutable deterministic heads and the same frozen route, executing only
   the selected expert must produce exactly the same native output as evaluating
   every expert and returning that selected expert. Fewer actual head calls is
   an execution property; an observed wall-time advantage remains empirical.
2. A cheap learned router might lose quality against the direct pooled head.
   The pooled head is a mandatory strong baseline and pays no learned-router
   overhead. No sparse-accuracy or end-to-end speed win is presumed.
3. All supplied features are the retained cached features. Their driver is
   counted, but no new learned encoder or teacher forward is measured.
4. Native route decisions are persisted and synchronized before any selected
   child is invoked. This is a bounded batch numerical experiment, not a
   production issuer, Fleet grant, cold recovery or task-side-effect claim.

## Frozen data and model construction

Use the exact `../massive_fixture.npz`, expected SHA256
`283d0babce51352df0674f2f6b1416375a7c8d05c8a7c3347f4497b94504378b`.
Retain all 63 original features and 60 action classes. Features are int8/31
rounded to nearest-even Q24; the bias coordinate is one. Use the original
114 admitted training rows, 472 development rows, and 2,318 test rows after
the two previously known exact duplicates are excluded.

Five experts are frozen: expert 0 is the pooled ridge readout, experts 1..4
are the four original language-shard ridge readouts. Every fit uses zero prior,
lambda 4, squared one-hot loss and a regularized bias, matching the first round.
Every 60-output expert is split into native action blocks 16+16+16+12 without
dropping or remapping classes. Value and uncertainty rows remain zero templates.

The router predicts five expert utilities from the same features. Its training
target is the negative sum of squared action errors of each expert, computed
out of fold. Assign each original source request to one of five folds using
SHA256 of the UTF-8 string `hepta-circuit-fold-v1:41:<source_id>`, first eight
bytes as an unsigned big-endian integer modulo 5. All translations of a source
request remain in the same fold. For a fold's targets, fit each expert using
only training rows outside that fold; an empty language shard gives the
zero-prior ridge solution. Refit the five final experts on all admitted rows.

Fit the router by ridge with lambda 4 and regularized bias. Quantize all fitted
heads to Q24, independently evaluate integer scores, and calibrate only the
pooled router bias bonus over `[0, 0.01, 0.03, 0.1, 0.3]`. Choose the largest
development correct count; ties choose the largest pooled bonus. The best
fixed expert is chosen on development correct count, ties by smallest index.
All choices and numerical hashes are saved before test labels are scored.

Adoption is a separate frozen decision: choose the learned lazy candidate only
if its development correct count exceeds the direct pooled head by at least
one; otherwise retain the pooled head. Both candidates are still reported.
Test results never change this choice.

## Execution arms

- `pooled`: execute the four blocks of expert 0 directly.
- `fixed`: execute the four blocks of the development-selected fixed expert.
- `random`: select one expert by the same hash construction with domain
  `hepta-circuit-random-v1:41:<source_id>`, modulo 5, then execute its four blocks.
- `dense_mean`: execute all five experts and return their Q24 arithmetic mean,
  with signed integer division toward zero. This arm has a larger budget.
- `learned_lazy`: run the unchanged native `CellCircuitRoutePolicyV1` for each
  output block, then invoke only `evaluate_selected` for each bound decision.
- `learned_eager`: use the same policies and decisions; additionally evaluate
  every unselected head before the same selected calls. Preserve a digest sink
  of the extra outputs so their computation is observable. Returned selected
  scores and selected action digests must exactly match `learned_lazy`.

The existing routing module is compiled by source path without editing its
bytes; the actual Cargo-built `codex-hepta-neuron` and `codex-hepta-types` are
linked. The four policies deliberately re-evaluate the shared router: policy
decisions are bound to their own candidate heads and output schema. This
overhead is counted rather than claiming one router call for the whole bank.

Static arms address only their four heads in the shared feature batch. Learned
arms address their router and all twenty candidate heads. `dense_mean` addresses
all twenty heads. No arm materializes unselected expert scores outside its
declared native calls. All model parameters are loaded and validated before
scoring; this startup cost is retained.

## Cost, quality and ordering

Run one unmeasured warm-up of every arm, then five measured cyclic repetitions
of all six arms. Do not discard slow repetitions. Use one BLAS thread during
fitting; native execution is single process and sequential. Record compilation
separately from inference, and record preparation/training/calibration separately
from the execution timings. No teacher, network or full-model training cost is
inferred from this cached-feature workload.

Retain parent-process wall time, child CPU user/system time, request/reply bytes,
route-journal bytes, driver phase timings, actual encoder-driver invocations,
route API calls, selected API calls and direct head calls. Scores are retained
for an independent Python-integer reference. Full native process cost includes
input loading, JSON parsing, model validation, batch creation, routing, durable
route recording, selected/extra execution and output serialization/transport.

Primary quality reports are correct count, accuracy, score MSE, per-language
results, per-original-source-cluster results and expert choice counts. Report
the paired lazy/eager equality separately from comparisons against the pooled,
fixed, random and dense-mean baselines. An oracle expert correctness ceiling may
be computed after model freezing as an explicitly label-aware diagnostic; it
must not become a deployed route or tune the router. No significance or
independent-user scaling claim is made from correlated translations.

## Targeted execution controls

Construct a valid two-branch, one-feature native profile whose unselected head
would return `OutputRangeViolation` on the supplied input. Lazy routing must
succeed and eager evaluation must fail. Then change the router to select that
head; lazy routing must fail too. The failure records are preserved. Also reject
a changed expected head digest before encoding, and check route/feature binding
against a changed request. These controls exercise physical omission and the
existing native binding boundary; they do not establish production authority.

## Reproducibility

Preserve the protocol, runner, imported module, library and binary hashes; exact
cross-fit assignments and all development candidates; all raw native responses,
route journals and failure receipts; and the complete timing observations. If
execution fails, repair only the concrete implementation defect and preserve
the failed attempt. Changes to the scientific protocol require a separately
named, predeclared follow-up rather than overwriting this protocol.
