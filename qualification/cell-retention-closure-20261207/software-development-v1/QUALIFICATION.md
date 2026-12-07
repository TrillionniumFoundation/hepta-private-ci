# Real software feature retention: development v1

This run uses the retained original Qwen3-0.6B feature outputs and actual isolated
Python program outcomes. It does not rerun the foundation model. The protocol
was committed as `0021c8100` before opening the training and development files;
the executed, formatted source is `1c8e6c0e59463f15280777e5049145afbe5a3d54`.
The original producer archive SHA is recorded in `ARCHIVE.json` and the exact
eight-field encoder binding is in `INPUTS.json`.

There are 60 training and 60 development program candidates, with 20 of each per
public context. Each split contains 12 producer-defined source groups. These
are dependent candidates from six function families, not 120 independent task
families. The confirmation file was not opened. The numerical run completed in
5.695 seconds on the local CPU, with BLAS/OpenMP/MKL thread limits explicitly
set to one in `EXECUTION.json`.

## Outcome

Private heads and the task-conditioned monolith retain their earlier functions.
The adaptive selector discovers that sharing damages old functions and chooses
the private split for both sequence and text. Its ordinary independently rerun
model-selection control produces the exact same parameter digest, predictions,
decisions, capacity and dense-MAC cost. This is useful retention machinery, with
no evidence of a paradigm-specific advantage.

| Arm | Final development macro raw MSE | Binary error at 0.5 | Numeric forgetting | Stored scalars | Charged dense MAC |
| --- | ---: | ---: | ---: | ---: | ---: |
| Shared continuation | 265.5804015 | 0.6000000 | +790.9632405 | 1,030 | 95,813,064 |
| Shared replay | 0.2055631 | 0.2000000 | +0.0004500 | 1,030 | 95,874,564 |
| Fixed private function heads | 0.1599013 | 0.2000000 | 0 | 3,078 | 95,927,208 |
| Adaptive share-or-split | 0.1600557 | 0.2000000 | 0 | 3,078 | 95,785,676 |
| Ordinary same-proposal selection | 0.1600557 | 0.2000000 | 0 | 3,078 | 95,785,676 |
| Strong context-conditioned monolith | 0.1599095 | 0.2000000 | 0 | 3,075 | 95,887,360 |
| Training-prevalence constant | 0.1600000 | 0.2000000 | not applicable | 3 | no feature model |

The monolith sees the same context and features, has the same phase arithmetic
limit, and represents the same independent linear functions as the private
heads. No dummy parameters or artificial dense inference penalty were added.
The tiny MSE difference between the private and monolithic heads reflects their
different actual per-update overhead and accepted-update counts, not a
demonstrated statistical difference.

Each development context contains 16 failures and four successes. All retained
private/adaptive/monolithic models classify every development sample as a
failure at threshold 0.5. Their 80% accuracy therefore matches the majority
baseline and has zero specificity for successful programs. Retaining this
function is not evidence of useful software verification or agent success.

Shared continuation fits the current task while severely damaging earlier
functions. Shared replay also has a large transient failure: after sequence,
its development macro MSE is 686.6356, before partly recovering during text.
The final result alone must not conceal this transient. Every phase prediction
and failed/rejected optimization attempt is preserved in `EVIDENCE.tar.gz`.

## State and cost evidence

All 18 phase checkpoints actually restore the parameter state, optimizer
schedule, rate rule and accepted-update cursor before continuing. All six
post-C models pass a fresh-process SQLite CellOwner check: original receipts
replay exactly with zero feature-backend calls, then each of three new requests
executes its feature backend and returns the same restored-head prediction.
Those calls consume archived feature vectors; they are not new foundation-model
forwards and are not a native daemon acceptance.

The fixed-private arm accepts 132 updates but attempts 1,487 rates. The monolith
accepts 134 updates with 1,511 attempts. The frozen initial rate of 0.05 repeatedly
halves on these unnormalized hidden vectors, consuming most of the phase
budget. This motivates a separately versioned TRAIN-curvature rule and an
independent dual-ridge optimization reference. It does not justify changing or
discarding this run.

Measured fit/checkpoint CPU totals are approximately 0.431 s for private heads,
0.521 s for adaptive selection, and 0.345 s for the monolith. The separate cold
cycle takes 0.239 s, 0.219 s, and 0.153 s respectively. These single sequential
measurements are descriptive, not a statistically balanced latency benchmark.
Analytic dense MAC excludes scalar/bias work, allocation, hashing and I/O;
the CPU measurements include those implementation costs in their stated scope.

Exact committed-feature KV covers 0/60 development inputs and explicitly
abstains. Quantized-hidden-feature BM25 has macro error 0.25 and nearest-record
lookup 0.2667. This BM25 diagnostic is not lexical source-code retrieval.

The complete raw evidence contains 246 files. Its archive and original evidence
manifest hashes are in `ARCHIVE.json`; no confirmation efficacy, calibration,
external action authority, or RSI acceptance is made.
