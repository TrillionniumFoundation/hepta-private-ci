# Independent H3 Q32 / Q30 quantization review

**The specified arithmetic is u64-safe and has exactly two policy mismatches on the complete Q30 grid.** This is an exact source/integer-arithmetic certificate; no native machine code was executed by this review.

## Reproduce

Run from the repository root:

```sh
python -B research/hcsn_direct_programmed_20261227/hia_control/quantization_review.py --check
```

`--check` independently recomputes the certificate and requires byte-identical JSON and Markdown. `--write` regenerates only those two review files. NumPy reads the NPZ and checks the two FP64 fixtures; every envelope, inequality, boundary, and error bound uses Python integers and `Fraction`.

Source: `research/hcsn_direct_programmed_20261227/finite_control_qualification/base/parameters.npz`; tensor `alpha_3`, 128 by 2 float64. Source SHA-256: `2808c0a439479d3efa7e38216c2f7b8e1bb243f8d63474b655f0c690715e554e`.

## Representation and overflow

Set S=2^30, T=2^32, C=1. Form U[i,s]=floor(T*(exact binary64 alpha[i,s]+1)) by converting alpha to Fraction **before** adding 1. For integer 0<=R<=S, score[i]=U[i,0]*(S-R)+U[i,1]*R. Retain the first maximum using strict **unsigned** greater-than on the full, unrounded scores.

Return P=(((best_score+2^29)>>30)*128)+index. Decode index=P&127 and utility=(P>>7)/2^32-1. The utility round is nearest with half values rounded upward.

| Quantity | Certified value |
|---|---:|
| Minimum / maximum U | 2,239,910,999 / 10,836,235,279 |
| Maximum score | 11,635,319,033,766,608,896 |
| Maximum score plus rounding constant | 11,635,319,034,303,479,808 |
| Conservative inclusive packed bound | 1,387,038,115,839 |

Every shifted alpha is in (0,3), hence U<=3T-1, score<=S*max(U)<3*2^62, and score+S/2<3*2^62<2^64. Each nonnegative product also fits. Packed output is below 3*2^39<2^41 and is exactly representable as binary64. Coefficients require more than 32 bits, and scores exceed 2^63: unsigned comparison is essential. Reject out-of-range R before computing S-R.

## Exact whole-grid certificate

The script constructs both rational upper envelopes. For each of their three integer winner intervals, it checks the claimed winner against all 127 other lines at both integer endpoints. Every gap is strictly positive. An affine difference cannot become negative or zero between two strictly positive endpoints, so the checks prove uniqueness on every integer in the interval. The intervals are contiguous and cover all 1,073,741,825 inputs. This checks 762 strict inequalities per domain, rather than enumerating the grid. Continuous segment endpoints are also checked against every competitor.

| Policy | Exact binary64-coefficient interval R, inclusive | Integer-specification interval R, inclusive |
|---:|---:|---:|
| 9 | 0–55,658,493 | 0–55,658,492 |
| 13 | 55,658,494–899,875,192 | 55,658,493–899,875,193 |
| 77 | 899,875,193–1,073,741,824 | 899,875,194–1,073,741,824 |

Rational boundaries are probabilities p; none lies on the Q30 integer grid.

| Transition | Exact boundary p | Q32 boundary p |
|---|---|---|
| 9 → 13 | 100402822607229/1936931871189581 | 35906847/692700817 |
| 13 → 77 | 10798697010419785/12885134202631769 | 34792027/41514262 |

Both domains have **no top-score tie at any integer input**. Strict greater-than implements earliest integer maximum generally; it does not promise the original earliest FP64 maximum near a tie.

## Exactly two mismatching inputs

| R | Exact / observed FP64 policy | Integer policy | Action effect | True utility regret |
|---:|---:|---:|---|---:|
| 55,658,493 | 9 | 13 | hold → hold | 6.8781539251644121e-11 |
| 899,875,193 | 77 | 13 | emit → hold | 6.8053112795048265e-11 |

The complete mismatch set follows by intersecting the two certified partitions. The JSON also records exact rational regrets, integer scores, and packed outputs for these fixtures.

## Error and margin bounds

Let v_i(p)=alpha[i,0]*(1-p)+alpha[i,1]*p, V(p)=max_i v_i(p), r=R/S, and epsilon=1/T. The quantized utility q_i(r)=score[i]/(TS)-1 equals v_i(r)-e_i(r), where 0<=e_i(r)<epsilon. Thus the selected policy's true utility regret is below epsilon at r. Rounding the output adds at most half a Q32 unit, so -3*epsilon/2 < returned_value-V(r) <= epsilon/2.

For arbitrary finite p in [0,1], nearest Q30 rounding gives delta=|r-p|<=1/(2S). With L=max_i|alpha[i,1]-alpha[i,0]| and D=max_i slope_i-min_i slope_i, policy regret is below epsilon+D*delta. Returned-value error is greater than -3*epsilon/2-L*delta and at most epsilon/2+L*delta.

| Bound or constant | Value |
|---|---:|
| Coefficient epsilon / grid regret strict upper | 2.3283064365386963e-10 |
| L | 1.7055096332274435e+00 |
| D | 9.3760200747694533e-01 |
| Grid returned-value error, strict lower | -3.4924596548080444e-10 |
| Grid returned-value error, upper | 1.1641532182693481e-10 |
| Arbitrary-p policy regret, strict upper | 6.6943560143790456e-10 |
| Arbitrary-p returned-value error, strict lower | -1.1434357768052460e-09 |
| Arbitrary-p returned-value error, upper | 9.1060513315137640e-10 |

An exact top-two margin greater than epsilon guarantees the same policy at r. At arbitrary p, a margin greater than epsilon+D/(2S) guarantees agreement after belief rounding. Smaller margins are near ties and need not disagree. A pair-specific guarantee replaces D by the two policies' absolute slope difference.

## FP64 and native coverage limits

The smallest exact top-two grid margin is 6.8053112795048265e-11. The combined error bound for two ordinary binary64 dot products is 1.0145268858092099e-15, using gamma_3*max_abs_alpha per dot. Both Q30 belief components are exactly representable, with no overflow or underflow. Under that standard arithmetic model, exact coefficient and FP64 winners agree on the entire grid. NumPy was actually evaluated only at the two listed mismatch fixtures; no full-grid FP64 execution is claimed.

For arbitrary host beliefs, define the baseline as (1-p,p). The existing Belief class also accepts pairs whose sum differs slightly from one; reducing such a pair to ready alone adds a separate normalization difference. FP64-measured margins should include dot/complement error in the threshold.

**No HIA calls or whole-grid native machine verification were performed.** The script independently reads frozen source alpha and does not consume or alter weights.json, reference.json, workload.json, selector.hiaasm, or compiler/runtime artifacts. This certificate proves the mathematical source/integer specification. Generated weights, native unsigned operation semantics, compiler lowering, and machine outputs require their own qualification. A native fixture comparison is distinct from executing all 1,073,741,825 inputs.
