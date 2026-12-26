# Offer eligibility, actual use and substitutes

Fix the eight service endpoints and all base calls. Final price
checks do not feed back into the base service or the price hints.
Let S be a subset of endpoints allowed to publish prices. This
intervention leaves the primary action path unchanged. It preserves
local price visibility at every endpoint, including those outside S.

## Public minima and paid purchases

Within one date let P(i,k,t) be the cheapest locally witnessed
transfer for slot k at sender i by publication t, after requiring
a costlier direct witness at i. The price is infinity if none is
available. This array is nonincreasing because the minimum transfer
can only decline and the maximum direct witness can only increase.
At each boundary proposals from S are sent only if strictly below
the old public minimum for S. Therefore the new public minimum is

    min_{i in S} P(i,k,t).

The omitted proposals cannot improve it. For exact byte accounting
a previously omitted quote can become a new proposal if a lower
publisher is removed. Recompute all proposals from local observations,
including those that would not have appeared on the full wire.

For a feasible direct event e the buyer can check its own earlier
transfer price immediately. A remote offer can be used only from a
completed prior publication. Let L(e) indicate a strictly cheaper
local transfer. Let A(e) contain every eligible publisher whose
prior P is strictly below the direct price. The event is eligible
exactly when L(e) is true or S intersects A(e). A date boundary
empties every price table. These claims assume the witnessed legs
remain feasible at the same price and the base decisions do not
rely on final checks.

Each buyer-date block b pays for the earliest eligible event only.
If any L is true, every S makes one purchase on b but not necessarily
the same purchase. Otherwise b brings one extra successful purchase
over local exactly if S intersects the union A(b) over its events.
The gross incremental count is therefore a coverage function. A
publisher in A(b) contributes 1/|A(b)| of that unit on average over
all random entry orders, since it is pivotal precisely when it is
the first eligible publisher in the union. This division is for
the incremental **count** with unit reward per successful purchase.
It need not hold for payment amounts, waiting batches or byte costs.

Every eligible event for a subset is eligible for the full set.
If each full-set eligible event was actually checked, a subset can
safely reuse those checked answers after recomputing its selections.
Without that condition a dropped offer could expose a different
later query under the daily cap. The replay checks the condition
and the selected event sets. It never supplies unseen responses.

## Billing and credit

Use the exact price-block lengths, with every newly lower proposal
sent by a permitted nonroot and every improvement missing from a
peer returned to that peer. Inactive senders are still recipients.
Neither their unpublished local prices nor the receiving endpoint's
private price history are known to the root. The support path,
handshake and closure are common. For subset S the incremental
score in units of 0.0001 is

    9000 × extra purchases − added price bytes.

For player i and predecessor subset T not containing i, its marginal
difference has multiplicity |T|! (7−|T|)! among the 8! orders.
Compute these integer numerators and also sum explicitly through
every permutation. Each path telescopes to the same all-minus-empty
total. This checks budget balance of the attribution convention over
the chosen experiment. Last-entry effects alone need not add up,
and equal contributors can each have zero last-entry effect if there
are substitutes. Unused transmissions can have negative net value.
A cheaper offer than a competing sender can even suppress later
bytes. There is no general monotonicity of the net allocation.

A private price observation may be a useful alternative even if
its sender never uploaded it on the actual deployment. A sender
that did upload a useful price may be replaceable. Neither the
allocation nor the data identifies the utility of removing a user,
their primary demand, their learned components or their ordinary
support responses. The eight-person eligibility study cannot certify
independent consumption or prescribe payment.
