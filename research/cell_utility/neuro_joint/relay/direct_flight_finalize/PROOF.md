# One publication per key and its cost

This experiment keeps a fixed, ordered set of buyers. The
supplementary buyer lookup is a scheduler commitment. It uses
no tool return. Availability of a route and a later requester's
identity are different inputs.

## Exercise and ties

The buyer at barrier t uses the price published before t. Publish
the one price for that slot at the end of t-1. The first barrier
of a date has no prior price. A complete bid formed from positive
leg inventory can only become cheaper as inventory accumulates.
The local direct threshold used for screening is a maximum over
same-day observations. An existing qualifying complete price
cannot become infeasible. A reply to the same previously forwarded
seed is also a minimum over a growing inventory. If an equal or
cheaper complete bid suppresses it, that bid suffices.

The old independent owner and repeat filters are preserved, so
submitted halves remain available through the final window.
Invitations are sent on the original deadline-aware schedule,
not postponed. In the broker's local join, replacement of a
dominated leg in its price and time frontier preserves or improves
every feasible completion. A complete join of submitted halves
persists. These give equality of the **minimum** at each buyer
window, since a lower price in either execution would also have
been available in the other. No earlier public price is required
to prepare a final offer. The monitor checks equality on all
task keys at their own window. This reasoning relies on fixed
same-day inventory and the current price-only decision rule.

A final tie can change which supplier is credited. The old path
keeps the first minimum. Recomputed ties use the fixed order by
number of providers, mask and answer flag. An example
in the tests shows an owner change. Report the change, control
effects and buyer coverage separately.

## Unicast

With preassigned buyers, send a missing correction to the designated
buyer and contributing suppliers. A supplier's direct offer,
submitted half or response must witness an amount no greater
than the final invite price. A seller still has to learn the
actual winning price. If a participating sender has already
offered the exact price, this correction is unnecessary. Without
an assignment, broadcast to all missing recipients. The simulator
can grant only when the actual buyer knows the exact price.
Sending the correction to the wrong target can miss a sale,
although the true buyer may already be informed as the broker
or a contributing supplier. Wrong recipients have no authority
to exercise that buyer's event. The experiment counts unearned
corrections, including delivery to an endpoint that does not buy.

## Schedule messages

The public slot ordering and its partition into eight-query batches
are shared in advance. Within each batch an endpoint permutation
selects the buyer. For a pre-agreed catalogue of the 17 placement
orders, one byte indexes a deployment, echoed in one byte. This
requires the full catalogue or its generation rule at both ends.
It does not encode arbitrary buyer behavior.

There are (8!)^576 possible unrestricted within-batch permutations
over 12 days. A fixed-width index without side information needs
at least ceil(log2((8!)^576)) bits. The explicit alternative uses
two bytes for each permutation in lexicographic order. A one-byte
date, 48 permutation ranks and a one-byte acknowledgment per day
use 1176 bytes and 24 writes in one deployment. A stale day takes
the same bytes, gets a negative acknowledgment and falls back to
final broadcast. A missing message can skip the transfer but needs
a separate deadline assumption. No delay budget is claimed here.
The stale control exercises all twelve periods. It does not
establish consistency for a plausible but wrong current assignment.

The trials encode auxiliary data and reconstruct local decisions
in memory on a trusted broker. No new consensus, payment finality,
fresh user authorization or secrecy guarantees follow.
