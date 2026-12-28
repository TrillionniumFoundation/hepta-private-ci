# Recommended parameter-field entry point: graph_edit_v2

Use `graph_edit_v2.solve(shards, target, trust_radius=...)` for new construction.
`Shard`, `graph_metric`, `matrix` and `identity` retain the frozen v1 declarations.
The original `graph_edit.py` remains unchanged for provenance and reproduction.
Its trust-radius guarantee is withdrawn: retained counterexamples show an
accepted materialized edit above the radius and a nonzero quadratic underflowing
to zero. The new qualifier reproduces both failures before checking v2.

## Construction and final checks

The input is the same explicitly supplied block-metric quadratic problem:

`min 1/2 Σ delta_c.T M_c delta_c`, subject to `Σ A_c theta_c = b`.

The solver scales each original boundary row by the largest absolute coefficient
across owners. It uses `M_c = L_c L_c.T` and forms the whitened boundary
`B_c = A_c L_c^-T` with triangular solves. It scales each whitened row again,
so every coefficient entering the Schur sum has magnitude at most one.
Targets and prior residuals are rescaled with exact rational arithmetic before
conversion to the bounded FP64 solve. This avoids intermediate scale products
underflowing and removes the unit-scale floor in the old rank criterion.

Exactly zero boundary rows are handled explicitly. A nonzero target on such a
row is rejected even when its magnitude is subnormal. A compatible zero row
does not constrain the edit. Representable values specified by single-coordinate
equalities are materialized exactly **before** all final checks; conflicting
such anchors are rejected. No caller-side bias correction is needed.

Only the final binary64 array is tested for trust. Its actual difference from
the stored prior and the original metric entries are converted to `Fraction`.
The complete quadratic form is compared with `Fraction(trust_radius) ** 2`.
No intermediate floating norm or pre-materialization delta decides this gate.

The report contains the exact rational quadratic and radius squared, plus a
Decimal square-root display. A positive norm that cannot be represented as a
nonzero float has `metric_norm=None`; the decimal string and exact rational
remain available. A display zero is used only for an exactly zero quadratic.

Endpoint and stationarity checks also use the final materialized values.
Endpoint residuals are evaluated with exact arithmetic on the original stored
coefficients, then checked using the original row normalization. Stationarity
uses the original metrics and an exact rational representation of the scaled
dual, with a componentwise relative backward-error gate. These are numerical
KKT checks, not a statement that the stored weights solve arbitrary exact real
constraints without approximation.

## Numerical scope

The retained spectrum satisfies
`lambda > eps * max(active_rows, coordinates) * lambda_max` on the bounded,
row-scaled whitened Schur operator. `boundary_rank` is a numerical rank within
that profile. It is not an exact-rank proof. For discarded near-dependent
directions, small endpoint residuals do not imply a small parameter error from
the exact full-rank solution. The report does not claim that implication.

`boundary_outside_retained_numeric_range` distinguishes an unresolved or
incompatible numerical boundary from a mathematical impossibility proof.
`unsupported_scaled_rhs_range` rejects a nonzero exact rescaled residual that
overflows or underflows in the FP64 solve. These range rejections preserve the
finite execution profile; they do not claim universal scale support.

The accepted returned array satisfies the exact declared quadratic trust bound.
The endpoint and stationarity tolerances are separately declared in `PROFILE`.
For SPD metrics the quadratic is a squared metric norm. The inherited constructor
still requires exact symmetry, successful Cholesky and condition number at most
`1e10`; this is a numerical input qualification, not an arbitrary-matrix proof.

## Reproduction

From a checkout containing the frozen provider dependencies:

```bash
OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python3 -O \
  -m tools.hcsn.direct_programmed_stem_20261227.r2.parameter_field.qualify_graph_edit_v2 \
  --output /absolute/new/graph_qualification

OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python3 -O \
  -m tools.hcsn.direct_programmed_stem_20261227.r2.parameter_field.qualify_provider_edit_v2 \
  --output /absolute/new/provider_qualification
```

The graph qualifier retains the three original v1 counterexamples, 27 independent
Fraction KKT cases, 162 owner permutations, equivalent row scalings, zero and
redundant rows, extreme-metric positive controls, and actual typed-bank adoption.
The provider qualifier applies exactly the gated coefficient bytes with no
subsequent coefficient correction, records two real events, cold-restores the
model, publishes generations 1→2→3 and checks original-result readback.

This remains a CPU construction of known linear constraints and declared graph
geometry. It provides no inferred semantic target, model gradients, distributed
adoption protocol, caller authentication or new external action authority.
