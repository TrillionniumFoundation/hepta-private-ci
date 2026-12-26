# A sufficient condition for adding suppliers without losing an existing sale

This claim concerns one fixed task and buyer stream, a persistent
root as message broker, existing support and inventory history,
and the registered per-buyer-day limit. A supplier can stop sending
auxiliary observations while retaining its own primary tape. Its
own inventory still matters for its decisions as a buyer.

## Fixed local commitments

First compute the existing complete-price opportunities at each
site. The local lower price used to rank private seeds and its prior
history depend only on its own paid observations. A seed must pass
those tests, be new on that date and win the same exact local rank.
Other sites' public disclosures no longer suppress a seed. Thus for
every active supplier its whole seed schedule is identical across
subsets containing it. The root can use its own private complement
only when it supplies. Replies and complete prices can still be
omitted if the ledger is already at least as cheap.

For a matched session, at date index d define receiver of i to be

    1 + ((i-1 + 1 + d mod 6) mod 7)

for nonroot i. This is a permutation with no fixed points and
covers all six alternatives over six dates. The inverse identifies
the owner. Only the first seed from each nonroot owner for each slot
on a date is forwarded, and only before the last active publication.
The receiver knows the exact earlier message. There is no collision
among senders even when all seven offer a quote on the same slot.
No owner id, status or extra inquiry field is needed. A silent
destination can still waste a paid question.

## Prices and event identities

Consider the following potential contributions by an active subset.

* Each previously qualifying gated complete price has one supplier.
* A root join of submitted halves has two, including the root when
  its own private inventory completes a submitted half.
* A matched response needs the seed owner and the fixed responding
  receiver. At the first eligible answering step and each later step
  its local data determines a possible completion.

Each potential contribution still exists with the same amount
and timing in any larger subset. Let the public price be the minimum
of all such amounts through the last completed barrier on that date.
This invariant holds initially at infinity. It is preserved because
every candidate that fails to improve a prior minimum may be dropped.
If a response is omitted due to a cheaper or equal local complete
bid, that bid is sufficient. If the bid is suppressed by an even
cheaper response, that response suffices. Ties affect the attribution
but not existence of a cheaper price. The root's minimum update
therefore restores the invariant.

Fix a buyer whose own alternative still requires a cross-site
purchase. Eligibility is strict inequality of a completed price
and the buyer threshold. An eligible price is due to one or two
suppliers, so the event must already occur in the corresponding
singleton or pair subset. A buyer alone cannot supply an external
alternative, because its local observations still include that
price. The old paid full witness verifies at most one eligible
event per buyer and day. No newly eligible purchase can preempt
another right. Hence E(S) is exactly the union of E(P) for every
singleton or pair P contained in S. This is verified for event
identities on every subset, not merely the event count. The local
policy includes gate. Matched adds a class of pairs and retains
all local events.

The support of this event rule has size at most two. Counting
distinct fulfilled events can have interactions of higher order
when many pairs redundantly cover a shared event. No monotonicity
is implied for winners, traffic or net utility. Nor is this result
a guarantee for changing primary observations, other buyer limits,
live market prices or changing task order.
