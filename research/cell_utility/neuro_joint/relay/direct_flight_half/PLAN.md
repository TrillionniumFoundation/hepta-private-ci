# Can a routed pair recover missed checks at useful cost?

Build on the paid [eligibility comparison](../direct_flight_synergy/PLAN.md).
Keep the original 34 placements, assignments, 4-batch sync, fixed inventory,
prior locally purchased records and same-date expiration. No new labels,
saved taps, original paired answers or actual payouts. In each direct
primary event use only the buyer's earlier private history, the preceding
synchronization and the current quoted price. Exclude purchases already
available locally. Verify the one-per-buyer-date right and every new
eligibility against the prior paid full observation.

## Upper tests

Among all eligible events in the paid history, test the necessary condition
that at least one provider of a feasible half saw a same-slot direct price
strictly above the combined price before the cutoff. Allow that provider's
complement to come from any other endpoint's retained history including
the buyer's earlier observations. Also compute a looser condition requiring
only that this half cost less than the provider's observed high fare.
Add a relaxation in which the direct evidence may reside at a nonprovider.
These are observation bounds. Do not supply these events, identities,
costs or future opportunities to any actual publication policy.

## Publication

Use the prior evidence filter for complete transfers in every live arm.
For eligible peers publish a slot-specific half only where a direct
observation from the same endpoint is costlier. Include side, transfer
airport, arrival or departure time, party price and observed high price.
Project a nondominated frontier per slot, airport and side. Drop impossible
layovers. Sort remaining updates by least price as a fraction of high,
then record fields. Track the same sender's prior submissions within this
date, including later increases to the observed high. Compare no halves,
one new record per sender per boundary, and all new records.
Allow the root to combine two submitted halves from different peers, or
a submitted half with any locally held complementary half. Require a
strict improvement against at least one participating sender's high.
The root also proposes its own qualifying complete transfers. Publish
only improved complete prices, retaining attribution at the root. Never
broadcast a partial record. Resolve equal prices by fewest providers,
then numeric mask, retaining the incumbent on a repeat. For sensitivity
also test the unlimited arm without unrestricted root complements, using
exactly the same evidence gate at the root as at every other peer.

Use a 16-bit exact party fare for proposals and observed highs. Show
numbers of overflows and reject unencodable updates. Prove a necessary
one-way bound for arbitrary precise one-record contexts. Encode the
actual proposals and recover previous support fields in the same
stream. Count headers, complete updates, repeated half records and
full broadcasts with per-link suppression only when a peer already knows
the updated quote. Treat these as incremental bytes on seven existing
links. Additional grant and result exchanges for each nonroot buyer and
nonroot foreign seller each cost 18 bytes and five writes. Split one
8000 award across selected external providers. Charge the usual 1000
tool and credit 10000 only on actual paid improvements. Include 0,8,32
extra units per additional write. Compare eligibility, incremental net
and a cost floor ignoring setup, CPU and queueing, with gate-only.
No 511-byte cap, disclosures, fault-tolerance or extra pre-funded reserve
is assumed in this diagnostic. Run in both traversal orders.
