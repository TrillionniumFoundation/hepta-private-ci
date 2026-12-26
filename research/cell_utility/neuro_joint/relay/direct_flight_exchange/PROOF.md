# Route exchange, overlap and the benchmark limit

Holding both directions together rotates 64 of 190 groups out of the
old initialization-only roster on the twelve stream dates. The new
initialization uses 62+64 disjoint groups. New service contributes
64 × 2 × 3 × 12 = 4,608 distinct request objects. The previous
refresh control invoked the transfer search on 126 × 2 × 12 raw keys,
including every one of the 1,536 new service keys. A previous object
matched only profile zero. Once mapped to the profile-free tool input,
all new transfer keys overlap. None of the old 64 × 2 × 12 direct
service keys is a new direct service key.

In the post-selection audit, identify a physical leg by day, flight
number and directed endpoints. Compare departure and arrival times,
service status, all cabin seat counts and prices, and projected
three-bit availability on every occurrence. Count signature conflicts
even for occurrences carrying no useful mask. Count distinct usable
individual legs only when the existing same-day leg projection has
a positive bit. Old paired and training responses are separately
compared with the new evaluation leg sets. The raw-key audit checks
one representative per profile-free transfer and direct query.
Training transfer responses on the new evaluation keys already yield
all the new transfer legs. Double counting those responses would
manufacture extra independent information.

An observed transfer leg can establish positive direct availability.
Per directed day key let M be the full direct availability mask and P
the OR of the historical positive masks. A nonzero P AND NOT M counts
a conflict. Count exposed profile requests by the population count of
P AND M, and missing ones by the population count of M AND NOT P.
When M is empty, the lack of old positive evidence cannot establish that it
was empty. A published direct service key can be absent even when its
positive availability was entirely revealed by another tool.
A leg can fail to form a valid complete connecting trip because of
time, seat or endpoint constraints elsewhere.

A deployment's minimum-fare success is credited only on the action
actually taken. All candidates use identical initialization and
numbers of service queries, so those charges cancel in each paired
margin. Date omission removes only the booked difference for that
date. Dropping a date from the stream would also change future state.
All placements share one inventory and the same orders. The observed
sensitivity cannot establish generalization to independent inventories,
external teachers or real flight traffic.
