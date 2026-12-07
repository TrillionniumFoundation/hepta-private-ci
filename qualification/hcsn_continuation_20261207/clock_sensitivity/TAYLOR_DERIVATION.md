# Positive polynomial propagation after the Cayley retention failure

The Cayley development candidate reduced HCSN mean validation NMSE by 17.6%
and used 0.971 times the recorded double-step control time. However, amplitude
MSE was 61–63% worse, and none of its 32 fitted candidates passed the per-view
retention requirement. It is rejected without spending confirmation data.
The earlier Poisson midpoint candidate retained useful task performance but
failed the cost requirement. Both complete failures remain retained.

## Convex polynomial action on a positive finite transition

For the active/event generator A, choose delta with `delta*Lambda <= 1`,
using the global feedback-range bound from `CAYLEY_DERIVATION.md`. Then
`P=I+delta*A` is nonnegative and column stochastic. Define

\[
T_2={I+P^2\over2},\qquad
T_4={9I+8P+6P^2+P^4\over24}.
\]

Both expressions have nonnegative weights summing to one. They preserve
positivity, event accounting and mass in ideal arithmetic and are L1
nonexpansive. Expansion gives respectively the order-2 and order-4 Taylor
polynomials of `exp(delta*A)`. The fixed-drive order-4 local truncation bound
is `exp(delta*||A||_1)*(delta*||A||_1)^5/120`; this conservative bound can be
very loose and does not by itself establish a useful output-error bound.

The half-time predictor uses T2 with a quarter of the oldest bin released
before and after it, retaining the earlier symmetric midpoint construction.
The full step uses T4 with half the oldest bin released before and after it.
Rates are recomputed at the predicted middle state. The full coupled delayed
method remains second order under the earlier regularity assumptions; it is
not a fourth-order nonlinear/delayed system method.

## Every arm's actual work is counted

Set `n_half=ceil(h*Lambda/2)` and `n_full=ceil(h*Lambda)`, with the same
conservative rounding margin and actual coefficient checks. The number of
sparse RHS applications per original internal step is
`2*n_half + 4*n_full`. At the coarsest mesh this is six for HCSN and twenty
for the quadratic arms, based on their observed frozen-table global bounds.
There are no tridiagonal solves. All arm/mesh counts are generated from the
bound and retained, never fixed to the HCSN count. No force or exit rate is
clipped. The tanh control retains the same exponential-midpoint update.

For fixed drive, a convex polynomial's drive perturbation bound follows by
telescoping its powers of P. The weighted mean power of both T2 and T4 is
one, so a substep has bound `delta*L_A`; composition has bound `h*L_A`.
This supports the same conditional midpoint feedback-gain analysis. Numerical
rounding and polynomial truncation remain separate from that ideal argument.

The cheap candidate is first tested on the existing development episodes and
then on the identical cached train/validation arrays for all nine arms. No
holdout or threshold is changed. If those checks justify confirmation, a new
protocol must freeze its source and include balanced paired execution order
and three repeated cost measurements for the primary candidate and its
double-step control. A 3% wall-time margin from one previous run is inadequate
evidence of reliable budget parity.
