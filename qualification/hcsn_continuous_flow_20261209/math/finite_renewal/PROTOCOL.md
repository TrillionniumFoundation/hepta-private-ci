# Fixed-boundary regenerative flow in the time domain — v1

Declared before execution on 2026-12-09 (America/New_York).

## Concrete question

The audited moving-boundary implementation carries a full birth history. An
older semigroup branch already contains the finite-generation formula and a
Torch implementation for a fixed half-line with constant Brownian generator;
its refractory delay is a fixed Python real, not a trainable tensor. This study
independently reproduces that existing law, adds explicit rate/count derivatives
including continuous refractory delay, and compares with a full differentiated
birth-history recursion. The finite-sum identity and its reduced dependence on
time-grid history are existing work, not a new discovery. This is a distinct
restricted model, not the moving finite corridor, HX equity, or a trained encoder.

## Fixed model and comparisons

Distance to the lower absorbing boundary starts at x0 > 0 and evolves as
dx = mu dt + sigma dW. After each lower hit there is a deterministic refractory
time tau > 0 followed by reset to distance a > 0. There is no upper wall. The
same mu and sigma apply to every active episode; no reward is asserted. Output
is instantaneous expected event density and cumulative expected event count.

Four cases (mu, sigma, x0, a, tau, horizon):

1. (-0.2, 0.6, 0.3, 0.55, 0.2037, 2.4)
2. (0, 0.6, 0.3, 0.55, 0.2, 2.4)
3. (0.2, 0.6, 0.3, 0.55, 0.2037, 2.4)
4. (-0.1, 0.8, 0.4, 0.35, 0.0113, 1.2)

High-precision checks use exact binary64 inputs converted with mp.mpf(float),
80 decimal digits, and independent mpmath.diff of Gaussian reflection formulas.
For each case use times [0.01, 0.13, tau, tau+1e-12, 0.51, 1.2, horizon].
Keep duplicate times as separate predeclared observations. Check both outputs
and all five derivatives (mu, sigma, x0, a, tau). Report normalized and relative
errors, including near-zero values; gate normalized value and derivative errors
at 1e-9 and 1e-8 respectively. At generation onset, the newly available positive
gap term and all its parameter derivatives vanish, so no indicator derivative
is inserted. No clipping of values or derivatives is allowed.

Independently solve the first three cases with the full causal renewal equation
on step sizes [.02, .01, .005]. Differentiate its entire birth-history recursion
with respect to tau; include a negative control omitting propagation through
earlier births. Compare flow at grid points to the time-domain sum, and compare
integrated count and tau tangent by trapezoidal integration to the exact count.
Report every grid; only the finest-grid flow normalized error < 1e-6 and count
absolute error < 1e-4 are numerical qualification gates. Derivative convergence
is reported without a retrospectively chosen tolerance. Analytic tau gradients
are already separately checked against the high-precision oracle.

## Measured compute scope

At initial drafting the H remote runtime tunnel was unavailable; subsequent
reconciliation is managed separately from this reference. This is a lightweight
mathematical qualification on the current Linux research workspace, not Mac Codex
and not a substitute for the in-flight Colab/ROG jobs. Record Python, NumPy,
SciPy, host platform, wall and process CPU time. Run five consecutive repeats of
case 1 at 481 fixed output times for explicit generation sum and the same
481-point causal renewal grid, in alternating AB/BA order. Report all times,
median and range; do not discard warmups or choose fastest repeats. No GPU,
real task quality, energy or whole-network training claim follows from this
kernel measurement. Include all source and result hashes.

## Mathematical scope

The finite sum has at most floor(T/tau)+1 terms per output time. Its cost depends
on the number of possible generations; it is not uniformly constant as tau
approaches zero. Arbitrary moving boundaries, changed drift after reset, upper
escape and population feedback do not retain this additive first-passage law.
The proof and implementation must make those restrictions explicit.
At fixed physical T and tau its cost is linear in the requested sample count;
at fixed time step with T growing with sequence length it can again be quadratic.
