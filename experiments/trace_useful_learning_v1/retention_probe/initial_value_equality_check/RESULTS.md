# Explicit task-context retention probe

Twenty fixed seeds reuse the actual saved drift round-4 branches. The old route and every old affine head are frozen; the six-feature encoder is unchanged. A new explicit observed task-context label selects old or new through a fixed router. One new cell is trained only on the original role2 rounds7/8 data. Test roles101/102 are newly isolated and never fitted.

## Numerical results

| Panel | Method | Clipped risk | Raw MSE |
|---|---|---:|---:|
| old | context_aware_frozen_old_plus_new | 0.0721257 [0.0569433, 0.087308] | 0.182061 [0.154279, 0.209844] |
| old | wrong_context_stress | 1 [1, 1] | 2.25889 [2.2553, 2.26248] |
| old | blind_mixed_affine | 0.732596 [0.727923, 0.73727] | 1.01899 [1.0112, 1.02678] |
| old | blind_mixed_old_topology | 0.622312 [0.613199, 0.631426] | 0.717748 [0.695491, 0.740005] |
| old | saved_old_reference | 0.0721257 [0.0569433, 0.087308] | 0.182061 [0.154279, 0.209844] |
| new | context_aware_frozen_old_plus_new | 0.00649246 [0.00641349, 0.00657142] | 0.00649246 [0.00641349, 0.00657142] |
| new | wrong_context_stress | 0.976155 [0.965282, 0.987027] | 2.07454 [2.04687, 2.10222] |
| new | blind_mixed_affine | 0.392324 [0.387963, 0.396684] | 0.420022 [0.413085, 0.426959] |
| new | blind_mixed_old_topology | 0.534962 [0.525378, 0.544547] | 0.550304 [0.539768, 0.56084] |

Intervals are descriptive 95% Student-t intervals across twenty seeds. Clipped loss can saturate; raw MSE is retained. The mixed blind affine and old-topology models each receive 384 old plus 384 new training rows. The context-aware model retains the already learned old branch and fits its added cell on 384 new rows. This is not equal total historical training cost or equal information.

## Noninterference and cost

All twenty old branch digests are unchanged. In interleaved old/new batches, every old-context output is bitwise equal to an independently decoded saved old branch; maximum absolute change is zero. Unknown context labels are rejected. For any admissible old-context input, the program invokes the same frozen old function of the same encoded features. Under deterministic evaluation, this structural identity gives old-branch equality; the recorded finite test is a numerical check of that implementation, not a guarantee under changing encoders, route mappings or caller labels.

Each old tree has four leaves, 56 head scalars, seven nodes and six edges. The contextual extension has five leaves, 70 head scalars, nine nodes and eight edges: 14 additional head scalars (25% more), one context decision and one new leaf. Float64 head arrays rise from 448 to 560 bytes, excluding objects, routing metadata and runtime buffers. Measured local fitting and conditional-forward costs are recorded per seed; no native, GPU or network speed claim is made.

## What was repaired and what was assumed

The probe repairs the earlier unconditional overwrite/forgetting by adding an observable task-context signal and keeping the old branch. The frozen old branch preserves its existing errors as well as its capabilities. The fixed router knows which branch is required; this extra information and prior are essential, and swapped-label stress results show the dependence. The protocol does not discover task identity, infer an unknown task, learn a general circuit, retain knowledge under a changing shared backbone, or produce a foundation model or Chain receipt. The preceding failed-retention experiment remains intact.
