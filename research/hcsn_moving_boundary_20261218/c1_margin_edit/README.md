# Fixed C1 margin inversion and protected head edits

This small NumPy prototype connects a known, fixed C1 stopping-risk curve to a
frozen-feature linear head. It reuses `SmoothRiskChannel` normalization across
all target roots and returns reviewable candidates without changing weights.

```python
curve = FixedPathMarginCurve(times, boundary, mu, sigma, discount=0.7)
root = curve.solve(0.5, margin_bounds=(0.0, 1.5))
if root["accepted"]:
    candidate = minimum_norm_edit(
        weights, feature, root["margin"], protected_rows=protected_rows
    )
    if candidate["accepted"]:
        actual_risk = curve.evaluate(feature @ candidate["proposed_weights"]).value
```

Acceptance of the root, linear constraints and final risk are separate checks.
The caller must keep boundary predictions, physical parameters, normalization
and input features frozen. If edited weights also change those quantities,
the one-dimensional inverse is no longer the same problem.

`THEORY_ZH.md` proves the strictly negative margin derivative using the existing
TP2 theorem, explains near-contact inverse conditioning, derives the protected
single-row update, and states consistency requirements for shared parameters.
SVD uses an explicit numerical rank threshold and actual edit/protection
residual checks. Inconsistent shared targets and update-budget failures remain
rejected candidates, not silently adopted least-squares approximations.

The fixed exact model maps positive margin onto risk `(0,1)`. The numerical
solver still needs finite validated margin bounds, positive q, supported
quadrature and sufficient normalization gap. Target 1 is non-unique after the
stopped extension; target 0 has no finite positive inverse. Near target 1,
small probability residuals do not imply comparably small margin uncertainty.

The formal protocol has nine curve/target edit closures, three independent
100-digit affine targets, a three-level contact-conditioning diagnostic and
consistent/inconsistent shared-feature checks. These are small module checks,
not new representation-learning data or a training-speed benchmark.

Publish source and protocol before running:

```sh
python -B research/hcsn_moving_boundary_20261218/c1_margin_edit/qualify.py \
  --source-commit PUBLISHED_FULL_COMMIT \
  --output research/hcsn_moving_boundary_20261218/c1_margin_edit/results/run_v1
```

Source hashes, construction costs, actual function calls, all candidates and
failures are retained. Shared environment timing is diagnostic only. The
method solves a known scalar curve and frozen linear constraints; it does not
supply missing hidden-state supervision or replace whole-network BP.
