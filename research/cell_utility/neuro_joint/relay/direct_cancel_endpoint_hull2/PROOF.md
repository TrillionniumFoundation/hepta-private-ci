# A finite certificate for a continuum of fixed mixtures

Index the endpoints by ring, dense, ring plus synchronized
increments and dense plus synchronized increments. They share
the same pilot reads, local state and post-prediction feedback.
A change in the mixture cannot change that feedback in this
simulator. In scenario s let E_j be the concatenation of the
three-class probability errors at endpoint j over all tasks.
Let G_s be their Gram matrix. For any nonnegative weights x
summing to one, the total Brier loss of the forecast mixture
is exactly xᵀG_s x. This identity requires mixing probabilities
before scoring. Randomly selecting endpoints instead incurs
the weighted average of their individual losses in expectation.

Set the candidate bill C_s(S) by its allowed support S. Install
ring for 368 bytes per panel, dense for 644 or both for 828.
If either synchronized endpoint can be used, add all incremental
traffic once, since the same external observations feed both
alternatives. A single endpoint pays for only its own prior
and any updates it actually requires. A baseline set J pays
according to its best pure choice on each scenario. Write

    b_s = min over j in J of (G_s[j,j] + price C_s({j}))
    A_s = G_s[S,S] + (price C_s(S) − b_s) 11ᵀ.

The signed advantage is −xᵀA_s x. The exact strict feasibility
region is a union over supports of intersections of simplex
constraints with xᵀA_s x < 0 in every required scenario.
Enumerating all 15 nonempty supports permits omitting a zero
weight edge and paying the lower bill. Undercharging a larger
allowed support for a missing prior is ruled out.

## Lower and upper witnesses

Any simplex x gives a lower bound min_s(−xᵀA_s x). For any
simplex z and any other choice x in the same support,

    (x−z)ᵀ A_s (x−z) = (x−z)ᵀ G_s[S,S] (x−z) ≥ 0.

Thus the gain at x is at most zᵀA_s z − 2xᵀA_s z. A weighted
average of these tangent bounds also bounds the minimum gain
from above. For any scenario weights λ summing to one with
no negative entries, the maximum over x of that average is

    max over j in S of Σ_s λ_s (zᵀA_s z − 2(A_s z)_j).

It suffices to use z equal to the lower witness. This bound
has no strong duality or convergence requirement. The maximum
of the separate support bounds encloses the global optimum.
One feasible positive minimum certifies strict dominance.
A nonpositive upper bound rules it out for these fixed mixtures.
A gap across zero is unresolved.

All Gram entries are accumulated as exact fractions. The public
audit gives integer floors of 10^15 G_s. Each entry is enclosed
between that integer and the next. Minimum baseline costs are
bounded by taking the minimum on each side. A common exact
baseline diagonal cancels when its endpoint provably wins,
including ties established by the enclosure. The verifier uses
the upper A entries for the candidate loss and the positive
quadratic part of the tangent, lower entries for its subtracted
part. Every multiplier is nonnegative. Witnesses are integers
summing to 10^12. Floor the final lower bound and ceil the
upper bound at 10^−15. All these operations are integer-only.
The floating point search can affect tightness, never validity.

## Why direction-level checks matter

Suppose on two tasks with the same realized class a forecast
has errors corresponding to probabilities of the right class
0.9 and 0.4 in a binary face. A second forecast gives 0.5 and
0.5. The first total loss is 0.74 against 1.0, but on the
second task alone its loss is 0.72 against 0.5. A hindsight
winner on a union can fail on a component. Likewise, a proof
about average gain cannot certify every receiver or prefix.
