# A finite certificate for all nonnegative initial costs

## Contract

Let a finite directed acyclic decision graph have normalized transition
probabilities, nonnegative fixed edge fees, terminal reward R in {-1,0,1}, and
a deterministic policy whose action at a complete graph state does not depend
on the additional initial-cost argument c. The state itself may contain the
native paid charges and complete causal history; neither is discarded.
Utility is U(R,C)=max(-1,R-C), with unit discount and no additional reward term.
The reference-law uncertainty may couple probabilities across the graph. We
only need a sound set of possible probabilities and fixed fee words.

For each terminal trajectory tau from state s, let F_tau >= 0 be its future
fees, r_tau its realized terminal reward and p_tau its probability. Then

    V_pi(s,c) = -1 + sum_tau p_tau [r_tau+1-F_tau-c]_+.

This follows from max(-1,r-F-c)=-1+[r+1-F-c]_+ and sum p_tau=1.
For reward minus one, the hinge vanishes on c>=0. For STOP the initial kink is
one; for a successful label it is two. Every future fee shifts a kink left.
Consequently V_pi(s,c) is continuous and affine between its finitely many
nonnegative kinks, and is exactly minus one for c>=2. These statements hold
for every fixed admissible assignment of probabilities; kink positions do not
depend on that assignment.

## Common knots for two policies

Starting at every state, form each policy's knot set backward. Include zero
and two. A STOP state also includes one. At a continuation, include each
nonnegative child knot minus the edge fee. Intersect the result with [0,2].
This recursion may retain redundant knots, which is harmless. Union the two
policy sets. For any successive common knots a<b and any fixed admissible
environment theta, the difference D_theta(c)=V_new(s,c)-V_old(s,c) satisfies

    D_theta(c) = ((b-c)D_theta(a)+(c-a)D_theta(b))/(b-a).

If verified bounds L(a)<=D_theta(a) and L(b)<=D_theta(b) are nonnegative for
every theta, the interpolation is nonnegative throughout the segment. Thus
nonnegative lower bounds at all common knots suffice for all c>=0. This is
not a claim that interval endpoint minima themselves interpolate exactly;
the proof interpolates each fixed environment before taking a lower bound.
Dependencies and probability uncertainty therefore do not invalidate it.

A strictly negative *upper* difference bound at any knot is a counterexample
for every environment admitted by that enclosure. A negative lower bound with
nonnegative upper bound is unresolved, not a proven harmful edit. A sound
certificate can be conservative because probability dependencies may have
been relaxed.

## Native fee representation

The implementation uses cost units 2^-32 and exact integer knots. Every native
edge fee is independently decoded from its finite F64 bits and rounded to Q32
with ties to even, as in the original finite-cost contract. Recursive knot
subtraction and comparisons are exact integers. Quantifying over real c is
equivalent to interpolation in these units; no sample grid approximates a
continuous interval. The theorem describes this declared Q32 fee law, not a
claim that the rounded fee equals the original real-world economic cost.

## Coupled endpoint evaluation

At a knot, compute exact rational probability-box/simplex bounds on each
policy value. When actions coincide, recurse on the shared conditional
difference; when both actions terminate, share the same posterior symbol.
Intersect this coupled enclosure with candidate minus baseline value bounds.
This preserves exact cancellation for identical policies and fixed suffixes.
Different continuation actions use the independently sound value difference.
Every child interval and each simplex extremum is enclosed; normalized
nonnegative probabilities preserve the induction.

## Terminal direction as a special case

Writing k(c)=[2-c]_+, the expected CALL and PUT utilities are
-1+p*k(c) and -1+(1-p)*k(c). Their difference is k(c)*(2p-1).
A terminal-label swap toward the independently certified posterior sign is
therefore noninferior for every c>=0. If termination decisions and all prior
continuations are preserved, backward expectation proves the same property
at all ancestors. This does not certify changing continuation decisions,
using an inaccurate posterior, or changing a physical reset law.

## Scope

This proves a conditional cost dimension statement for fixed policies and a
specified finite environment. It does not prove external market validity,
generalization to new schedules, optimal weight displacement, general NDU
with multiple path rewards/discounts, or a gradient-free universal optimizer.
The original finite-context and the stronger all-real-cost contracts are
reported separately.
