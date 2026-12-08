# Independent review: complete positive-delay operator

**No blocking discrepancy identified** in the fixed-grid forward composition,
analytic JVP/VJP, declared 30-update synthetic objective, or the interpretation
of the retained results. This review read the implementation and original
receipts, independently derived the history adjoints, and recomputed arithmetic
from the saved trajectories. It did not run another forward solve, derivative
experiment, training run, or dataset lookup. Exact reviewed identities and the
arithmetic recount are in `INDEPENDENT_REVIEW.json`.

## History convention and causal path

At the old state time `t_n`, slot `j` represents `J(t_n-(j+1)dt)`;
therefore the last of K slots is the desired `J(t_n-Kdt)`. Inserting
`cache.flux_old = J(t_n)` into slot zero at the new state `t_(n+1)` preserves
this convention. Setting the inherited internal W to literal zero prevents an
instantaneous old-active-state path into the controller. Physical W enters only
as `forcing + W @ history_last`, while B retains the explicitly declared
instantaneous boundary input.

Consequently a perturbation of initial active mass with initial boundary and
past history fixed cannot affect the first K post-step boundaries. It reaches
the oldest history slot at state K, enters the controller update there, and
first changes boundary K+1. The recorded K=7 test is consistent with this
indexing. The perturbation changes the initial boundary flux without changing
the past history; the README correctly treats it as a derivative/interface test
on the numerical state space, not a classically compatible perturbation of the
continuum initial corner.

The stored history values are rates, not probability masses. The implicit
emission E and `dt*J_old` are generally different. Only E is inserted into
refractory mass, so the mass-conservation identity is not corrupted by treating
the separate delayed communication signal as another mass reservoir.

## Tangent and reverse map

For `u=f+W H_last`, direct differentiation gives
`du=df+dW H_last+W dH_last`; reverse differentiation gives
`barW=g H_last.T`, `barH_last += W.T g`, `barf=g`.
The hypothetical derivative of the inner core with respect to its zero W must
be discarded because that inner coefficient is a constant in the parameter
map. Replacing it with the physical W adjoint is exact differentiation of the
composition, not a detached feedback approximation.

The new history entry uses
`J_old=2 D M_first / ((L-b)^2 h^2)`.
Its tangent contains active mass, diffusion and boundary-coordinate paths;
the boundary term has positive sign because increasing b decreases L-b.
The code's reverse additions are therefore

```
barM_first += 2 D / ((L-b)^2 h^2) * barJ
barD       += 2 M_first / ((L-b)^2 h^2) * barJ
barq       += mobility * 4 D M_first / ((L-b)^3 h^2) * barJ
```

All three terms are present. The remaining shift has transpose
`barH_old[:,:-1] += barH_new[:,1:]`; the last-slot forcing term is added,
including the K=1 case where the shift is empty. Inherited derivatives of
moving geometry, implicit solve, reset, refractory release, D, tau, baseline,
B and forcing remain active. Parameter gradients sum over all steps.

The full-trajectory reverse loop adds local bars to each post-step state
before reversing that step. It includes history cotangents, not only final
population coordinates. The inherited reverse step copies its mutable
accumulators; it does not modify the supplied final/local bars. Physical and
internal parameters are copied into each cache. Old state arrays remain a
caller-owned tape contract and must not be mutated before reverse, as documented.

## Initialization, objective and retained optimization

The continuum piecewise-linear density is integrated into cell masses, and
the first-cell-below-reset requirement gives exact equality between its initial
flux and the numerical endpoint formula. Age mass `J*dt` and constant history
have the intended distinct units. This initializer is not the discrete
stationary law of the Gaussian regularized reset; the separate stationary
occupation-solve check correctly uses that numerical law. Initial state and
history remain fixed during the three-parameter fit. General derivatives with
respect to D are conditional on a supplied state, not derivatives through the
initial-law constructor.

For the stated mean-squared boundary loss, multiplying `2*b_error/size` by
the physical-boundary mobility is the required q adjoint. For the 0.1-weighted
emitted-rate loss, the emission adjoint is
`0.2*rate_error/(size*dt)`. Both factors are present. Only W00, W11 and B10
are extracted into the three trainable coordinates; the baseline is held fixed
for both teacher and learner. There is no unmentioned derivative of a
rebalanced baseline.

An arithmetic recount of all 31 retained points confirms the objective values
from their saved complete boundary/rate trajectories and each Adam transition
from the saved gradients. The endpoint is the predeclared update 30, not the
smaller loss at update 7. The final B10 is negative although the teacher's is
positive. The report correctly states trajectory fitting, and does not claim
parameter recovery or structural nonidentifiability from this observation.

## Refinement and interpretation limits

The 1/2/4 refinements multiply N, refractory bins, transmission slots and step
count while dividing dt. Physical refractory delay, transmission delay and
horizon remain fixed. Boundaries are sampled at matching coarse endpoints;
fine emitted masses are summed over each coarse bin before dividing by coarse
dt. The comparison therefore uses the same physical observables. Reduced
successive-grid discrepancies are descriptive numerical evidence; they are
not a bound against the exact continuum solution or a universal convergence
order.

The independent source-role checks match all three result receipts to the
reviewed source, protocol and untouched inherited core. The recorded finite
differences cover initial active/age/q/history, all D/tau/baseline/W/B entries,
forcing times, emissions and intermediate-state losses; their absolute errors
and two step sizes are retained. This reviewer did not rerun those experiments.

The positive-delay continuum existence result does not imply an unconditional
finite-step numerical guarantee, differentiability in integer delays, or a
zero-delay theorem. Neither the synthetic full-trajectory fit nor this review
provides a real classification result, training-time advantage, independent
holdout, edge-identification result, or large-model scaling evidence.
