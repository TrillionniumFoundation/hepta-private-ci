# Exact feature-statistics transport

This research implementation connects explicitly known affine feature maps to
federated linear-head fitting. It closes a numerical interface gap between
same-contract moment merging and the representation-transport derivation. It
does not infer a semantic map between unrelated encoders. The map declaration,
source identifiers and contract identifiers need their actual owners; these
strings do not authenticate data, permission or independence.

## Contract and representation

`FeatureContract` freezes encoder, feature schema, normalization, target units,
supervision objective, ordered action IDs, generation and feature width.
There are 1–64 non-bias features, 1–16 actions and at most 65,536 unique rows.
Input features and targets are Python integers in `[-8 Q, 8 Q]`, `Q = 2^24`.
The last feature is the exact bias `Q`. Statistics have factory-only construction,
immutable tuples and frozen fields; this is an API invariant, not a security
boundary against code executing inside the Python process.

For local row features `X` and target coordinates `Z = X T`, the lifted matrix
`T_int` stores Q24 coefficients and has final column `(0, ..., Q)`.
Adapters preserve the supervision objective, ordered actions, target units and
generation. Any change to encoder/schema/normalization is explicit. Arbitrary
sample-ID aliases are not detected as duplicated content.

Local integer moments are `G_int = X_int.T X_int` and `B_int = X_int.T Y_int`.
Transport computes exact Python-integer numerators:

\[
G_{num}=T_{int}^{T}G_{int}T_{int},\quad
B_{num}=T_{int}^{T}B_{int}.
\]

The physical denominators are **Q96 (`Q^4`) for Gram and Q72 (`Q^3`) for RHS**.
The distinct `hepta.cell-learning.rational-moments.v1` namespace cannot be
passed to the existing Rust V1 Q48 merger. Pooling requires exactly equal
canonical contracts and disjoint declared sample identities.
Pooling consumes sources incrementally and stops at the first type, contract,
duplicate or capacity violation without consuming the remaining iterator.

## The prior is part of the objective

`fit` accepts only the `squared-error` objective. Other objective identities can
be transported as data, but neither the ridge solver nor its error-bound API
accepts them. Raw Python and NumPy boolean entries are refused before numeric
type promotion, including booleans mixed with floats in input containers.
The solver applies one global positive-definite prior precision `Lambda` and natural
parameter `h = Lambda W0` after pooling. It solves
`(G + Lambda) W = B + h` by Cholesky and two triangular solves, refusing
nonfinite inputs, an excessive condition number or a large equation residual.
It does not invert the matrix and does not merge already regularized client
statistics. Coefficients are returned read-only; nothing is installed in a
running Cell.

For the coordinate restriction `W_local = T W_canonical`, `transport_prior`
computes `T.T Lambda T` and `T.T h`. Full column rank is checked with exact
rational elimination before numerical positive-definiteness checking.
A rectangular map restricts the local hypothesis class; it is not equivalent to
every local head. Rank loss is permitted for data projection with a separately
chosen canonical SPD prior, but cannot be relabelled an equivalent SPD prior.
Nonorthogonal maps generally cannot retain an unchanged isotropic prior.

## Quantization does not commute with moment transport

`transform_rows_q24` is a separate raw-row oracle: integer dot products,
truncation toward zero, then a range check without clipping. Equal source
moments do not determine rounded target moments. In one Q24 coordinate, rows
`[0,3,3]` and `[1,1,4]` have identical count, sum and squared sum. After a
one-half map and truncation, their squared sums are respectively 2 and 4.

Let `Z_q = Z + E`, with row error at most `epsilon = sqrt(d_target)/Q`;
the exact bias contributes zero error. Using valid maximum row norm bounds
`M_z` and `M_y`,

\[
E_G=n(2M_z\epsilon+\epsilon^2),\quad E_B=n\epsilon M_y,
\quad \|W_q-W\|_F\leq(E_B+E_G\|W\|_F)/\lambda.
\]

The last inequality assumes the actual common prior satisfies
`Lambda >= lambda I`. It follows by subtracting the two normal equations.
The implementation obtains conservative row bounds from admitted inputs and
the adapter. These are exact-real mathematical bounds evaluated in binary64;
they exclude floating-point solver and bound-evaluation roundoff.

## Reproduce

```bash
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 python3 -m unittest discover -s tools/cell_learning -p test_transport.py -v
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 python3 tools/cell_learning/qualify_transport.py --output /tmp/transport-qualification-new
```

The output directory must be new. Sixteen fixed seeds preserve every synthetic
input, adapter, prior, coefficients, discrepancy, bound and timing, plus source
hashes and a summary. A raw-row Fraction oracle checks exact moments; a separate
linear solve checks centralized fitting. This is a numerical qualification,
not a native HIA execution, an independent-user study, an LLM quality result or
a comparison showing faster complete training than backpropagation.
