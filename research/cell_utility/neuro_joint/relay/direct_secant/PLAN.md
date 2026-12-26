# Recovering local curvature from already charged messages

Use all 24 training arms, each of the eight root assignments and the
full tight application-byte budgets of [direct_roots](../direct_roots/README.md).
No extra frames, raw row exchange or new labels. Keep its 8-bit
initialization, proposals, step and exact integer loss acceptance.
Run on the original arbitrary-integer path. Freeze code before fitting
and all model identities before scoring the same exposed public targets.
Use equal task weights for Brier and strict greater than .5 for actions.

## Available observations

The initial transfers contain each remote owner's count, local model
and Gram diagonal. At each iteration the owner sends a quantized
residual half-gradient without ridge. Its local initial model used
exactly these training rows, including the intercept and local ridge
penalty 4 times the row fraction. In ideal arithmetic, writing G for
the local unregularized Gram matrix, b for its ridge solution, x for
the current model, and g for the residual half-gradient gives

    G (x - b) = g + lambda b.

For each remote owner use only the received versions to form s and
y for the left displacement and right side. For positive s dot y take
w = y / sqrt(s dot y), clipping the magnitude of each entry to the
square root of the received diagonal entry. Use zero otherwise. This
is a curvature estimate, with no assertion that quantized secants hold
exactly. Replace half that owner's diagonal contribution by half of
w w' plus a diagonal remainder preserving the same marginal. The
other half keeps the previous root-scaled full correlation. Keep 4I.
Rebuild from the current messages each round. Prove the spectral
floor and measure the recovered and clipped directions separately.

## Comparisons and accounting

Primary is this secant update. Repeat the original diagonal and full
half-weight correlation controls with exact trajectory and model checks.
Add a control applying independently seeded random sign flips to w
after clipping, preserving each entry's magnitude and all costs. Include
an unregularized ablation dropping lambda times b from y. Report each
training gap, time and independent audit, every prior cap and frame
bill, the incidence of nonpositive curvature and clipping, minimum
eigenvalues and extra root state. Outside training measure the normal
equation residual, actual model and gradient quantization errors, the
resulting secant discrepancy and its decomposition on exactly the same
rows. Report joint improvements, absolute distance from central Brier
at most .001, action changes and worst roots, with all arms and the
six mixed main arms separated. Reusing targets only tests mechanisms.
