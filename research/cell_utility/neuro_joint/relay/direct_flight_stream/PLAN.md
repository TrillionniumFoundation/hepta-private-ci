# Forward-only observed-arm updates under calendar drift

Keep [the same public simulator](../direct_flight/PLAN.md), 126
training and 64 held unordered pairs, identical business outcome and
three profiles. The preceding [graph](../direct_flight_graph/PLAN.md)
revealed that same-date transfer responses can expose held direct
legs. This experiment restricts the date on which each response
becomes available. All dates share one known public database. No
claim of a blind benchmark or real host data.

## Frozen dates and information

Start from 2024-05-16. Evaluate May 17 through May 22 and May 24
through May 29 inclusive, strictly in date order. These twelve dates
were not queried in our earlier flight experiments. Do not query May
23 or 30, do not skip an empty date, never access future answers.
Use only the held ordered pair roster to index a 128 × 3 direct-support
bit table. One observation of a direct flight can prove enough seats
for several profiles. An accepted direct search determines all three
profile bits for that ordered pair. A transfer search only provides
positive facts for its observed same-day legs. No valid inference of
absence from a missing transfer return. Project each individual leg by
the same rules as in the earlier graph. Keep neither prices nor flight
identifiers in state. The initial support table comes only from one
transfer call on each of the 252 directed training pairs on May 16.

Order 384 requests each day by SHA256 of compact UTF-8 JSON
`["forward-flight-v1",date,origin,destination,profile_index]`.
Schedule 48 rounds of eight different requests in that order.
Cells share the same root table before a round. Apply updates only
after every choice in a round. Merge observations order-independently.
Direct searches replace the three bits, and a transfer adds only
certified positive bits. Require all same-round full observations to
agree and any same-day positives to be consistent with full evidence.
No decay across days, including the gap. Charge historical setup each
time a policy independently requires it.

## Policies

* Primary online. Initialize on May 16. Choose direct exactly if the
  current bit is positive, otherwise transfer. Update only from each
  selected response. No labels, independent verifier, alternate call
  or daily training responses can inform this trajectory.
* Frozen. Keep the May 16 table unchanged through the entire horizon.
* Day-lag. Use the previous evaluated day's training table, with May
  16 for the first day. No refresh for the unused final day. Never
  consult held responses for this policy.
* Same-day. Pay for the 252 training transfer calls each day before
  the first held request of that day. No held updates.
* Independent fixed direct, fixed transfer and two-call union as
  references. Never forecast prices by inspecting the inventory.

Generate the online trajectory using actual chosen calls and no other
queries after initialization. Freeze the aggregate trajectory digest,
state transitions and wire ledger before obtaining counterfactual
scores. Recreate it and check the lock before the other comparisons.
Then run both tools and a separate inventory join to check all held
business outcomes. Verify every selected response including its
candidate fingerprint, counts and scan work. Retain all unserviceable
requests. Repeat with reversal of the evaluator call order, and
reverse the update reduction order when rebuilding the trajectory.
No outcome-dependent changes or extra feature channels.

## Scoring, charges and scope

Report per day and overall minimum-fare and any-feasible rates,
queries for initialization, refresh and serving, inventory scans,
each policy's worst unordered pair outcomes, distribution of paired
net and raw differences, count of pairs harmed and the lower tenth
percentile. Report worst differences both over all groups and groups
with service, and the number of unserviceable pairs. Compute net
utility as correct minima minus .10 times all policy calls, allocating
daily shared refresh costs equally across endpoint groups. Also report
the per-call break-even fee, ignoring communications, against same-day
refresh. Show total and per-date bit additions/removals, choice changes
and cold-start costs. Use 20,000 paired 64-group bootstrap samples,
default_rng seed 1906401 with two-sided 95% percentile intervals.
Primary success requires positive lower net endpoints versus fixed
transfer, frozen and same-day, with no unordered pair harmed against
fixed transfer. This is descriptive on one shared schedule.

## Logical communications

Use eight logical cells with a root in cell zero. Pre-share codebook,
schedule and packet format. A table has 48 bytes. Initial and daily
training tables pool seven complete local bitmaps by OR and broadcast
one per remote cell. Online each non-root transmits a canonical list
of two-byte facts after every round including empty lists. Broadcast
the new 48-byte table to all peers after every round. Use the graph's
47-byte header and 39-byte receipt on every one-way logical message,
binding the phase, date and round to the schedule digest. Account
for the last round, headers, receipts and occupied bytes. Reconstruct
each payload at the receiver. Count traffic and scans separately from
utility. Local wall and CPU include actual searches, projection,
serialization and verification. Distinguish incremental operations
from offline evaluator work. There is no real network, new language
model teacher, booking or monetary settlement.
