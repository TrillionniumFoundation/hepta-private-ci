# Sharp dependence bounds and exact one-dimensional thresholds

Write V(Q) for the maximum expected receiver gain over the fixed
online-observation stopping rules when the joint delay law Q is known.
Do not include the fixed signal cost yet. The receiver may ignore the
message. For a fixed policy its gain is linear in Q. A single finite
policy set applies to every coupling, since rules can be filled in
arbitrarily at zero-probability histories. Therefore V is convex. The
local optimum B is independent of Q as the receiver marginal is fixed.
If the source must separately pay for feedback, its signed standalone
net S also uses a fixed marginal. The actual net relative to B is
V(Q)-B-fee for an already active source, plus S for a dedicated one.

## The minimum need not be a vertex

For all Q, V(Q)>=B, and independent delays attain equality. To see
this, condition on the complete source history. Given independence,
each conditional receiver rule is a feasible local rule with unchanged
local law. Its payoff cannot exceed B. Averaging proves the reverse
inequality. The sharp worst incremental net is therefore minus the fee
(or S minus the fee). This also proves equality after interchanging
the min and max. A robust receiver can ignore the message and the
independent law bounds the value of every rule from above, including
randomized ones. If sending is optional before the law is known and
the whole dedicated subscription is avoided when skipping, take the
larger of zero and this robust incremental net. At a known law the
same choice yields the positive part of its incremental net.

As a counterexample to vertex minimization, take two uniform delay
states per side. Both source messages differ. Paying 15 either reveals
a gain of 20 or a gain of zero with equal probability. At independence
it is optimal to skip. At both permutations the message identifies
the correct state if the law is known. Activate only when it pays,
improving expected payoff by 5/2. A constant fee shifts every value
by the same amount.

## Why permutations suffice for the maximum

Scaling a uniform-marginal joint law by n gives a nonnegative matrix
with each row and column summing to one. Its positive entries contain
a complete matching. Indeed, if a maximum matching misses a row,
start there and traverse positive row-to-column edges, then matched
edges back to rows. An unmatched column would give an augmenting
path. Otherwise reached rows outnumber reached columns, impossible
since all mass of those rows enters just those columns. Subtract the
least matched entry along a complete matching. Unless the remainder
is zero, normalize it and repeat. Each step eliminates an entry and
represents the matrix as a convex combination of permutations.
Convexity of V bounds it above by the best permutation. The same
argument works after mixing any law with fixed weight 1-q of the
independent law. The direction that maximizes the endpoint need not
maximize the intermediate values, so the implementation keeps the
full permutation envelope too.

## Exact policy optimization

A permutation maps each destination delay index to one source delay
index. All source circumstances visible to the receiver reduce to the
ninth-release byte and the fixed delivery ordinal. Permutations with
the same vector of bytes have identical receiver games. Use integer
weights on n squared units. Under independence a destination state
and symbol occur with weight equal to the count of source states with
that symbol. Under the permutation the assigned symbol has weight n,
all others zero. The fixed marginal makes these sums agree.

Build the union observation tree. Record the total stop payoff at each
node as a pair of endpoint values. Continuing adds the value functions
of the children, since the next incoming observation is then known.
Maximizing over stopping actions and continuation takes the upper
envelope of their affine pieces. Discard equal-slope inferior lines
and lines with no positive-width maximizing region on [0,1]. Induction
from the leaves proves equality for all q including knots. Separately
rebuild and solve at five rational mixtures using scalar weights.
Subtract B and divide by n squared. A convex function minimized at
zero is nondecreasing on this interval, so if it beats the fee its
first strict crossing is the smallest affine intersection among lines
that beat the fee at one. Equality at the crossing does not pay.
The statistic q is an interpolation parameter, without a claim of
measured cross-device correlation.
