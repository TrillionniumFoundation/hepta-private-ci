# FLR proxy-horizon diagnostic

The original F/L/R learner scores eight policies after 16 SGD updates but trains
its ordinary candidates for 64 updates. This research increment measures whether
the short proxy preserves the policy ranking at the actual training horizon. It
leaves the original experiment, numerical routines, learner and thresholds intact.

## Frozen design

The source base is `27c48ebcffa4c2413adb6be0156a0af6891c048d` (#6169). The runner
verifies the full SHA-256 of its two existing numerical source files before import.
It uses the original zero-weight initial parent and original seeds 41, 67 and 101.
All proxy policies use the same first 128 A rows for fitting and remaining 128
for validation. Common random seeds keep the short trajectory as a prefix of the
long trajectory. All policy choices use A only.

| Arm | Proxy work per seed | Proxy validation calls | Candidate work | Candidate B calls | Baseline B calls |
| --- | ---: | ---: | ---: | ---: | ---: |
| Uniform | 0 updates | 0 | 3 × 64 updates | 3 | 1 |
| R16 | 8 × 16 updates | 8 | 3 × 64 updates | 3 | 1 |
| R64 | 8 × 64 updates | 8 | 3 × 64 updates | 3 | 1 |
| R16x4 | 8 × 4 × 16 updates | 32 | 3 × 64 updates | 3 | 1 |

R16x4 controls for spending the same number of proxy updates on more short
repetitions. Its extra validation calls and physical time remain separately
measured. Equal update counts do not imply equal complete resource cost. Each
arm uses the original softmax rule, candidate sampling stream, candidate training
streams, complete A dataset, B set, 0.01 minimum gain and first-attempt tie rule.

The frozen runner's `B_queries` and `B_queries_per_arm_seed` fields count only
the three candidate evaluations. Code review identified one additional baseline
evaluation per arm before results were read. The physical total is four B
accuracy calls per arm/seed, or 48 across the full diagnostic, including 12
baseline calls. Baselines use the same initial model and B set within a seed but
are recomputed by each arm. This documentation corrects the cost interpretation;
the executed source and raw report remain unchanged.

The runner writes every arm's selected weights and complete candidate list before
generating any D sample. It reopens those frozen bytes and checks the complete
seed/arm cohort and selected model identities. It then evaluates D once, without
adjusting a method or threshold. The D samples and seed family were already used
by the published reference. Results are diagnostic reuse, not fresh confirmation.
The local file gate demonstrates execution order, not independent data custody.

The primary outputs are tie-aware policy-rank concordance, whether the proxy
argmax changes, and the 64-step proxy regret of the 16-step winner. Final D
accuracies are descriptive secondary readouts. Three repeats of one synthetic
generator do not establish three independent real task families or RSI success.

## Reproduction

From the pinned source checkout, with its NumPy dependency installed:

```sh
python -m unittest discover -s qualification/cell_rsi_horizon_20261208 -p 'test_*.py' -v
python qualification/cell_rsi_horizon_20261208/study.py \
  --reference-dir scripts/ndu_real_runtime \
  --output /absolute/path/to/a-new-output-directory
```

The output includes the frozen plan, exact A/B/D arrays, full proxy scores and
probabilities, every candidate checkpoint and B score, selected checkpoints,
rank diagnostics, environment and measured execution-body costs. Energy and
provider charges remain unknown. This module has no model-adoption or production
side effects. It is a one-generation fixed-parent diagnostic of the multi-generation
reference's proxy, not a replacement multi-generation campaign.

## Observed Colab diagnostic, 2026-12-08

The frozen source executed once through HeptaRuntime on a Colab CPU runtime.
Python was 3.13.18 and NumPy 2.4.6. All five diagnostic tests passed. The exact
source, data, scores, candidate checkpoints, logs and the independent circuit
stability run are retained in `evidence/cloud-originals.tar.gz`; its SHA-256 is
`e2683d43ce80cef3bb9c3fc6d03cdeb3e4f6ec8a593edee1fe1f291dfcc24636`.
The execution record finished `COLLECTED`, with the owned runtime's release
confirmed. The report is an unmodified cloud artifact.

| Seed | R16 versus R64 rank correlation | R16 winner at 64-step proxy: regret | R16x4 winner at 64-step proxy: regret |
| --- | ---: | ---: | ---: |
| 41 | 0.9286 | 1.5625 percentage points | 0 |
| 67 | 0.9222 | 0.78125 percentage points | 0.78125 percentage points |
| 101 | 0.8675 | 4.6875 percentage points | 4.6875 percentage points |

R64's highest-scoring policy is index 1, `(replay=0, learning_rate=0.12)`, in
all three repeats. R16's deterministic tie-broken winner is index 0,
`(replay=0, learning_rate=0.03)`. Seeds 41 and 67 strictly favor index 0 at
16 steps; seed 101 ties indices 0 and 1. Consequently this is two strict ranking
reversals and one unresolved short-horizon tie, not three strict reversals.
R16x4 resolves the disagreement for seed 41 but still strictly favors index 0
for seeds 67 and 101. More short repetitions did not remove every discrepancy.

These are proxy-ranking diagnostics. The original learner samples policies from
the full softmax distribution, rather than selecting the proxy argmax. R16 and
R64 select identical final checkpoints for seeds 41 and 67; only seed 101 changes
its selected checkpoint in this comparison. The fixed 128-row proxy fitting set
still differs from the 256-row candidate training set in every arm.

| Seed | Uniform D accuracy | R16 D accuracy | R64 D accuracy | R16x4 D accuracy |
| --- | ---: | ---: | ---: | ---: |
| 41 | 0.89453125 | 0.95703125 | 0.95703125 | 0.9453125 |
| 67 | 0.9609375 | 0.9609375 | 0.9609375 | 0.9609375 |
| 101 | 0.9765625 | 0.96484375 | 0.9765625 | 0.96484375 |

The descriptive mean R64 minus R16 is 0.00390625; R64 minus R16x4 is 0.0078125.
The small reused synthetic cohort supports no significance, generalization,
recursive-improvement or production-adoption claim. It establishes that the
16-step proxy does not reliably preserve the 64-step policy ordering in these
fixed-parent examples. It does not establish that switching the multi-generation
learner to R64 improves net utility.

Across all seeds and arms, the run used 3,456 proxy SGD updates, 2,304 candidate
SGD updates, 144 A-validation calls, 36 candidate B calls, 12 baseline B calls
and 12 D accuracy calls. Total proxy wall times were 0.02586 s for R16,
0.09269 s for R64 and 0.10302 s for R16x4. The diagnostic body took 0.44092 s
wall / 0.43569 s CPU. The combined wrapper, imports, tests and two studies took
1.29246 s wall before final packaging. Its `process_time` field, 0.69817 s,
excludes child-process CPU time; it is not total provider CPU consumption.
Cloud provisioning, polling, collection and teardown are outside those timers.
Energy and provider billing remain unmeasured. No longer run is inferred from
the orchestration interval, and the unequal validation calls preclude treating
R64 and R16x4 as fully equal-cost experiments.
