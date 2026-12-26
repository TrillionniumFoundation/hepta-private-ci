# From local price decreases to exact allocations

Use the fixed sender intervention in [offer](../direct_flight_offer/PLAN.md).
The full sequence of eligible local decreases is an input. The
[observer study](../direct_flight_evidence/PROOF.md) explains why
the ordinary receipts alone are insufficient. The root is player 0,
all eight players may publish, and seven remote receivers get updates
even when barred from publishing. The support stream remains unchanged.

## One signed indicator

Let S be the set allowed to publish. Let A be nonempty and B disjoint
from A. Write H(D) for 1 if S intersects D, 0 otherwise. Define

    F(A,B) = H(A union B) - H(B).

F is one exactly when S meets A and avoids B. In a uniform random
order the marginal of H(D) is one at the first entrant from D,
zero elsewhere. Thus each member gets 1/|D| when D is nonempty.
Linearity gives the exact vector for F, writing a=|A| and b=|B|.

* Each member of A gets 1/(a+b).
* Each member of B gets 1/(a+b) − 1/b. No division by zero is needed.
* Other members get zero.

These sum to one for b=0 and zero otherwise, as required at full
participation. All denominators divide 8!. A signed 64-bit numerator
suffices for one indicator. Counts and products are added by the host
using Python integers. There are 3^8 − 2^8 = 6305 legal pairs. One
check enumerates every predecessor set for every player for each pair.

## Which indicators to count

A buyer and date with no local qualifying option and with eligible
senders M contributes F(M,empty) incremental hits. The fixed replay
has no full-participation cap suppression and all those extra checks
succeeded. Hence the selected subset never requires an unobserved
outcome and each additional hit costs one check. This step would
need revision if removing a sender could trigger an unobserved
purchase or if two successful checks had different values.

Fix one publication and one slot. Let p_i be player i's eligible
minimum before the publication and q_i its updated minimum. These
are player-local prices, independent of S. Missing prices are infinite.
All q_i ≤ p_i until the date resets. The old public minimum under S
is min of p_i over S by induction. A bid only goes out when that
minimum is strictly beaten. Such a bid must itself be a new decrease,
so processing only slots with a decrease is sufficient.

For a remote decrease to x from i, one upload is charged exactly
when i belongs to S and nobody in S previously knew a price at most x.
The indicator is

    F({i}, {j with p_j ≤ x}).

Even a simultaneous losing bid costs bytes. There is no charge for
a root upload. For each distinct new decrease price x define

    A = {i with q_i = x < p_i}
    B = {j with q_j < x or p_j ≤ x}.

Then F(A,B) indicates that the new public minimum strictly improves
and is exactly x. Each of seven peers receives this record unless
it has just bid the same winning price. The total reply record count is

    7 F(A,B) − sum over nonroot i in A of F({i}, B).

This includes inactive receivers, tied bids, surviving cheaper bids
and replacement bids from originally silent senders. Adding all
slot contributions gives exact record counts. Group identical
(A,B) pairs before computing their eight allocations.

## Correcting the packing rule

For a block of n records write its byte length as 6n + r(n). From
[the actual encoder](../direct_flight_carry/codec.py) the lengths are
0, 6, 12, 17 for n=0..3 and 3+ceil(41n/8) for n≥4. The residual
vanishes for n=0,1,2,4. If at most two distinct slots changed, every
possible subset has zero residual in every block. The realized
packet size alone cannot establish this property. For example one
player sending three slots costs 17 bytes up and six times 17 down
when alone. The linear rule charges 126 instead of 119. An earlier
cheaper publication from another player could hide all three bids
under full participation.

When three or more slots changed, retain only players R with a finite
local price after the update on one of those slots. Everyone else is
a dummy for this publication, even though receiving a reply still
counts in the cost. For each subset of R calculate the old and new
minimum on each changed slot, tally each of the fourteen link blocks
and retain just its residuals. For a global S the correction is the
entry for S intersect R. Because a uniform permutation induces a
uniform relative order on R, each predecessor set T within R for
player i has probability |T|! (|R|−|T|−1)! / |R|!. Multiply by
8! to get an exact integer numerator. Add these corrections to the
linear allocation, then charge 9000 units per incremental hit minus
one per byte. A unit is .0001 score. Scan and waiting totals are not
priced by this game.

The main pass handles each decrease for a fixed eight participants,
then one allocation per distinct pair. Only heavy publications need
a correction table, potentially 256 states each. This is not a
polynomial bound in the number of publishers for arbitrary packing.
Independent verification outside the direct timer evaluates the
representation on every global S and compares the prior charges.
