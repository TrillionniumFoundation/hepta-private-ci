# Pre-freeze review: tighter source-only paired-difference range

The source assumptions, six-tick horizon and exact/F64 error recurrence in [BOUND_AND_STATISTICS.md](BOUND_AND_STATISTICS.md) already imply a tighter constant for the proposed mean test. This is a review amendment to consider **before** any prospective draw; it does not modify DESIGN_DRAFT.json or change the registered older experiment. No fresh outcome or empirical range is used.

Write (a=1+1/50{,}000{,}000{,}000), and use exact rational arithmetic below. The given weighted-DAG interval is [−a^6 − S/4, a^6] for each policy, where S = sum(a^j, j=1..6), including early termination and nonunit stored edge masses. The absolute error of each ordered F64 initial value relative to its exact counterpart is at most E = 9 × 2^−50 × sum(a^j, j=0..5). Thus before rounding the final subtraction, the absolute difference between the two reported values is at most 2a^6 + S/4 + 2E. This is less than four; a further 2^−51 is conservative for the final binary64 subtraction under the same numerical premises.

The resulting certified span exceeds 3.5 by only 3.450964e-10. Consequently **B = 3500000001/1000000000** is a valid rational range bound for either sign of the stored paired difference under the already stated source contract. The exact check below compares rationals, not converted decimal display values.

```python
from fractions import Fraction as Q

a = 1 + Q(1, 50_000_000_000)
S = sum(a**j for j in range(1, 7))
E = 9 * Q(1, 2**50) * sum(a**j for j in range(6))
span = 2*a**6 + S/4 + 2*E + Q(1, 2**51)
B = Q(3_500_000_001, 1_000_000_000)
assert span < B < 4
assert Q(99, 100)**512 < Q(1, 160)
```

The same product-mean/Markov argument remains valid with this pre-fixed B and the same alpha, delta, strata and sample count. For constant effects the zero-delta break-even reduces from 0.04981 to 0.03487; the actual positive delta is unchanged. This is only a sensitivity calculation, not a guarantee of power, transfer or adoption. The exact binomial tail gate and multiplicity allocation are unaffected. Do not choose between the two bounds using prospective observations. If adopting this amendment, freeze its exact decimal rational, recheck the original generator and numerical assumptions, and retain the existing fail-closed input and utility checks.
