# Matching upper and lower certificates for an unannounced change

## Information and payoffs

The [same gates and prices](../direct_flight_renew/PROOF.md)
are fixed. At most six candidates have a double offer followed
by one potential singleton. Only gates that open can support a
paid singleton. A fair gate coin is independent of the law
and independent across candidates. For an open candidate of
potential gross y, the law-aware comparator pays eleven under
within-deployment persistence and declines under independent
availability. Its expected regret advantage is y−11 over a
decline under persistence and 11−y/2 over a purchase under
independence. Common costs cancel. For each directional switch,
only the law at candidate positions matters. Removing repeated
identical law vectors therefore leaves the same game.

Policies are fitted to one known empirical sequence. The
hidden-clock policy at execution observes just the previous
eligible actions and their paid results. A revealed candidate
clock is a stronger in-sample reference. It also knows the
actual position whenever an opportunity is presented. Neither
is told the realized law or changes, nor unpaid reply outcomes.
The comparator knows the current law and can thus depend on
information unavailable even to the second controller.

## Exact best response

For k candidates encode a policy by a ternary tree of depth k.
Bit i=1 chooses to purchase. At node i, decline or no open gate
goes to node 3i+1, attempted failure to 3i+2 and attempted success
to 3i+3. In the hidden-clock tree a closed gate does not advance
the node. The fixed-width bitset enumerates all policies up to
unreachable bits. A hidden-clock policy transferred beyond the
declared tree declines. A shorter sequence simply terminates.

For each public history and law keep the unnormalized mass of
being at each possible current hidden candidate. Initially the
mass at one-based position j is 2^(-j). After processing a
candidate, multiply its mass by either one for a decline or
the paid likelihood of the branch taken. If those masses are
w_i, the next eligible position j has mass

    sum over i<j of w_i 2^(-(j−i)).

This marginalizes all missed gates. Histories with no remaining
open gate have no further loss. Add the immediate regrets to
the optimal continuation of each eligible branch and choose
the lower weighted sum under the opposing distribution. The
post-purchase strategy can depend on the actual paid observation.
Histories that reach the same public node cannot choose different
actions based on their latent positions.

With a visible clock, one half the current mass takes the closed
branch. Voluntarily declining gives that same next prior and
state because the gate is fair independently of all scenarios.
One can reuse the same minimizing continuation, even if a more
general observer retains the distinction. When buying, apply
the reply likelihoods to the open half. Integer weights use
2 times 4^k as denominator in both recursions. At any depth
there are at most k gate and k outcome coins, with an extra
factor of two for expected immediate cost.

## Matrix and certificates

Let R be the regret matrix of the policies generated so far,
with nonnegative entries. Set A = R+1 entrywise. Solve the
linear programs

    maximize sum(x),  transpose(A)x <= 1, x>=0
    minimize sum(w),  A w >= 1, w>=0.

The implementation pivots from an all-slack feasible basis in
rational arithmetic, with lowest-index tie breaking. For the
shared optimum T, normalized weights x/T and w/T sum to one.
Their worst restricted regret and best restricted response
are verified to equal 1/T−1. This value is an upper bound
on full-game minimax regret because the row mixture is
feasible. A best response over the entire public history tree
against w/T gives a lower bound, valid for randomized policies
by linearity in their private randomness. If it is smaller,
add that policy. Otherwise the two witnesses certify equality.
Return the last bracket if the iteration budget expires.

Independently replay the reported policy support and separating
witness on every ternary candidate pattern. Closed, failed and
successful have integer weights (2,1,1) under independence and
(2,0,2) under within-deployment persistence. A paid decision
uses the branch only after purchase. The weighted *realized*
income and attempt counts recompute the entire regret vector.
Only the evaluator sees all patterns. The tests also enumerate
the full strategy set through two candidates.

## Cost of selecting and installing

One cold representation transmits three bytes for candidate
limit, clock flag and table index, followed by the complete
fixed-width bitset. The receiver echoes the index. Unused high
bits, bad widths, clock disagreement and missing echoes are
rejected. An explicit cold bank sends every used table once.
Two standalone writes per table add sixteen units if the original
transport cannot carry the fields. A preinstalled bank with
one route needs no additional selector. Otherwise one index and
one echo suffice when only the root draws. With at most 128
routes the draw and the independently variable opening level
can share the existing two-way single-byte appendix if both
endpoints agree beforehand. A stored history and a common
policy convention are still required. No free preinstallation,
randomness agreement, external payment or actual network timing
is inferred.
