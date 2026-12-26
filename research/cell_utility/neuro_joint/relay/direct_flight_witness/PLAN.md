# Communicate only locally witnessed cheaper connections

The [same-day full-leg exchange](../direct_flight_visibility/README.md)
gained 2 and 1 extra minimum-fare hits per calendar yet cost much
more in bytes. Test whether compact positive price evidence can
recover that benefit. This is a post hoc study of the same public
calendar. Keep its exact workflows, both rosters, 16 placements,
old placement separate and same daily cap. No new inventory sample.

## Evidence and timing

Each sender maintains its own previously observed, paid same-day
legs only. At each nonfinal fourth-round publication, form all
locally witnessed transfer minima using the same date, seats,
connection and price rules. A proposal contains one held direction
and profile slot with an attainable complete transfer price. Send
only a strict improvement over the public price for that slot.

1. The main filter additionally requires at least one complete
   direct leg observed locally with the same endpoints, meeting the
   same profile, whose price is strictly above the witnessed
   transfer total. Any paid primary, ordinary fallback or base price
   check can supply a leg. This is a relevance guess, not proof of
   a cheaper route than the recipient's current direct quote.
2. As control send all such locally witnessed transfer minima
   improvements, without requiring that direct leg.
3. Reconstruct the previous local-only and full-leg views in
   parallel and match the prior path, wire, fare and call counts.
   Attribute missed witnesses to cross-cell joins, the relevance
   filter and the daily cap separately. Do not assume local minima
   recover all distributed joins.

Each peer uploads the new proposed records to root. Publish the new
minimum to all seven peers, omitting slots a recipient can already
reconstruct exactly using its own proposal. Send a one-byte count
per direction at each boundary including empty frames. If the count
is 255 or higher, use byte 255 then the two-byte count. Each record
uses a two-byte slot and a four-byte total. Attach to existing K=4
traffic. Charge both directions and verify decoding. Proposals refer
only to this day's calendar on the existing synchronous link.
Expire all at the end of the date. No cross-day reuse or reliable
delivery guarantee beyond the read-only synchronous harness.

Each buyer also uses its own pre-batch information. It buys an
extra transfer search only on a strictly lower price than the
actual feasible direct answer. Keep one such right per cell-day.
No one may use this additional search response as future evidence.
The trigger can only buy a witnessed success. Check against the
actual returned fare and independent paired evaluation.

## Criteria

Freeze purchases before paired evaluation. Require the filtered
view to exceed the local-only mean net gain in both rosters and
increase the total number of verified switches at .10 per query
and .0001 per byte. Give break-even prices, scans and wait penalties.
Report no-gain placements, full-view differences, and the separate
stronger test of identical witness eligibility and purchased cases
on all placements. Distinguish exact record transport from the
possible loss of information from filtering and cross-cell joins.
Repeat reverse endpoint reductions and independent fare checks.
