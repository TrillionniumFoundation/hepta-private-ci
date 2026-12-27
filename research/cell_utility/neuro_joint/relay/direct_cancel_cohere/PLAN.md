# Can an edge improve a pair of forecasts with no outcomes?

Keep the same eight receivers, train-only period counts, ring, dense,
full and number-disjoint panels, and immutable public simulator clock
as in direct_cancel_memory. No additional status reads at prediction.
Analyze a synchronous, retrospective batch in which each active
receiver has its own requests ready before any forecast is returned.
The whole panel is a deliberately optimistic batch. Include batches
of one next request per receiver in both existing orders. Distinguish
overlap discovery from learning or having a real shared clock.

Only different receivers with a shared public flight/day key are
eligible. Use no statuses at match time, including training-cache
hits. For the visible key sets and exception bits enumerate jointly
feasible outcomes over arbitrary assignments on the shared keys.
Project the pair of prior forecasts onto the convex hull of these
outcome pairs. Prove the Brier sum floor and its optimality for that
pair. Check that a common dense model cannot benefit in the absence
of new information. Check whether uncertainty about a single
receiver precludes a strict individual guarantee. No knowledge of
actual statuses is permitted in choosing the projections.

Evaluate the original independent forecasts and a pass of sequential
updates along all overlap edges in canonical order. Keep a disjoint
greedy control by descending initial certified gain. Count comparisons,
edges, positive floors, duplicate requests used, realized gains,
losses and worst receiver changes. Check that the summed floors
hold on every replay. Include application-byte costs of a hypothetical
central directory and response under existing channels, including
negative matches, tags and receipts. Report application fees that
can be covered by the guarantee and by the measured gain. All
encoding remains in memory. Only simulated public fields and
aggregated counts are used. A key list or a forecast may reveal a
person's activity. No cross-party permission is assumed, no
disclosure protocol is proposed and no message is transmitted.
