# PGX1 exact ridge moments for offline Pen experiments

This research module is opt-in. No runtime, activation, consensus, publication or payment path calls it. It handles the squared-target readout objective only. The existing cross-entropy step uses a parent-dependent gradient and remains separate.

## Local use

Use CPython 3.11 or later with NumPy. The tests generate their own examples. Run them from the repository root.

```sh
python3 -BO -m unittest -v tools.hcsn.pen_native_readout_20261228.test_exact_ridge
```

From this module directory the equivalent command is shorter.

```sh
python3 -BO -m unittest -v test_exact_ridge
```

A synthetic two-slot comparison follows. A real distributed caller may have no access to a pooled reference. This example assumes an approved local comparison.

```python
import numpy as np
import exact_ridge as er

x = np.arange(6 * 48, dtype="<f4").reshape(6, 48) / np.float32(64)
y = np.array([0, 4, 2, 2, 1, 9])
parts = [(1, er.contribute(x[2:], y[2:])), (0, er.contribute(x[:2], y[:2]))]
pooled = er.merge(parts, [2, 4])
if not er.verify_partition(er.contribute(x, y), parts, [2, 4]):
    raise ValueError("different pooled moments")
gram, rhs = er.round_once(pooled)
```

The caller fixes feature extraction, sample membership, label order, disjoint slot assignments, processing rights and the parent artifact separately. Each slot carries an external zero-based index and a body. Expected counts follow index order and must be positive Python integers. A direct merge consumes its iterable once. For a tree, give each subtree a new index and its total row count. Validate original membership before regrouping. A missing, repeated or miscounted slot raises an exception. Keep the parent unchanged on any failure.

## Input and exact addition

The input is a finite little-endian binary32 NumPy array of shape (n, 48) and an integer label array of shape (n,) in 0 through 9. One contribution or aggregate covers 1 through 65,535 rows. The limit follows from the unsigned row field. Add a final column of ones to get X. Let Y be the ten-column one-hot matrix in ascending class order.

Each finite binary32 word represents an integer times a power of two. For each value choose its smallest nonnegative denominator exponent, assigning zero exponent to both signed zeros. Take the maximum s across the contribution and form the integer design Z = 2^s X. The module computes ZᵀZ and ZᵀY with Python integers. This uses object arrays and has material memory and CPU costs.

A merge at exponent t, the largest input exponent, shifts each Gram entry left by 2(t−s) bits and each target entry by t−s bits before addition. Maximum and exact integer sums associate. Disjoint partitions covering the same rows therefore yield identical aggregate bytes at any merge depth. The claim assumes faithful contributions, a common feature representation, unchanged row values and class mapping, and the declared size limits. Equal moments alone cannot establish row identity or prove correct computation.

## Bytes and transport

The PGX1 body has no alignment padding. All multibyte fields are little-endian.

| Offset | Size in bytes | Value |
|---:|---:|---|
| 0 | 4 | ASCII PGX1 |
| 4 | 2 | Unsigned row count |
| 6 | 1 | Unsigned exponent s, 0 through 149 |
| 7 | 1 | Gram integer width a, 1 through 72 |
| 8 | 1 | Target integer width b, 1 through 37 |
| 9 | 1225a | Upper triangle of ZᵀZ by increasing row, then increasing column, including the diagonal |
| 9 + 1225a | 490b | All entries of ZᵀY, row-major, including class counts scaled by 2^s |

Each integer block uses its own smallest common signed two’s-complement byte width. Total bytes equal 9 + 1225a + 490b. The header and integer lengths determine the entire body. A typical eight-row example with a=7 and b=4 occupies 10,544 bytes. The profile permits up to 106,339 bytes. Widths depend on actual values. This is a full target matrix with a distinct format and rounding rule. The original dense and compressed floating-point records require separate decoders and version identifiers.

`layout` checks body length, widths, numeric bounds and simple sum identities. The format contains no slot ID, basis ID, assignment, provenance, rights, confidentiality mechanism or signatures. Bind these in an approved envelope where applicable. Moment sums can reveal information about small classes. Use only where sharing those sums is authorized. Include all required envelopes, validation, delivery and retries in any real communication budget.

## One final rounding

Every lifted feature has magnitude below 2^277. With fewer than 2^16 rows the Gram magnitude is below 2^570 and target magnitude below 2^293. This explains the signed width bounds. CPython converts each integer once to binary64 with nearest-even rounding. Scaling by 2^(−2s) or 2^(−s) using ldexp remains exact. All nonzero results are in the binary64 normal range, with magnitudes at least 2^(−298). The outputs are a symmetric 49 by 49 Gram and a 49 by 10 target matrix.

Round the complete pooled body once. Adding rounded per-slot matrices changes that rule. Conventional floating products, local reductions and reconstruction of an omitted class can differ at the last bits. Such differences can change a serialized readout. For a squared-target update with unit penalty, a caller may solve (Gram + I) W = RHS + W_parent. This module ends before the solve. Matching future artifact bytes also requires the same prior, solver, arithmetic profile and final serialization. No agreement across numerical libraries, devices or future inputs is established by these tests.
