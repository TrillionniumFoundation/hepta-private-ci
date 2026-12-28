# Exact affine renewal population operator

This module evaluates the cold-start renewal law for a constant relative drift,
positive diffusion, a fixed positive reset distance, and a continuous positive
refractory time. It provides count probabilities, mean count, instantaneous
intensity, variance, their analytic parameter derivatives, the active density,
and separately computed active/refractory probability masses.

The independent first-passage times combine through their Laplace transforms.
Consequently each output is a finite sum of first-passage closed forms; this
module uses no time or spatial grid for those outputs. The state density uses
a positive cohort identity that avoids subtracting nearly equal kernels.

Read [THEORY_ZH.md](THEORY_ZH.md), [STATE_THEORY_ZH.md](STATE_THEORY_ZH.md), and
[INDEPENDENT_COUNT_REVIEW_ZH.md](INDEPENDENT_COUNT_REVIEW_ZH.md) for the derivations
and independent static review. In particular, count observables have a genuine
continuous refractory-time derivative, while the density has a spatial cusp at
the reset point. Pointwise reset-location derivatives are not exposed.

## Frozen qualification

The first run must use the published source commit and an absent output
directory. From the repository root, run the module with `python -m
research.hcsn_continuation_20261218.affine_renewal.qualify`, supplying `--out` and
`--source-commit`. The runner creates its output directory exclusively and
records all source identities before and after execution.

`protocol_v1.json` specifies 60-digit value/derivative comparisons, independent
first-passage convolutions, two 200,000-sample renewal distributions, and a
rounded-delay negative control. `state_checks.py` fixes independent density
convolution and split mass-quadrature checks. Every required outcome is
retained. Five finite-grid comparisons are separately reported as diagnostics;
their failure cannot be hidden by a successful closed-form qualification.

`FROZEN_SOURCES.json` identifies the pre-execution files. Importing the package
does not launch an experiment. This source publication precedes the first
qualification; results will be added in a later commit.

The closed formulas apply to the stated homogeneous affine model. A changing
causal boundary needs the full streaming state and its delay history. This
module does not substitute an average drift for that missing history.
