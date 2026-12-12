# Differentiable recurrent reset operator: implementation protocol

This protocol precedes the operator qualification run. The new operator is
separate from the earlier eight-cell network and from `study.py` evidence.
It implements Proposition 1 of `DERIVATION.md` as a reusable, broadcasting
NumPy API with an analytic JVP/VJP, plus an optional CPU PyTorch autograd layer.
The PyTorch adapter is not a required dependency of the NumPy operator.

## Forward and derivative contract

Inputs are active state `y` and parameters `mu, sigma, r, kappa, c, cost, delay,
reset`. Outputs are endogenous boundary, continuation value, discounted first
hit risk, and discounted repeated-event count. All inputs broadcast. Returned
VJPs reduce gradients to each original input shape.

The dimensionless reset gap `z` solves the strictly increasing equation

`(1-s) z + s [z + expm1(-z)] = beta A`, where
`s=exp(-r delay)` and `A=(1-s)(reset-b0)+r cost/kappa`.

A bracketed forward solve selects the root. Its comparisons and iterations
are **not** differentiated. The derivative is the implicit-function derivative
with denominator `1-s exp(-z)`. The implementation retains a frozen forward
tape and propagates all parameter dependence through beta, b0, s, the root,
the boundary, and every channel. It also differentiates the active state.
The optional PyTorch adapter exposes these analytic first derivatives through
a custom autograd function. Higher-order autograd is explicitly unsupported.

The API rejects nonfinite parameters; nonpositive sigma, r, kappa or cost;
negative delay; absent admissible root; insufficient reset gap or renewal
denominator; and input states outside the active region. It never clips an
invalid state into the active region. Moving population mass across a changed
boundary remains the responsibility of the population-evolution caller.

Both public float32 and float64 interfaces use float64 internally for the root
and derivative calculation and return the requested dtype. The adapter is CPU
only. This is a numerical implementation choice, not a float32/GPU speed claim.

## Frozen checks

- Check the implicit equation, value matching, common generator equations,
  positivity of risk/count, and independent renewal values on a broadcast batch.
- Compare analytic JVP to centered full-input finite differences; compare every
  scalar component of the nine-input VJP to independent scalar-loss finite
  differences. Absolute/relative tolerances are `2e-7`/`2e-5`.
- Check the JVP/VJP adjoint identity to `2e-11` relative error and verify all
  returned gradient shapes. Mutating an input after forward must not change
  an already retained NumPy tape.
- Compare float32 outputs and gradients to the float64 evaluation of the same
  represented inputs within `3e-5`/`8e-5` relative plus `2e-6` absolute error.
- Exercise invalid domains and ambiguous two-risk inverse targets; require
  explicit exceptions, never silent projection or NaN output.
- Run a deterministic local parameter-identification smoke using analytic VJP
  and compare the known-margin two-risk direct inverse. Report wall time and
  residuals as local identification only; do not infer network-training speed.
  The smoke fits `mu` and `log(sigma)` to value/risk/repeat observations at four
  states with at most 12 damped Gauss-Newton updates (`1e-8` damping and at most
  12 step halvings). It starts at `(.15, 1.05)` and targets `(-.25, .65)`.
  The direct inverse uses two fixed-margin risk observations instead. These are
  different observation models; their wall times are not a fair speed benchmark.
- If PyTorch is importable, run its `gradcheck` in float64 for all nine inputs
  and a broadcast batch, and verify float32 gradients. Otherwise record the
  missing optional dependency; NumPy derivative checks still run.

The result file records source hashes, actual dtype/dependency versions,
separate NumPy and optional PyTorch gates, and the smoke's update count.
