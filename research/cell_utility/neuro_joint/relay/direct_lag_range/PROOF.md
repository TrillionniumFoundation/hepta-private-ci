# A complete interval sweep for delays on an observed dispatch clock

All archived endpoints have integer microsecond coordinates. Let R_j
be the release of dispatch j and E_i the recorded completion of the
teacher chosen at earlier dispatch i. In the uniform-delay replay,
receipt i is visible at dispatch j if and only if d <= R_j-E_i.
A receipt is consumed once at the first eligible dispatch. Equality
goes to that dispatch. A zero-duration last call cannot feed itself.

Fix a delay d. Run the queue once. Record h as the minimum of the
one-hour upper limit and the slacks R_j-E_i of all receipts first
consumed at j. Any d' with d <= d' <= h has exactly the same ordered
observations and actions. To see this, assume all earlier actions
coincide. Previously ineligible receipts stay ineligible at larger
delays. Each consumed receipt remains eligible at its assigned
dispatch by the definition of h. A common extra lag cannot change
their relative order. This proves the claim inductively.

If h is below the limit, an actual receipt witnesses the boundary.
Increasing the lag past h must break that particular arrival schedule,
or some preceding decision has already changed. Hence the algorithm
never skips a reachable trace. Since every possible comparison bound
is integral, any real delay is equivalent to its ceiling in
microseconds. After processing h continue at h+1. The first piece is
[0,h] and each following piece (previous h,h]. In particular a
singleton at zero can be a real trace with zero length. A threshold
exactly at one hour still includes its equality. The number of pieces
is at most one plus the number of distinct nonnegative differences
below one hour between any earlier candidate end and any later
release. No unknown labels enter that finite bound.

Scores use only held-out dispatches. Their chronological switch count
uses the same domain-leader entry charge as in the original queue.
Cold path segments include changes on training tasks too, even if
these leave held scores unchanged. Distinct paths count teacher
sequences. Contiguous segments merge consecutive equal sequences.
Reported increases and decreases count changes across successive
arrival intervals. Endpoint-only cases are retained in extrema and
existence flags. Widths are geometric lengths and are not probabilities.
The first maximum reports a single constituent interval, while the
total maximum width adds every winning interval.

Combining domains takes the common refinement of the two interval
partitions. Summing separate domain maxima could assert an unrealizable
path if the maxima require incompatible delays. This sweep keeps the
same lag in both domains. The procedure changes no release or service
time. It is exact only under the original recorded-clock convention,
for a common deterministic lag. Independent losses, different delays
per receipt, actual time-zone conversion and new users fall outside
this certificate.
