# Historical fixed-B calibration: lower fitting error did not improve task value

The one frozen five-parent, five-arm study completed and passed independent artifact readback. Every edited arm had lower mean task value than KEEP on each of the five parents. All ten DIRECT candidates passed their numerical KKT gates and had lower same-target least-squares loss than the corresponding 128-step GD candidates. Neither fact certified task improvement.

## Task value across the original 160 worlds

| Arm | Mean NDU | Mean change from KEEP | Worst world change | Improved / harmed / unchanged |
| --- | ---: | ---: | ---: | ---: |
| KEEP | 0.237746652729 | +0.000000000000 | +0.000000000000 | 0 / 0 / 160 |
| RAW_DIRECT | 0.182496600008 | -0.055250052721 | -0.537668076040 | 54 / 92 / 14 |
| RAW_GD | 0.169898752046 | -0.067847900683 | -0.535071209027 | 46 / 93 / 21 |
| ALIGNED_DIRECT | 0.180802477241 | -0.056944175488 | -0.496414306203 | 55 / 86 / 19 |
| ALIGNED_GD | 0.166235590779 | -0.071511061950 | -0.536439356582 | 44 / 102 / 14 |

These are exact arithmetic aggregates of the observed ordered-F64 utility words, displayed as decimals. The independent exact stored-DAG aggregates are retained separately and have the same improvement/harm counts. All 160 world-level records, including every loss, are in `WORLD_RESULTS.json`.

## Per-parent means

| Parent | KEEP | RAW DIRECT | RAW GD | ALIGNED DIRECT | ALIGNED GD |
| --- | ---: | ---: | ---: | ---: | ---: |
| 11 | 0.230056079 | 0.178079140 | 0.151664198 | 0.178210047 | 0.140057440 |
| 23 | 0.241768306 | 0.197945766 | 0.192172679 | 0.193702573 | 0.188817970 |
| 37 | 0.256055106 | 0.191879206 | 0.171534088 | 0.184556458 | 0.170865839 |
| 53 | 0.224402679 | 0.157521537 | 0.178848595 | 0.165917451 | 0.170681881 |
| 71 | 0.236451094 | 0.187057350 | 0.155274201 | 0.181625857 | 0.160754823 |

DIRECT produced better task means than same-target GD for four parents; parent53 went the other way for both targets. ALIGNED exceeded RAW for only two DIRECT parents and one GD parent. The overall ALIGNED-minus-RAW mean was negative for both solvers. These observations were not used to select an arm, change a target, tune a radius or repeat a run.

## Fit and compute comparison

The unchanged objective is the sum of squared legal-row residuals divided by twice the common legal-row count, with one original Q147 ball per parent. B49 and all non-head canonical bytes remain fixed. All twenty edits reduced their own fitting loss relative to KEEP. All DIRECT solutions used essentially the entire ball, while the prescribed 128-step GD solutions remained inside it. Numerical KKT is reported as an observation, not an exact least-squares theorem.

| Timed stage, summed across five parents | CPU seconds | Wall seconds | Calls |
| --- | ---: | ---: | ---: |
| shared_least_squares_setup | 0.044573426 | 0.049259059 | 5 |
| RAW_DIRECT_solver | 0.020931815 | 0.034426475 | 5 |
| RAW_GD_solver | 0.472649382 | 0.487258576 | 5 |
| ALIGNED_DIRECT_solver | 0.013870304 | 0.020409884 | 5 |
| ALIGNED_GD_solver | 0.440480342 | 0.448722273 | 5 |

These intervals include the specified synchronous raw-return retention and exclude surrounding ledger writes. The shared Gram/eigensystem setup serves all four edited arms; it must not be added four times. They are contained within the inclusive science and owner totals, not extra costs. Faster numerical fitting here does not establish a faster quality-improving training procedure.

The external owner wait observed **25.629846 CPU seconds and 30.639147 wall seconds**, exit0. Its internal whole-job observation was 25.579639 / 30.502240; these include overlapping work and are not additive. The owner's final write/exit tail is explicitly outside its internal snapshot. Independent complete readback added 2.757975 CPU seconds / 2.873183 wall seconds, with zero new head, DP or solver calls.

The completed algorithmic ledger contains 800 strict head contexts / 361,870 rows; 800 ordered-F64 policy DPs; 128 new exact fixed-B teacher DPs plus 32 authenticated reused fit53 teachers; 640 certificates containing 1,280 exact policy DPs and 640 occupancy passes; 15 Gram/eigensystem blocks; and 1,280 projected GD updates. It contains no hidden forward, new world, entropy draw or neural backpropagation. The prior fit53 reconstruction cost and full readback remain separately retained; its target-only CPU cannot be separated from its additional certificate work.

## What this establishes

The previous free-state alignment construction remains mathematically decision-consistent before shared-feature approximation, radius constraints and finite rounding. This experiment tests its use as a least-squares target for a shared represented head. In these fixed historical inputs, improving that scalar approximation objective did not improve task value. The result does not prove that the ball lacks better policies, that alignment can never help, or that a different objective would succeed. It is a negative mechanism result with all five predeclared arms retained.

This was not fresh confirmation and has no production adoption. The actual graph/value arithmetic and the exact stored-DAG arithmetic remain distinct. No raw head, score, model, private path or provider identity is published.

## Evidence

- Frozen source: `4eb5cc2b74d47df9406f93382dcf80b8dd81fe9b`, PR7653; unchanged pure numerical core from PR7650.
- Protocol: 15,466 bytes, SHA256 `748f436de386c56b82905d7ea236a35633231082cb78713308a0b87ae5730179`.
- Original result: 545,443 bytes, SHA256 `8e9a58226e4c9b0debb348dbc28cd4d6416ee5565d45a8d4c08da0a7e3c4b88e`.
- Original private science ZIP: 18,656,641 bytes, SHA256 `6210205732095246116266107afb9633e0df1c0fe9bfc3a2ee2af9b80e10826f`.
- Independent readback: 13 ZIP members, 2,445 frames, 4,070 raw arrays, 25 full represented models and exact radii, 800 saved-score argmax replays, 640 retained-certificate arithmetic checks; original 170 files rehashed. Complete readback is 1,790 bytes, SHA256 `a4ff4b191622cb286bb66978a04b1ca0c88f57e90aa8df84a6e86a4036d8a30d`.
- The pre-execution eight-key teacher-schema P1 and both original control records remain in the frozen source history. No scientific request was used to discover or retry that interface error.
