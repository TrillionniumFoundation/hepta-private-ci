# A shared two-criterion certificate

## Upper bound independent of the search

Use the four active profiles of the previous uniform-order study.
For a target let C denote expected mandatory-double saving relative
to broadcast with no additional opening cost, b the best of the
listed fixed rules' worst regrets, O_l the extra income of a comparator
knowing the current law, and G_l the policy's expected incremental
singleton income. At a fixed law l the two required margins are

    full net                         C + G_l
    improvement in the regret bound  b − O_l + G_l.

The second is a comparison against a constant worst-regret bound.
It is not a pointwise comparison of profits against some fixed rule
on the same law. Taking the minimum over laws and targets after
taking the smaller offset at each law gives a single finite game
payoff with offset min(C,b−O_l). In particular exact averaging of
the per-law values of deterministic controllers is legitimate.
Averaging each controller's minimum would not give this identity.

Consider just the old active placement. It has one double worth
24 on success and one follow-up worth 15. Each attempt costs 11.
Hence C=1. The gate opens half the time independent of the response
law. At this first opportunity the controller has had no paid
follow-up observation, so its purchase probability p is common to
both laws. If independent, its full net is 1−7p/4. If persistent,
its regret is 2(1−p). The best fixed reference always buys on this
placement, giving b=7/4. Thus any achievable common margin is at
most min(1−7p/4,2p−1/4). The first constraint decreases and the
second increases, intersecting only at p=1/3 with value 5/12. A
deterministic hidden-history rule has p=0 or 1, hence cannot exceed
−1/4. The bound concerns the frozen controls. Replacing b by the
best randomized rule on each target would change the problem.

If no-trigger targets were included in the common objective, their
zero gross and zero regret bound require t≤0. We keep those targets
in the reports and do not sell the active-only floor as a guarantee
for unproductive traffic.

## Finite sufficiency search

There are at most six exposed opportunities. For fixed schedules,
each of 64 bitmaps defines every possible first-six decision vector,
clipped to decline thereafter. A pair capable of reaching the upper
bound has opposite first decisions and uniquely forced weights
2/3 and 1/3 for the first decline and first purchase respectively.
This leaves 32×32 pairs. Evaluate the pointwise margin of every
one exactly. Search counts attaining the ceiling establish whether
a policy can dispense with reply information entirely.

For n deterministic continuation states, label the initial decline
state 0 and initial purchase state 1 by renaming. The first has n
choices of successor, the second n^2 choices for failure and success.
Each other state has n+n^2 choices. All n^3 (n+n^2)^(n−2)
transition definitions are enumerated at n=2 and n=3. Even if an
arbitrary distribution on more than two initial states were allowed,
a one-state machine has one fixed first action. At n=2 distinct first
actions already force the two weights. At larger n, the enumeration
is for the stated two-root class, with no claim that it covers every
multi-root mixture. A four-state witness separately implements the
proposed pair of schedules. Cyclic machines are expanded only to
the required evaluation depth. They receive no time or remaining
opportunity information and need not stop at that depth in operation.

To encode a public rule, use one version and size byte, then rank
the first two transition choices jointly in base n^3 and append each
remaining definition in base n+n^2. Use the least whole bytes for
the resulting unsigned value. The receiver rejects noncanonical
length or unused values and echoes the size and version. It is one
ordered definition in flight under the same reliable exchange assumption
as before. Version 1 fixes the root convention, the 2/3 versus 1/3
draw at the buyer and public product semantics. A code and agreement
still need provisioning. Uniform sampling among three choices at
the origin is assumed. No shared seed or timing signal is used.

## Prices, failures and exact replay

Use the [previous prefix identity](../direct_flight_setupcost/PROOF.md)
for a mismatch at the opening. Stop all service in this batch upon
first mismatch and use ordinary broadcast subsequently. Charge the
sunk first write, then no further savings. The fixed benchmark remains
unpenalized, making the regret comparison conservative. For a given
law the joint criterion shifts each full prefix by the same
min(C,b−O_l)−C, including a zero-length prefix. All terminal and
prefix terms still sum with probability one. The prior discounted
sign argument applies because this shift is nonpositive. For a
shared failure occurring once at the start, the joint success term
is the shifted terminal margin and the failure term is the shifted
initial value minus the failed write. We recompute their intersection
per law.

A warm public menu of 2d options must accommodate both spending
flags and d choices. Check all legal ids for d=2,3,4 by synthetic
opening. With two spending names only, explicitly send the initial
draw and confirmation for two additional bytes. With a lone ordinary
name, send a one-byte combined field and echo every deployment. Full
amounts instead use two amount bytes plus an optional one-byte
selector in each direction. A rotating receiver needs this selector
at every deployment. A rule installation costs L bytes including
one confirmation and optionally 16 for a dedicated pair of writes.
For each metric g in the absence of mismatch, after fixed per-batch
opening expense e and K separate installations, strict amortization
requires b(g−e)>KL for b batches of the same target. When g≤e there
is no such b. Any agreement or rollout cost beyond the measured
frames must be added. Do not double-count the same charge by summing
the two metrics. Neither margin is an estimate of real revenue.
