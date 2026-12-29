# Opt-in checked rounding for Q24 heads

This numerical experiment targets the version of q24_head.py at c2012b744706e8eec329e321fadc35949e4a51c4. It keeps the original exact routine and every production entry point unchanged. No command, configuration, workload, training permission or activation is added.

Use Python 3.10 or later and NumPy. The reference tests used Python 3.12 and NumPy 2.3.5 on Linux. This separate module accepts only the original generation-one 48-feature, ten-target input contract with fixed feature order, unit-weight squared error, zero prior, unit weight regularization, and an unregularized intercept. It relies on the caller to pin the contract and counts, verify the data and assignment, handle permissions, and validate real readers. It does not determine whether any observations were useful or authorized.

## Calls

```python
from tools.hcsn.pen_native_readout_20261228 import certified_q24_head

result = certified_q24_head.candidate(cell, record, expected, sample_count)
trial = certified_q24_head.candidate(
    cell, record, expected, sample_count, mode="try-certified"
)
```

Both calls return a Result with head, mode, and reason. Only head is in the original format. There is no automatic dispatch.

| Returned mode | Meaning |
|---|---|
| exact | The default invoked q24_head.candidate directly. |
| certified | A proposal passed strict integer rounding checks on all 490 numerical outputs. |
| exact-fallback | The numerical proposal could not be certified. The full original candidate ran. |

The opt-in path proposes a factor and ten solution columns. A failed lower bound, unavailable factorization, out-of-range grid point, or uncertain rounding cell triggers a whole-head fallback. Contract, record, final head and original exact-path errors propagate. Exact rational parameters are available only via the original solver. Different machines can take different paths and produce the same accepted head. The mode is a local diagnostic with no authority or attestation value.

## Integer certificate

For each right side solve A x = b in Q24 integer output units. Use Q = 2²⁴. A is the original regularized integer Gram matrix and b is Q times the original target moment column. Split A into a leading block K, a cross column u and the positive intercept entry t. Set h = t Q² and C = (t K − u uᵀ) / h.

A proposed factor L has integer entries at scale F = 2¹⁶. Accept only when the maximum absolute row sum of (t K − u uᵀ) F² − h L Lᵀ − h F² I / 2 is strictly below h F² / 4. The residual is symmetric and its spectral norm is bounded by that row sum. Positive semidefiniteness of L Lᵀ gives a lower bound of 1/4 on every eigenvalue of C. Each factor entry has magnitude at most 2²⁸, so the 48 products in a signed 64-bit dot product sum safely even in absolute value. Subsequent bounds use Python integers.

Convert the proposed solution to z / D with D = 2³⁶. Compute r = D b − A z exactly. Use the subscript v for the first 48 entries of r and 0 for the last. For the true error e, block elimination gives

```text
C e_v = (t r_v − u r_0) / (h D)
e_0 = r_0 / (t D) − uᵀ e_v / t
```

Take W = 4 ceil(norm₂(t r_v − u r_0)) and U = ceil(norm₂(u)), computed via integer square roots. With denominator t h D the absolute error numerators are bounded by t W for a weight and h abs(r_0) + U W for the intercept. For every proposed integer c obtained by nearest-even rounding of z / D require

```text
(D − 2 abs(z − c D)) t h > 2 error_numerator_bound
```

The entire interval now lies strictly between c − 1/2 and c + 1/2. This proves the final integer independently of floating-point accuracy. Even an exact half on the true solution cannot pass a strict interval check. The original exact routine handles that case. No additional file or data format is used.

## Synthetic tests

Run from the repository root.

```sh
python3 -BO -m unittest tools.hcsn.pen_native_readout_20261228.test_certified_q24_head
python3 -BO -m unittest tools.hcsn.pen_native_readout_20261228.test_q24_head
```

Or run from this directory.

```sh
python3 -BO -m unittest test_certified_q24_head
```
