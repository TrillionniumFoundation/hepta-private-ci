# Where the programmed stem loses usable historical cues

This is a **development-only follow-up** to `METHOD.md`. It preserves the original
24 comparisons and does not reclassify any previously observed future task as a
new blind test. It is a localization experiment, not a claim of learned memory,
seven-family capability, HIA execution, or RSI.

## Exact question and interventions

`causal_trace.py` uses the same source-bound `DirectProgram("smoke")`: 37,212
assigned F32 scalars, width 64, two renewal blocks. It distinguishes an explicit
state reset, decay in recurrent state, numerical visibility of that state in the
final hidden vector, and a decoder that fails under a change in sequence length.
The source consumer already exposes every layer's `(b, ready)` state and an edit
cache. Continuation callers must carry state across chunks. `state=None` at the
query explicitly initializes state again; functional family names do not repair
that input contract distinction.

Training data are exactly the original 64 paired development samples at gap 2
(128 examples; seed 2026122801). A second development stream contains 64 pairs
with seed 2026122811 and maximum gap 128, using development cue channel 0 and
query +1. The same cue, nuisance prefix and final query are reused at gaps 0, 2,
4, 8, 16, 32, 64, 96 and 128. Each shorter sequence is a prefix slice plus the
same final query. No gap resamples an easier cue. This is extended development
analysis, not an independent estimate of future task performance.

Five interventions were listed in the source before this follow-up ran. None is
selected or deployed:

| Variant | Exact change | Interpretation |
| --- | --- | --- |
| `original_f32` | None | Original assigned weights and deployment arithmetic |
| `same_assigned_weights_f64` | Widen assigned F32 weights and inputs to F64 | Precision counterfactual outside the F32 deployment contract |
| `time_bias_minus2_f32` | Subtract 2 from all block time biases | Slower durations at the same positive duration floor |
| `time_bias_minus6_f32` | Subtract 6 from all block time biases | Approach that floor |
| `out_gain16_f32` | Multiply block output weights and biases by 16 | Test state-to-residual attenuation |

Edited weights lose the original compiler/construction identity. Production use
would require a new artifact, identity, bound qualification and promotion. The
original loader is not changed to approve edited checkpoints.

## Conditional decay result

For one first-block channel after the cue, paired examples have identical
subsequent block inputs and hence identical subsequent coefficients. The source
map is

\[
b_{t+1}=d_{b,t}b_t+g_ta_t+r_{b,t},\qquad
a_{t+1}=d_{a,t}a_t+r_{a,t}.
\]

Subtracting trajectories cancels offsets in real arithmetic:

\[
\Delta a_{t+1}=d_{a,t}\Delta a_t,\qquad
\Delta b_{t+1}=d_{b,t}\Delta b_t+g_t\Delta a_t.
\]

The source has `db = exp(-0.75 * dt)`, `da = exp(-(0.5 + hit) * dt)`,
`0 <= hit <= 1`, `dt >= 0.05`. For accumulated duration \(S=\sum_t dt_t\),
variation of constants across frozen-rate intervals gives

\[
|\Delta a(S)|\le e^{-S/2}|\Delta a(0)|,
\]

\[
|\Delta b(S)|\le e^{-3S/4}|\Delta b(0)|+
\frac34(e^{-S/2}-e^{-3S/4})|\Delta a(0)|.
\]

The cross term bounds the integral
\((3/16)\int_0^S e^{-3(S-u)/4}e^{-u/2}du\) using `hit <= 1`.
Since \(S\ge0.05n\), ready-state amplitude is bounded by \(e^{-0.025n}\):
the slowest permitted e-fold time is 40 events. The homogeneous boundary term
has e-fold time at most 26.67 events; the coupled boundary is not a single
exponential.

These are conditional **state-difference bounds**, not error/generalization
bounds. Tiny differences can still carry information in exact arithmetic. A
time-bias edit cannot establish arbitrary lossless retention while keeping the
current duration floor and rates. The second block receives history-dependent
inputs; the first-block proof must not be silently extended to the full network.
The numerical first-block difference recurrence is checked against evaluated
states, with local discrepancy 1.11e-7. This is not a machine-checked proof.

## Measurements and information boundary

Every variant/gap retains 11 stage measurements: embedding, final hidden,
hidden minus current embedding, and each block's boundary, ready, output and
combined state. There are 495 observations with maximum/RMS paired differences,
exact collisions, pair-center variability and contrast in F32 spacing units.
Pairs are measurement instruments. No decoder sees the other member, pair ID,
cue label or clean target. The current embedding uses the current input alone;
subtracting it adds no extra history.

Four readouts use hidden, hidden minus embedding, block-0 state or block-1 state.
They retain original train-only standardization, scale floor 1e-6, ridge 0.01
times example count and `[Z,Q*Z,Q,1]` grammar. Each fits only at gap 2. All 180
variant/gap/readout scores are retained. Wider state readouts are diagnostic
alternatives, not a compute- or parameter-matched benchmark.

