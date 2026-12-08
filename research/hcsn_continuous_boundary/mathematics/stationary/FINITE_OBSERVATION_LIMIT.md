# What two analytic channels cannot close exactly

This result bounds an architectural claim, not the usefulness of the two
channels. Call and Risk can be smooth observations of a neuron while its
internal law retains more information. The current implementation takes
that route.

## 1. No finite set of fixed moments determines every future hitting flow

Fix a constant boundary, nonzero diffusion, and an interval of admissible
positive starting gaps. Let `f_1,...,f_m` be any fixed continuous observation
functions on that interval. They may include the analytic Call and Risk
fields, mean potential, or any other finite collection. A proposed reduced
initial state contains only

\[
 (\int f_1\,d\rho,\ldots,\int f_m\,d\rho).
\]

For Brownian motion with drift `-v<0` and variance rate `2D>0`, the Laplace
transform of the lower hitting time is

\[
 H_s(y)=e^{-\kappa_s y},\qquad
 \kappa_s=\frac{2s}{\sqrt{v^2+4Ds}+v},\quad s>0.
\]

The family `{H_s:s>0}` has infinite linear dimension: for any distinct
positive exponents, a finite exponential sum vanishing on an interval has
all coefficients zero. One proof differentiates through order `n-1` at
an interior point; the resulting Vandermonde determinant is nonzero.
Consequently some `H_s` is outside the finite span of `1,f_1,...,f_m`.

There exists a finite signed atomic measure `nu` such that

\[
 \int1\,d\nu=\int f_i\,d\nu=0\quad\hbox{for every }i,
 \qquad \int H_s\,d\nu\ne0.
\]

To see this without an infinite-dimensional representation theorem, take a
basis of the finite observation span and append `H_s`. Linear independence
of these functions implies a collection of evaluation points with a full-
rank evaluation matrix; otherwise all their evaluation vectors would lie
in a proper hyperplane, contradicting independence. A vector in the null
space of the observation rows, but not of the appended row, supplies the
atomic masses. At most `m+2` points suffice after redundant observations
are removed.

Since `nu` has zero total mass and is nonzero, its positive and negative
parts have the same positive mass. Normalize those parts to probabilities
`rho_+` and `rho_-`. They have exactly the same observations and different
first-hit Laplace transforms. Thus their future hitting-time laws differ.

With deterministic waiting time `tau` and fixed reset gap `g_a`, the whole-
life discounted event count is

\[
 N_s(\rho)=\frac{\int H_s\,d\rho}
 {1-e^{-s\tau}H_s(g_a)}.
\]

The positive denominator is independent of the initial law, so the same
counterexample persists through every future renewal.

It follows that an autonomous, uniquely solvable deterministic reduced
dynamics initialized only from those finite moments cannot reproduce every
future boundary flow for every initial law. Equal reduced initial states
would generate equal outputs, contrary to the construction. A feedback
family containing the fixed-boundary case inherits this obstruction.

This does not exclude an accurate approximate reduction on a restricted
family of states, a finite time/frequency band, or a task distribution. Such
a reduction must state its domain and quantify its errors. It also does
not prohibit a finite-difference discretization with finitely many law
coordinates; those coordinates approximate an infinite-dimensional state
as the grid is refined.

## 2. A pure refractory delay is not an exact finite ODE state

For arbitrary incoming event-rate signals `j`, the exact release rate is
`j(t-tau)`. Its linear transfer function is `exp(-s tau)`. A finite-
dimensional linear time-invariant ODE has a rational transfer function
`C(sI-A)^(-1)B+D`, which cannot equal this exponential on an open set.
Therefore a finite compartment ODE cannot realize every input's exact
positive deterministic delay.

The same obstruction applies to a differentiable nonlinear finite ODE
whose local linearization is supposed to implement that linear delay for
all sufficiently small perturbations. It does not apply to systems that
retain a delay history, an age density, or a discrete FIFO. The prototype
retains the complete FIFO and only caches two of its linear observations.
Those two caches are not a replacement for the delayed release state.

## Practical consequence

Analytic local fields remove an inner value-function solve and give useful
derivatives. They do not, by themselves, remove the law evolution, the
renewal history, or the statistical problem of discovering useful weights.
Any claimed training or memory advantage must count those remaining costs.
