# What budget is required to honor the stated promises?

For coalition S let v(S) be the value of a deployment where only
S may publish. All players remain buyers and recipients. Let
V=v(N) be the value with all publishers active. The actual audit
cost is F. Both V and v(S) already include incremental price traffic
and tool charges. F is a platform cost for the observed deployment,
not an offer made to any deviating coalition. A score unit is .0001.

## Nonnegative transfers

A budget V−F+s with supplement s can always be distributed to eight
players with no negative payment if and only if it is nonnegative.
Requiring sole-publication guarantees also needs at least

    L = sum_i max(0, v({i})).

Both inequalities are sufficient because any leftover can be given
to one or more players. A separate rule retaining every positive
Shapley claim φ_i while clipping losses needs sum_i max(0,φ_i).
When signed allocations sum to V, clipping without reallocating
requires F plus all clipped losses in outside support. It need
not respect even the singleton guarantees.

## All publisher subsets

With nonnegative x_i and nonempty S write x(S)=sum_{i in S} x_i.
The minimum total guarantee is the linear program

    P = min sum_i x_i,   x_i ≥ 0,   x(S) ≥ v(S) for all S.

These constraints imply x(S) ≥ max_{T contained in S} v(T),
as x(S) ≥ x(T). Empty publication has value zero. Conversely
that stronger-looking form includes T=S. Thus letting a coalition
mute any of its own members does not change the individual game.
For any feasible vector with cost P, any larger budget can be
distributed by adding the surplus. The exact smallest outside
supplement is max(0, P−V+F).

A lower certificate is a nonnegative y_S satisfying

    sum_{S containing i} y_S ≤ 1  for each i.

For every feasible x,

    sum_S y_S v(S) ≤ sum_S y_S x(S) ≤ sum_i x_i.

The supplied witnesses use a single positive denominator D.
An independent integer checker verifies all 255 inequalities,
eight load limits, nonnegativity, integer keys and equality of
objectives after multiplication by D. Equality proves optimality
with no tolerance and no dependence on strong duality at check
time. A solver proposes the vectors. A failed reconstruction is
an error, never a rounded result. A basic solution has denominator
at most 4096 here because a nonsingular basis of the eight-variable
constraint system has binary entries (up to changes of sign) and
Hadamard bounds its determinant by (sqrt(8))^8. The same argument
holds for the dual with eight load constraints and slack columns.

## Disjoint guarantees and overlapping purchases

For a set U let p be its first member. A disjoint family either
omits p or contains one set T within U that includes p. Maximizing
between the omission and v(T)+best(U minus T) over such T yields
the maximum disjoint demand by induction from zero at the empty set.
Taking y=1 on this family is a lower certificate. Fractional claims
can be stronger. On three publishers, give every pair and the
triple value 1 and each singleton 0. Disjoint claims total at most
one. Asking 1/2 per pair gives a lower bound 3/2, attained by 1/2
for each publisher.

Disjoint publisher groups need not supply distinct purchases. If
either of two publishers can supply the same single hit worth 1
and the joint value remains 1, each can promise a sole-publication
value of 1 only in a different world. A contract that promises both
requires 2, even though a buyer can fund only 1. Counting those
guarantees together does not make the two purchases simultaneously
available. No payment is executed.

## Reassignment sensitivity

For the sixteen repeated placements compare three distinct
commitments. First, each has its own budget and no transfer of
surplus. Second, a single illustrative contract gives a fixed
subset S the sum of its sixteen v(S). Third, allow that same
subset to choose an active subcoalition afresh in each deployment,
with demand sum_t max_{T contained in S} v_t(T).
The second requirement is no more expensive than the third.
Summing sixteen individually feasible vectors covers the third,
so its minimum cannot exceed the sum of sixteen separate minima.
Actual platform fees are summed consistently. The same underlying
buyer may reappear across placements. The pooled contract is a
mathematical stress test, not an assertion of sixteen real sales.
