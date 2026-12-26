# Preserve the decisions, discard unavailable observations

## Equivalence

Interpret an arbitrary stream of events as open offers with physical
outcome 0 or 1, plus the closed event in paid-count mode. At an open
event the deterministic tree emits its decision before reading the
outcome. Decline has a single successor for either outcome. Purchase
has one successor for failure and one for success. Closed events
produce no decision and use their own edge. A clipped tree beyond
its depth remains in an always-decline state. Hidden mode never sees
a closed event.

For a policy bank introduce one allowed initial state per draw, in
the original table order. Discard all edges incompatible with that
tree's action. Begin with the absorbing state 0. In reverse depth
order identify a node by its action and the ordered list of reachable
successors after identification. In particular, declining into 0 on
all events collapses to 0. No initial draw or elapsed depth is needed
once two continuations agree.

Equal signatures give equal behavior on every finite continuation by
induction on continuation length. For two different signatures, a
different action is tested by a single open event. Otherwise some
event leads to different successors. Prepend it to a distinguishing
word for those states. The recursion terminates because maximum
height decreases, including when one successor remains at 0. This
constructs a certificate for every pair. If a deterministic receiver
used fewer states, two reachable configurations with a distinguishing
continuation would share a state and emit identical actions, a
contradiction. The independent check starts from the full unmerged
reachable graph, repeatedly splitting blocks by output and the block
of each physical successor. Its stable count agrees with the quotient.

This minimum is for a fixed bank and preservation of all continuations
including ones impossible under the measured input frequencies. It
assumes no side channel for an immutable table id, depth or public
calendar. It does not minimize the bytes needed to describe the bank,
the support size of an equivalent random strategy, or the state count
under weakened matching of expectations only.

## Canonical height layers

Every positive state eventually buys on at least one input stream.
Its height is one plus maximum child height, with height zero for
the absorbing state. The only live height-one signature buys once
then reaches 0. Let a=0 for hidden and a=1 for paid. If n states
have smaller height and z of them have height at most d−2, the
number of available signatures at height d≥2 is

    n^(1+a) − z^(1+a) + n^(2+a) − z^(2+a).

A decline has 1+a child ids and a purchase has 2+a. In each case
exclude the entire cube on z ids to require at least one child of
height d−1. Rank the two action groups consecutively, in lexicographic
order inside each. With r more digits left, a child id t skips
t n^r tuples. Subtract min(t,z) z^r while all previous children were
in the excluded cube. Monotonicity gives the inverse by binary search,
even when a block of earlier digits has no valid continuation.

Sort each layer by rank, renumbering ids for later layers. For c
chosen ranks out of m, with sorted zero-based indices v_i, the sum of
C(v_i,i+1) for zero-based i is the colexicographic index in [0,C(m,c)).
This follows by grouping all c-subsets by largest member and counting
those with smaller maximum. Its inverse repeatedly chooses the largest
feasible member. This collective rank avoids listing child ids for
every row.

## Wire contract

The first byte holds the paid flag and maximum height up to 7, the
second the number B of draws, the next two the total state count S
in little endian. S includes 0. Height zero has S=1. Height one has
S=2. For h≥2, the h−1 later layers partition S−2 positive states
after the singleton first layer. Their counts are a positive composition
encoded by h−2 cut positions among S−3 locations. Send the colex rank
in the least whole bytes for the number of possible compositions.
Some compositions are infeasible and rejected. Accumulate the layer
subset ranks as successive least significant mixed-radix digits. Append
the B ordered root ids in base S. Send this integer in the least whole
bytes covering the product of radices. For a singleton radix zero bytes
are needed. Both numbers are little endian. Reject unused upper values,
extra bytes, noncanonical ordering and unreachable states. The receiver
echoes the one-byte table count. This is a framing and acknowledgement
test on a reliable ordered exchange with a single request in flight.
It does not protect against arbitrary packet modification.

Each bank has a canonical frame for its behaviors and draw order.
Some raw bitmaps differ on nodes that cannot be reached when following
the tree. They intentionally have the same behavioral encoding. The
product traversal checks the decoded machine against every reachable
original branch and its infinite clipped tail. It expands back to live
bitmaps, then all target-by-law regret, income and purchase vectors are
compared exactly. Single-table frames are also checked separately.

## What is paid for

A complete bank costs the frame and one echo. Compare the original
collection of separate tree bitmaps with a joined rectangular bitmap
using the same four header bytes and one echo, and no padding between
tables. Sampling weights stay at the origin and a new draw is made
each batch. A bundled draw needs an id among B entries alongside the
spending bit in the existing opening pair. A changing scheduler instead
receives one continuation id among S states after the first deployment.
For d ids, these fields add 2(ceil(log_256(2d))−1) bytes to an existing
two-way opening. The old state is not carried between batches. If the
new schedulers lack the bank, send the chosen standalone machine to each
and charge its actual frame and additional state bytes, weighted by the
original draw. The single-bank moving tariff assumes the additional
schedulers already have the bank. For K fresh full installations charge
K cold loads. A separate selector pair costs 2 for multiple choices.
Dedicated writes add 16 per pair, including 16 for a separately sent
bank. One unit is one simulated byte. The same protocol requires the
same prior agreement on a mode and billing semantics as before.

For an advantage g in worst regret after recurring expenses, and extra
initial charge C, report all positive integer batch counts t with
tg>C. For g>0 use the first integer strictly above C/g. For g=0 this
holds exactly when C<0. For g<0 use the last integer strictly below
C/g if positive. Compare each transferred policy to the best fixed
control and the extended history to the hidden policy of that same
source. These are differences of worst regrets across independently
selected laws per batch. They do not establish pathwise income,
generalization, raw execution speed, or a profitable service.
