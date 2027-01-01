# Recorded phase-cell experiments

This directory preserves actual outputs, not a statement of production adoption.

## Frozen source version

The initial candidate source is available at commit
`6cdcd6f8042b60a8f155d3d075a1c4f3a63668b6`; its `model.py` SHA-256 is
`5fe1d33e7aeef3dde5b62aee7c10149700c23a7b5cd71c1ad91473a09a95cef8`.
The original test, independent oracle, runner and protocol are at
`cf0fb5072db9abc91faeae1796b3bec2b24e0ffd`. The HIA source and adapter are at
`4d55879f4abe2aa3d891005a821b6100b4227103`. Later boundary fixes have a different
model-source identity and are reported separately. Stored parameter identities
can remain equal when a runtime input contract changes.

## Initial runs

`frozen_v1_runs.tar.gz` contains both original output directories, including
all per-episode outputs and input summaries, parameter artifacts, manifests and results.
Its SHA-256 is
`3320f0ef4aa487e84f376be67cf6acf7ee0fde8b5ade2456c18965315fb9ac90`.

| Run | Episodes | Seconds | Native calls | Maximum state discrepancy |
| --- | ---: | ---: | ---: | ---: |
| Python v1 | 6,000 | 75.075737313 | 0 | 2.88658e-15 |
| HIA v1 replay | same 6,000 | 135.909542287 | 3,022,782 | 2.88658e-15 |

Both use the same three episode seeds. They are one 6,000-episode task panel
executed through two numerical paths. The HIA run executes native scalar
arithmetic for posterior propagation, emission multiplication and normalization;
Python supplies matrix coefficients, loops, validation and observation data.
Final delayed forecasts use Python/NumPy `Model.forecast`; the native path covers
observation-update arithmetic, not complete-model execution.
These elapsed times are complete qualification-loop durations, with oracle and
multiple baselines. They are not isolated kernel latency benchmarks.

All parameters come directly from the declared synthetic process: rate 1 and
three F32 sensor accuracies. The half-rate parent is an intentionally
misspecified control, not an existing deployed checkpoint recovered from a
device. No optimizer, gradient or GPU was used. The exact four-state Bayesian
oracle ties the candidate as expected. Log-loss uses natural logarithms after
clipping probabilities to `[1e-12, 1-1e-12]`, as specified by the frozen scorer.
Paired 95% intervals use the mean per-episode loss difference plus or minus
`1.96 * SE`, with the sample standard deviation divided by the square root of
the episode count. These normal-approximation intervals are descriptive and
are not corrected into one simultaneous multi-comparison guarantee.

The original protocol and results are also exposed as uncompressed JSON files
for inspection. The archived `episodes.jsonl` preserves each episode's input
hash, observation count, remaining time, delay, target and predicted
probabilities. It does not store every observation or hidden phase along the
trajectory. Inputs can be regenerated with the frozen generator, declared
seeds and environment.

## Native arithmetic controls

`native_build_v1.json` is the compiler/build receipt. Some build-stage fields
correctly say execution was not yet qualified at build time; subsequent actual
execution is evidenced by `native_controls_v1.json` and `hia_v1_results.json`.
The source-preserving compiler is pinned to Hepta commit
`809f3523b585a33f2229db941de052cce9b35be8`. The tested ELF SHA-256 is
`e65532c016434cd11d96652377cb0f2af99b1417fb903ad8c43dee69587481ae`.

The controls include 20,090 valid positive-division cases, 10,000 add/multiply
cases, 1,000 independent array-forward cases, invalid probability contracts,
zero evidence and a minimum-subnormal evidence case. They are sampled numerical
checks, not a proof of compiler refinement or whole-language correctness.

## Repaired source and fresh confirmation

The v2 boundary fix is commit `f260bb7b21e73ebe8f8fcdaccee36bab257ea010`.
Its model SHA-256 is
`ae7d31f0a71ad8734af39e203930b322a46202cba63d5969a0d4e8aba5e0facd`.
`boundary_v2_RESULTS.json` and the actual test log record 13 passing tests.
The weight identity is unchanged because the repair changes input validation
and clock semantics, not the stored generator or emission parameters.

`confirmation_v2_run.tar.gz` preserves all original artifacts for 6,000 fresh
episodes, with both Python and HIA outputs. Its SHA-256 is
`0b98c690b6a8abe2e892954dde4d40fb1e5e298d9e1c298be5ef29cfc6542547`.
The maximum HIA discrepancy was `3.4416913763379853e-15`; the run made 3,021,018
native entrypoint calls and took 142.242675272 seconds including every baseline.

Seeds 2027011101, 2027011102 and 2027011103 were declared before generating this
new panel. The runner's only task-design change is explicit `seed_offset=1000`.
The old and new panels contain 12,000 distinct episodes in total. Parameter
artifacts, all scores and intervals remain visible regardless of outcome.
