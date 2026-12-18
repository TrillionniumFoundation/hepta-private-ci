# Conditional first-hit learning: independent design review

Reviewed files: `learning_data.py`, `learn.py`, and `protocol.json` under
`research/hcsn_moving_boundary_20261218`. Repository files were only read.

## Result

The experiment is a valid, narrowly scoped test of differentiating a deterministic
polygonal-boundary first-passage risk layer and fitting its three shared boundary
coefficients from conditional binary observations. It is not a complete spiking
network, a learned multimodal encoder, or a test that weight editing replaces
backpropagation. Its generating family and fitted family intentionally match.

## Label generation and isolation

For consecutive positive endpoint distances `x,y`, the conditional Brownian
bridge survival probability is `1-exp(-2*x*y/(sigma^2*dt))`. Conditional on all
knots, the separate bridges are independent, so multiplying these terms gives
continuous-monitoring survival. If any endpoint is nonpositive, setting its
positive part to zero forces the survival product to zero, as required. One
independent uniform draw per trajectory then gives a Bernoulli realization of
the continuous-time hit event. This avoids the discrete-endpoint crossing bias.

The model boundary is exactly the polygon joining the knots. The sinusoidal and
quadratic basis functions specify knot values; the between-knot path is linear.
The independent Gaussian increments have the correct drift, variance, and
absolute initial state. No generated future stochastic knot or latent trajectory
is passed into fitting. A deterministic forecast of future boundary knots from
current covariates is part of the model specification, not an observed future
outcome.

`SeedSequence.spawn(5)` separates train, validation and test covariates, and the
two observed-label streams. The revised `fit_cfg` whitelist excludes generating
coefficients and all test-specific configuration. The deployed parameters are
selected using validation cross entropy alone; held-out expected cross entropy
and risk RMSE use a separate, higher-resolution reference calculation.

## Independent numerical checks

`learning_bridge_independent_review.json` contains six cases, each with 524,288
independent trajectories. Three one-interval affine cases were checked against a
separately written closed-form hitting formula, and three eight-interval cases
against 384-node scalar quadrature. The largest difference was 1.63123 binomial
standard errors. These are stochastic consistency checks, not deterministic
error bounds.

`learning_rank_refinement_review.json` uses 16 fresh covariate pairs. At zero
initial coefficients the 16-by-3 risk Jacobian has singular values
`[3.95118, 3.17934, 1.07315]`; at the generating coefficients they are
`[3.94203, 3.25599, 1.09979]`. Thus these two finite designs have full column rank
and establish local identifiability there. They do not prove global uniqueness.
For these points, 96-to-384 node value differences are at most `4.92e-14` and
gradient differences at most `1.22e-13`. Source hashes are recorded in the JSON
files; the core numerical implementation was subsequently being repaired for
extreme small-diffusion cases, so these checks do not replace final qualification
of the frozen repaired implementation.

## Interpretation and comparison requirements

- `endpoint_chord` has one identifiable coefficient because the other basis
  functions vanish at both endpoints. The latest code correctly allocates only
  that one parameter. It is a structural ablation, not an equal-capacity baseline.
- The full layer uses three coefficients and known drift, diffusion, initial
  distance, horizon and basis. The generic logistic baseline uses four features.
  Better error for the full layer would demonstrate the usefulness of the supplied
  structural prior on this task, not broad superiority over generic models.
- All models receive the same observation panels, and selection uses the same
  validation criterion. Fixed Adam learning rate and 160 updates are a specified
  optimization budget, not a demonstration of each model's optimum runtime or
  best achievable performance. Report any unconverged baseline as such.
- Generated-data preparation, reference evaluation, initialization/warm-up,
  fitting and inference costs must be retained. Test-risk quadrature costs are
  part of experiment validation, not deployment cost or learner training cost.
- The original public protocol must remain frozen. Any additional optimizer or
  out-of-family diagnostic should be separately labeled and should preserve the
  original results, including failures.
- The revised start-of-run source hashes and end-of-run equality check are useful.
  Freeze all imported source before launching; do not change a module after it
  has been imported but before start hashes are captured. Persist per-model
  results and explicit exceptions so a later failure cannot erase earlier work.

## Remaining acceptance check

After the separately owned numerical repair is complete, run the frozen protocol,
retain every seed/comparator outcome, inspect validation trajectories and the
held-out 96-to-384 refinement diagnostics, and qualify conclusions by this
three-parameter exogenous-boundary setting. No issue in the inspected data
generator or latest fit-data separation prevents that experiment from proceeding.