Noise is a shared Bernoulli(0.125) label flip per pair. Expected error integrates
that known noise. The sufficient-history Bayes error is 0.125; current-input
collapse has Bayes error 0.5. Finite observed accuracy may exceed 0.875 without
contradiction. There are 64 independent sampled pairs per stream, not 128
independent observations.

## Local development observations

The NumPy trace agrees with the original numerical reproduction to maximum
hidden error 1.19e-7 and ran in 5.60 seconds. It is not Torch execution.

The independent ROG Torch 2.5.1+cpu run is retained in
`rog/torch/causal_rog_result.json`. It executed the original source consumer and
edit cache in 2.119 seconds, with original-trace parity error 2.98e-8 and
first-layer difference-recurrence error 1.13e-7. Its gap-2 state/residual Bayes
result, cross-length failures, surviving state differences and exact reset
collisions support the same bounded conclusions below. F32 stage amplitudes
vary slightly between numerical backends; the table is explicitly the local
NumPy observation, while the Torch artifact preserves its own values.
All 180 fixed-readout expected classification errors match between these two
backends. Expected Brier values differ by as much as 0.002244, so calibration
agreement is not claimed. The cross-environment comparison retains this
numerical sensitivity as well as the negative classification results.

| Original F32 gap | Block-0 state pair maximum | Block-1 state pair maximum | Hidden pair maximum | Fixed hidden ridge expected error |
| --- | ---: | ---: | ---: | ---: |
| 4 | 1.069e-2 | 3.477e-2 | 1.290e-5 | 0.423828 |
| 16 | 4.351e-3 | 8.675e-3 | 2.988e-6 | 0.476563 |
| 64 | 2.452e-4 | 1.795e-4 | 8.941e-8 | 0.500000 |
| 96 | 4.208e-5 | 3.058e-5 | 2.980e-8 | 0.500000 |
| 128 | 7.451e-6 | 5.245e-6 | 2.980e-8 | 0.500000 |

1. **Short-horizon state contains usable information.** At gap 2 on the second
   development stream, either block state and the residual readout reach
   expected error 0.125. Final hidden gives 0.376953. This supports a readout
   problem at that horizon, not an absence of memory.
2. **That decoder does not transfer across lengths.** State/residual readouts
   give error 0.5 at gaps 0 and 4 and all longer gaps, while state differences
   remain nonzero. Calibration at training gap 2 is not length invariant.
3. **State is more visible than its contribution to hidden.** At gap 128, F64
   hidden still has pair difference 7.75e-10; F32 hidden differs from the F64
   trajectory by up to 1.02e-7. State differences remain around 1e-6. The small
   programmed `out` scale and current-input residual are concrete numerical
   concerns. F32 pair difference is no longer an accurate amplitude estimate
   of the real-arithmetic historical signal.
4. **Complete finite-F32 erasure was not demonstrated.** No paired final hidden
   vector is exactly identical at any measured non-reset gap. Even F64 values
   rounded once to F32 differ in at least one coordinate. Claiming that all
   historical information disappeared would exceed the measurements.
5. **Candidate edits do not solve the task.** At gap 96, time-bias -6 increases
   block-1 difference from 3.06e-5 to 6.47e-4. Output gain 16 increases hidden
   difference to 1.19e-7. Fixed readout error remains 0.5. These failures stay in
   the report; amplitude and slower dynamics alone do not close the blocker.
6. **Reset is exact and separate.** Running only the identical final query with
   `state=None` makes all 64 pairs identical. The original Bayes bound then
   applies regardless of precision or downstream classifier complexity.

## Concrete engineering consequences

First, make continuation typed: bind all layer state to sequence/session, model
artifact, layout and event position, and make reset explicit. Chunk equivalence
supports this direction. More parameters cannot repair callers discarding state.

Second, investigate a typed persistent-memory readout separate from the small
residual path. Raw state works at gap 2 but fails at gap 4, so it also needs a
horizon-aware or invariant decoding construction. Replacing hidden with raw
state alone is not supported as a completed fix.

Third, if the task requires lossless longer retention, define a new memory
contract: for example an explicit write/hold gate whose hold map is identity,
bounded external associative state, or a separately qualified slow-state
template. Each changes admissible dynamics and needs qualification for write
interference, stale-state reuse, memory cost and long-horizon behavior. A bias
edit inside the current positive duration floor cannot certify that contract.
No candidate is promoted on this development-only evidence.

## Reproduction and source consumer qualification

```sh
OPENBLAS_NUM_THREADS=1 python3 research/cell_rsi_audit_20261228/stem_aliasing/causal_trace.py \
  --output research/cell_rsi_audit_20261228/stem_aliasing/causal_local_result.json
```

`--backend torch` loads the unchanged source consumer and uses its edit cache.
Original F32 calls `forward_checked`; F64 calls the source directly and is
explicitly outside the F32 input contract. The separate original 24-row experiment
uses `diagnostic.py --backend torch`. Environment-specific results and remaining
limits are recorded in `ENVIRONMENT_REPRODUCTION.md`.
