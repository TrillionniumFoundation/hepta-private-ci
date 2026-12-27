# Independent compact H3 source review

**Result: no functional defect found in the reviewed generator, interval construction, or emitted HIA source.** For every valid Q30 integer input, the compact source computes the same policy index and packed utility as the original 128-policy integer specification. This is a source/arithmetic conclusion; compiled native refinement remains a separate qualification.

## Reviewed artifacts

- Generator: `tools/hcsn/direct_programmed_stem_20261227/hia_control/compile_compact.py`, SHA-256 `14938ff58be984d85feeb2729dee9424c74d8e7cbf4afdeffc56b594c9ddc16b`.
- Emitted source: `research/hcsn_direct_programmed_20261227/hia_control/compact/selector.hiaasm`, 2,508 bytes, SHA-256 `eaa63503249208a73e4bd95ee74fa7b9d2b9c1f221e439dad49dd2b7426f13f6`.
- Compact `compression.json` and the complete copied `weights.json`; original full selector source; independent `quantization_review.json` and actual frozen `alpha_3`.

The compact source and generator hashes match the compression record. The copied weights are byte-identical to the full baseline weights. Independently reconstructing all 256 Q32 coefficients from the exact binary64 source values reproduces that table. No baseline files were modified by this review.

## Interval routing and exact equivalence

| Valid integer R, inclusive | Selected policy | Routing condition |
|---:|---:|---|
| 0–55,658,492 | 9 | First unsigned `compare.le` succeeds |
| 55,658,493–899,875,193 | 13 | First comparison fails; second succeeds |
| 899,875,194–1,073,741,824 | 77 | Both threshold comparisons fail |

The thresholds use the correct inclusive endpoints. Their order and the preceding domain guard leave neither a gap nor an overlap. The generator requires exactly these three intervals and repeats 762 strict endpoint inequalities: each winner against the other 127 original rows at both endpoints of its interval. Each score difference is affine in R. Positivity at both endpoints proves a unique winner throughout the interval; the three intervals cover every one of the 1,073,741,825 valid inputs. This also preserves the earlier certificate's absence of top-score ties on the integer grid.

The emitted policy blocks contain precisely the expected coefficients:

| Policy | U[i,0] | U[i,1] |
|---:|---:|---:|
| 9 | 5,385,065,095 | 9,930,718,614 |
| 13 | 5,349,158,248 | 10,587,512,584 |
| 77 | 4,061,853,249 | 10,836,235,279 |

Each block computes `U[i,0]*(2^30-R)+U[i,1]*R` with checked u64 operations. It then adds `2^29`, shifts right by 30, shifts left by 7, and ORs the selected index. These are the original rounding and packing operations. All selected indices are below 128, so the index bits and shifted utility bits do not overlap. Since the selected policy is the unique full-table integer maximum, the complete packed result is identical to the full source specification; this compression introduces no additional numerical approximation.

The six interval endpoints were checked independently with exact Python integer arithmetic:

| R | Policy | Packed result, identical for both formulas |
|---:|---:|---:|
| 0 | 9 | 689,288,332,169 |
| 55,658,492 | 9 | 719,448,785,545 |
| 55,658,493 | 13 | 719,448,786,061 |
| 899,875,193 | 13 | 1,246,628,767,629 |
| 899,875,194 | 77 | 1,246,628,768,461 |
| 1,073,741,824 | 77 | 1,387,038,115,789 |

These are targeted arithmetic checks, not executions of the emitted machine code.

## Bounds, invalid inputs, and preserved differences

The u64 entry guard checks `ready <= 2^30` and routes larger u64 inputs directly to `trap bounds`. No subtraction or score arithmetic precedes that guard. The type excludes negative inputs at the HIA source level; host type validation remains part of the adapter's existing contract.

The prior overflow proof applies unchanged: the largest possible score is 11,635,319,033,766,608,896, and adding the rounding constant remains below 2^64. Scores can exceed 2^63. The compact source avoids score comparisons entirely, but still requires correct u64 multiplication, addition, logical shifts, checked arithmetic, and unsigned domain comparison. Packed output remains below 2^41.

This exact compression preserves both differences from the frozen FP64 head:

- R=55,658,493: exact/FP64 policy 9 becomes integer policy 13; both root actions are `hold`; exact regret is approximately 6.878153925164412e-11.
- R=899,875,193: exact/FP64 policy 77 becomes integer policy 13; root action changes from `emit` to `hold`; exact regret is approximately 6.805311279504826e-11.

The Q32 coefficient and Q30 input error bounds in `QUANTIZATION_REVIEW.md` remain unchanged. The compression does not claim FP64 policy equivalence at those inputs.

## Provenance and native refinement limit

The generator binds the baseline weights by their recorded digest, checks the supported frozen generation and scales, ties the review to the source parameter digest, validates coefficient dimensions and bounds, and rechecks the strict interval proof using the actual bound weights. The compact source embeds only six alpha components while retaining the full 256-component weights artifact for provenance. That copied artifact's `native_computation` description refers to the full baseline; `compression.json` supplies the compact execution description of two threshold branches followed by one selected-policy score.

**This reviewer made no HIA calls, launched no native execution, and performed no broad test suite or full-grid enumeration.** Whole-grid equivalence here follows from exact arithmetic and source inspection. It does not prove compiler lowering, emitted machine-code behavior, or whole-grid native execution. Separate native fixture or refinement evidence must retain that distinction. The original full-128 baseline remains the reference artifact.
