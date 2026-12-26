# Current-day fare visibility on the paid support path

The [dated forecast](../direct_flight_fare/README.md) missed cheaper
transfers. On this same exposed public simulator, test whether cheaper
connections can instead be *witnessed* from paid responses before the
relevant direct quote. This is an audit of a finite, previously
inspected event stream. Do not read a future query, unused price or
the raw inventory to construct witnesses. No network service or
user account is involved.

## Base events and clocks

Keep the previous fare baseline with conditional merged empty
fallback and the first eligible price check after a feasible
transfer. Use the original arrival sequence, both rosters, K=4,
16 shuffled placements with the old placement separate. Anchor all
old observed calls. Only the two earlier types of paid responses
and primaries can supply legs. Clear the fare cache every morning.
Use only individual usable same-date legs with the exact 19-byte
projection, seat and connection checks from that study. Publish no
raw records in the repository.

For a feasible primary direct response, compare its total fare
with the cheapest two-leg connection constructible from each of
these views. Do not use even another local answer from the current
round until the next round.

1. Local, only own observations from completed earlier rounds.
2. Synchronized, own previous rounds plus information published at
   the previous four-round boundary. Piggyback legs on the support
   synchronization. Each peer uploads the distinct new projections
   unknown at the last boundary. The root replies to each peer with
   projections still missing after its own uploads. Count two bytes
   per directional count including empty frames plus 19 bytes per
   leg, using existing response and acknowledgement framing, and
   omit the useless final boundary. Round trip all records.
3. Instant prior, all observations from earlier rounds available
   everywhere immediately. This optimistic, unpriced upper bound
   on witness opportunity is unavailable to the preceding rules.
4. End-of-day full observed set, including future responses, only
   in the post-freeze audit for attribution. Compare also with the
   actual independent inventory on this date. Distinguish no such
   itinerary, never observed, future only, interval lag, and access
   limited to other cells.

For the first three views, if a strictly cheaper feasible witness
exists, use one additional transfer search to return its best actual
fare. Limit to one such search per cell-day, with any unmet witness
separately counted. Do not publish, learn from or otherwise reuse
this extra response. No new tool request on a missing witness.
Keep all base rights. Book the extra query, inventory scans and
newly delayed batches only once. In the paired audit compare exact
best fare with the delivered one. Report upper counts without a
cap separately. A witness supplies eligibility, not an unverified
delivered answer.

## Criteria and limits

Freeze observations and selected searches before paired scoring.
Reverse reduction and independent joined-price checks. Use .10 per
tool call and .0001 per byte, with .05 and .20 call sensitivity,
plus an explicit sweep and delay tradeoff. Require positive mean
net versus no new search on each roster for local and positive
mean versus both local and no new search for synchronization.
Compute the exact fee region of the latter comparison, with no
reuse across dates. Do not infer an information lower bound for
all possible routing protocols. The upper counts only cover
fully witnessed cheaper routes from these paid observations.
