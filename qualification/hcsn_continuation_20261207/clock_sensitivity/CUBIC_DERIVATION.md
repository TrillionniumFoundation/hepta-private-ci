# Positive cubic propagation inside the midpoint clock method

This is a new development candidate, `cubic64`. The existing `taylor64`
candidate and its failed measured cost remain part of the record. No fresh
confirmation population has been generated; the method first uses the exact
cached training and validation inputs from the completed single-seed study.

For the active states and one absorbing event state, let `A` be the column
generator and `P = I + delta A`. The analytic exit-rate bound in
`CAYLEY_DERIVATION.md` covers every arm and every feedback drive in `[-30,30]`.
Choosing `n = ceil(duration * Lambda)` (with the same rounding margin) makes
`P` nonnegative and mass preserving. Actual rates are checked against the
global bound, and every fixed transition checks its diagonal. No clipping,
post-step normalization or undeclared rate cap is used.

The full propagation factor is

    T3(P) = (2 I + 3 P + P^3) / 6
          = I + delta A + delta^2 A^2 / 2 + delta^3 A^3 / 6.

Its coefficients are nonnegative and sum to one. Thus each substep preserves
nonnegativity and total active-plus-absorbed mass and is L1 nonexpansive in
ideal arithmetic. With `z = delta ||A||_1`, the fixed-generator local error
is bounded by `exp(z) z^4 / 24` times the input L1 mass. This bound can be
loose; it neither controls the learned readout directly nor removes floating
point error. The absorbing component is accumulated through the same factor:
`(3 e1 + e3) / 6`, where `ek` is cumulative event mass after `P^k`.

The half-time predictor retains `T2(P) = (I + P^2) / 2`, symmetric release,
and the same midpoint evaluation of the bounded feedback. Full propagation
uses T3 at that midpoint. The conditional full-system order remains **two**,
as in `MIDPOINT_DERIVATION.md`: the nonlinear midpoint and delay/release
composition limit the order. The fixed-generator cubic order does not imply
a third-order feedback/delay method. Smoothness within aligned input/release
intervals is required; asynchronous discontinuities are still an open case.

Work is recorded for each arm and mesh as

    half_substeps = ceil((h/2) Lambda)
    full_substeps = ceil(h Lambda)
    sparse_rhs_per_step = 2 half_substeps + 3 full_substeps.

At h=.025 the HCSN arm uses 5 applications; the quadratic-force arms use
16 (2 half substeps and 4 full substeps). The tanh arm has no CTMC stencil;
its two nonlinear state proposals per clock step are separately recorded.
Elapsed encoder time, including invariant checks, decides the cost gate.
Substep counts alone are not a substitute for actual paired measurements.

The existing nine arms, 32 head candidates per arm, per-view task-retention
gates, and comparison with the double-work legacy control are unchanged.
Development may reject this method before confirmation. Any eventual v2
confirmation will have a separate source/protocol seal and independent
population, with all development failures retained.
