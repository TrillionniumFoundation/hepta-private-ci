# Feature changes in mergeable readout objectives

`summary_transport.py` extends the existing `mergeable_readout.Summary` without
changing its shape or observation-identity contract. It retains the complete
finite-panel quadratic when feature coordinates change, and reports the error
budget when only an approximate feature relation is available.

## Exact transformation

Let the existing summary satisfy, for every coefficient matrix B,

    ||H B - D||_F² = ||R B - G||_F² + e.

If the same original observation rows satisfy H_new = H T, compute a thin QR
factorization R T = Q S and return

    R_new = S
    G_new = Q.T G
    e_new = e + ||G - Q G_new||_F².

Orthogonality shows that this represents the new objective for every B_new.
T may expand, reduce, or annihilate feature dimensions. Expansion pads the
compressed factors with zero rows to retain the existing Summary ABI; original
row IDs remain unchanged. The operation does not add observations.

Transporting disjoint shards and then merging represents the same objective
as merging first and transporting once. Floating QR factors may differ by
rounding or sign; bitwise identity is not required by this algebraic statement.

```python
from tools.parameter_field.summary_transport import transport, ridge_recover

new, relation = transport(old, T,
    source_coordinate_id=expected_old_coordinate,
    target_coordinate_id=new_coordinate)
field, solve = ridge_recover(new, ridge=0.25, prior=centered_prior)
```

`field` and `prior` have shape `(outputs, features)` and use the centered output
gauge. Coordinate identities must bind model, feature definition, target
definition, vocabulary order and reset convention. The caller must establish
the actual relation H_new=H T; an identity string cannot prove it.

## Nonlinear drift and missing information

For H_new=H T+U V.T, the old summary generally lacks H.T U, U.T U and U.T D.
`augmented_leaf` takes original joint rows `[H,U]` and targets. Then
`transport_augmented` applies the single map `[T; V.T]`.

Obtaining U and the cross-statistics has a cost. An old H-only summary cannot
recover the discarded direction of the target residual. A low-rank weight
change also need not produce a low-rank change after ReLU, GELU or recurrent
state evolution.

If exactly a known subset of feature columns changes, a narrower joint basis
can concatenate old unchanged columns and actual new changed columns. A column
permutation reconstructs the new feature order without subtracting and then
adding floating values. Those new columns and their joint targets must still
be available at the data owner.

## Approximation and solving

For H_true=H_approx+E, an externally established full-panel bound ||E||_2<=eps,
and F(B)=0.5||H B-D||_F²+0.5 lambda ||B-B0||_F², define

    zeta = ||R.T(R B-G) + lambda(B-B0)||_F
    rnorm = sqrt(||R B-G||_F² + e)
    g = zeta + eps*rnorm + (||R||_2*eps + eps²)*||B||_F.

In exact arithmetic, strong convexity gives solution displacement <=g/lambda
and objective gap <=g²/(2 lambda). `perturbation_bound` includes the orthogonal
target residual e and the actual solver residual. A few probe rows do not
establish eps for unseen rows. NumPy bounds are numerical diagnostics, not
outward-rounded interval enclosures.

`ridge_recover` solves a stacked least-squares system with column equilibration.
It checks finite intermediate values and rejects loss of numerical rank after
equilibration. Positive mathematical ridge alone does not ensure that all
directions can be resolved in float64. Stationarity is returned for inspection.

The penalty is isotropic in the **current named feature coordinates**. Under a
nonorthogonal coordinate transformation, preserving an old metric M requires
the new metric T.T M T; simply retaining lambda I changes the optimization
problem. This API does not claim arbitrary metric or optimizer-state transport.
The separate [affine metric API](METRIC_TRANSPORT_ZH.md) transports the complete
quadratic penalty, including its right-hand side and constant residual; it can
be composed with this module's data-summary transport.

## Validation and execution scope

Run the focused suite with:

```bash
python -m unittest tools.parameter_field.test_mergeable_readout \
    tools.parameter_field.test_summary_transport -v
```

The 10 existing tests and 12 added tests cover rectangular/rank-deficient maps,
residual retention, merge commutation, cross-target information loss, nonlinear
rank growth, error bounds, stale/duplicate identity rejection, column-scale
imbalance and the original integer identity domain. Independent review also
checks a 1e20 scale disparity and the actual saved panel's raw solve rank.

The row-identity validator retains all original checks while avoiding repeated
NumPy integer-limit construction per row. A profile identified this validation
work as the dominant cost in a warm 16,384-row transport. Identity processing
remains O(number of original rows); it is included in reported timings.

This module returns research candidates. Full model replay, task quality,
network costs, independent operators, candidate adoption and rollback require
their own measured execution. It does not modify a resident checkpoint.
