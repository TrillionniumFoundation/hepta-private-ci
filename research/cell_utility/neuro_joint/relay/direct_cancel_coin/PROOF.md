# What one private random observation buys

Consider the same three status classes D,N,C and answer labels as
direct_cancel_guard. The pre-observation probability vector P is
supported on the initially feasible answers. There are k=2 or k=3
such labels and q is its referral probability. The complete assignment
of statuses to distinct keys is fixed before the random leg index is
drawn. Conditional on that assignment the index is uniform. No
independence among the actual leg statuses is needed for this expected
guarantee, but the assignment must not depend on the index. This is
a different objective from protection for every realized query.

With one key use the previous exact pathwise criterion. With m>1
make a single purchase, draw a uniform index and issue unit referral
probability if a departure is observed. Otherwise reduce referral
by delta in [0,q] and spread that mass equally over the other initially
feasible labels. Optionally on observing C, project the result onto the
remaining feasible answers. That projection uniformly helps or ties
all answers still possible on this branch by the previous simplex proof.

Set a=k/(k-1) and L_D=||P-e_D||², using D here for the referral
answer. For any true non-referral label the shift without projection
changes gross score by

    A(delta) = a delta (2q - delta).

For a missed departure the same change is

    M(delta) = -a delta (2(1-q) + delta).

If one or more legs depart, the chance of observing D is at least
1/m. Hitting gives L_D and a miss gives at least M(delta). Thus
the worst expected gross improvement is

    min(A(delta), B(delta)),
    B(delta) = [L_D + (m-1) M(delta)]/m.

Both terms are attained by possible assignments. All N realizes A.
One D and all others N realizes B. Neither construction needs a C
outcome, so projection following C leaves this bound exact within
the shift family. The guarantee after price p subtracts p. Skip if it
is nonpositive and retain P. The price does not change which shift
maximizes gross improvement. If the fitted probability assigns zero
mass to a legally possible answer, the same bound still applies.

## Discrete cost and continuous benchmark

A is nondecreasing and B is nonincreasing. Their intersection, if
inside the interval, satisfies a delta (2(m-1+q)-delta)=L_D.
Otherwise the right endpoint is optimal. For q=0 or q=1 a zero
guarantee is achievable and tight. On a grid of delta=q j/2^20 use
integer bisection to the two adjacent candidates and compare both
values as exact rationals. The two adversarial branches need not have
identical values at a discrete optimum. Their absolute derivatives
are bounded by 2a<=4. Relative to the continuous optimum, loss of the
certified value is at most 4/2^20, including the option to skip.
Grid comparisons use the smaller shift on ties.

## Tightness when only two answers are initially legal

For k=2, first fix a commitment to one read, with an arbitrary query
distribution independent of the hidden assignment. Compare the
all-N world and a uniform mixture of worlds with exactly one D and
all others N. In the latter mixture, the chance of hitting D is 1/m
regardless of index. Conditional on a miss, the distribution of the
algorithm's index and internal coins equals its distribution in the
all-N world. Replace its forecasts on an N answer by their mean.
Convexity of quadratic loss improves or preserves both expected scores.
Assigning any forecast mass outside the two legal labels cannot help
by the projection result. On D the best possible improvement is L_D.

Every remaining two-way mean forecast has referral probability
q-delta. A negative shift already loses on the all-N world, while
delta=0 attains a nonnegative bound before costs. Therefore the
best continuous shift above is an upper bound on worst expected
gross gain of any committed one-read policy. The uniform construction
attains it. This also covers choosing between that buy and retaining
P without any observation. It is not a theorem for arbitrary
three-label forecast changes, variable prices, a different abstention
forecast or an adversary allowed to respond to the sampled index.

## Failure of pathwise and visible-index interpretations

Take two legs, the two-answer prior (1/2,0,1/2), and price 1/50.
A positive shift sufficiently small yields strictly positive worst
expected net gain. For example, delta=1/10 gives A=0.18 and B=0.14.
A normal first leg and a departing second leg cause a gross loss of
0.22 when the first leg is queried. A deterministic visible choice
can always be assigned the nondeparting leg. Even a uniform private
query sometimes incurs the same loss. This is why evaluation first
commits a fixed-seed illustration, and only afterwards uses complete
read-only audit data to integrate every possible uniform index.
The seeded paths provide reproducibility, never a secrecy guarantee.
