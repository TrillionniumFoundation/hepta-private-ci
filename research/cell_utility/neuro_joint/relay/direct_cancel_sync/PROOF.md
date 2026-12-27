# Which observations are available to the next round?

Write M_i for the fixed training dictionary retained at receiver i.
Its purchase prefix determines a cumulative count table U_i(t) of
distinct locally new keys observed through round t. For spacing s
let b=s floor((t−1)/s). At the start of round t receiver i uses

    P_i + U_i(t−1) + sum of U_j(b) over its external senders j.

P_i is either the original ring table or dense sum including i.
U_i counts a key at most once even when it was supplied by
another receiver to the original or the updated count table.
It is not globally deduplicated. A receiver's exact recall covers
only its own training and earlier purchases.

## Induction over barriers

For s rounds send the differences U_j(b)−U_j(b−s) at the end of
round b. The ring adds one direct predecessor's table. For the
dense graph, disjoint subtrees add their local differences and
broadcast the sum. Subtracting the receiver's own contribution
gives exactly the desired external sum. Only newly purchased
records enter the next difference. The sum telescopes even if a
receiver has no new observations for many rounds. A response that
arrives out of order, is missing or is applied twice can invalidate
this recurrence. This replay charges every scheduled transfer and
requires perfect synchrony. Its arithmetic gives no guarantee on
a faulty transport.

## Equal volume control

Before sending, put only the total per period in one agreed
position and zero the others. The same packet format, routes,
requests and acknowledgements are used. A receiver multiplies the
resulting total m by the original period prior probabilities
r=(P_i+1)/(sum(P_i)+3). Adding m r without any local updates
would preserve r. With local updates it reduces the influence
of their empirical distribution. This separates the effect of
category frequencies from the number of acquired observations.
The volume itself may reveal status information because buying
stops at a departure.

## Accounting

An exchange costs 8×46 bytes on the ring and 14×46 on the
tree, on top of the same one-time charge for the training table.
Let Δ be total Brier reduction relative to the corresponding
local-only online method at equal feedback, W the added bytes
and b the price per byte. The new operation breaks even when
Δ=bW after omitting computation and latency. For Δ≤0 no
strictly profitable nonnegative rate exists. Against a policy
with no new purchases the analogous condition subtracts all
new status charges as well. Charging is only a hypothetical
sensitivity calculation. The controls are separate alternatives
on one acquisition stream, not independent sales.
