# Nearest-grid likelihood coverage

## Exact measure

The sign Z is initially uniform. A fixed hypothesis has reliability
`p=(17+2*j)/32` and sign-flip probability `h=i/16`, j,i=0,...,7. The first
observation has no preceding transition. Stored prior mass is 7 per sign at
h=0 and 1 per sign elsewhere; total mass is `8*(2*7+7*2)=224`.
Consequently each static hypothesis has mass 1/16 and each dynamic hypothesis
mass 1/112. Both structural families have total mass 1/2.

The observed distribution is `P_G(x)=sum_(j,i) pi_(j,i)*P_(p_j,h_i)(x)`.
Conditional values are exactly representable F32 dyadics; inference uses a
globally normalized F64 log posterior. Per-child normalization to mass one
would change the model. The following mathematics is exact-real; numerical
execution has separate error obligations. A mechanical test independently
sums 1,024 hidden paths for a four-observation example with rational arithmetic.

## Sequencewise bound, including the static boundary

Compare with a homogeneous binary HMM theta=(p,h), p in [1/2,1], h in [0,1/2],
with the same uniform initial sign. Choose nearest reliability q from the
fixed midpoint grid. If h=0, choose r=0. If h>0, choose nearest **positive**
grid hazard r from {1/16,...,7/16}. This is a theorem comparison, not an input
to the candidate.

Define `R_p=max(p/q,(1-p)/(1-q))`. For h>0 define
`R_h=max(h/r,(1-h)/(1-r))`. For h=r=0 define R_h=1: true paths have no flips
and the transition probabilities agree exactly. No undefined 0/0 ratio is
used. Choosing r=0 for a positive true hazard would erase positive-probability
true paths and invalidate a finite bound.

For every hidden path in the true support,

\[
P_\theta(x,z)\le R_p^T R_h^{T-1}P_{q,r}(x,z).
\]

This bounds each emission and transition ratio; the initial ratio is one.
Summing over hidden paths and using `P_G(x)>=pi_(q,r)*P_(q,r)(x)` gives

\[
L_G(x)-L_\theta(x)
\le \log(1/\pi_{q,r})+T\log R_p+(T-1)\log R_h.
\]

The prior penalty is log(16) for a static component and log(112) for a dynamic
one. No component is selected or fitted by this inequality; the candidate
retains the entire mixture.

## Expected risk

For Bernoulli relative entropy d, the joint chain rule and marginalization give

\[
\mathbb E_\theta[L_G-L_\theta]
\le \log(1/\pi_{q,r})+T d(p\Vert q)+(T-1)d(h\Vert r).
\]

At h=r=0 the transition term is exactly zero. Otherwise r is positive and
below one, so it is finite. This expectation is under the declared homogeneous
generative model, not arbitrary terminal labels.

The midpoint grid has `|p-q|<=1/32` on [1/2,1]. Positive hazard selection has
`|h-r|<=1/16` on (0,1/2], with `<=1/32` on [1/32,15/32]. Static hazard has
zero mismatch. Using `d(a||b)<=(a-b)^2/[b*(1-b)]` yields loose generic bounds
`d(p||q)<=1/31`, `d(h||r)<=1/15`, and `d(h||r)<=1/60` on the stated interior
hazard interval. These expose the edge cost, not a claimed small task error.
Exact componentwise relative entropy is generally more informative.

For changing parameters, replace homogeneous terms by the corresponding sum
of per-time mismatches to a supported fixed comparison component. Forced flips
cannot be covered by the static atom. No regime boundary or true p/h is an
actor input. This candidate has no hypothesis redraw.

## Remaining semantic mismatch

Observed-data likelihood targets X_(t+1), while terminal decisions target Z_t.
A bound on one does not establish noninferiority on the other. More hypotheses
add coverage and prior cost; static mass can delay dynamic inference. Neither
superiority over the original bank nor HCSN-fast retention follows from this
theorem. Finite-history ambiguity is documented in
`research/terminal_mechanism_review_20261231/MECHANISM.md`.

This candidate changes its predictor, so it does not preserve the old bank's
loss exactly. A separate unchanged prediction port would do that; an optional
equal-prior predictor mixture would instead give additive log(2) loss overhead.
Neither is silently part of this candidate. The architecture was designed
after a rejected panel; only fresh frozen confirmation can supply new task
evidence. The candidate source and prior must remain unchanged during it.
