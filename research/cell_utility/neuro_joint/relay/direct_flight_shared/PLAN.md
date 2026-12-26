# One shared daily right for empty results and lower direct fares

Fix the same previously inspected 16 arrival permutations with 4
placements each and two route rosters as the [empty-result
study](../direct_flight_retry_order/PLAN.md). Keep the old order
apart. K=4, 252 warm-up calls, 3,080 warm-up bytes, 12 days and
4,608 first calls. No live service. Price is .10 per query and
.0001 per inter-cell byte. Reprice the fixed paths at .05 and .20.
Hold all other routing and synchronization rules fixed.

## Eligible requests

Freeze the directional three-bit direct support mask m per cell
before first searches of each round. Use only the chosen response.
If m is zero no further search is allowed. Otherwise two disjoint
opportunities exist.

* E is an empty primary result. Search the opposite arm, return a
  feasible result if any, and merge the response into support.
* P is a feasible transfer primary. Search direct and switch only
  to a strictly cheaper feasible answer. In the isolated version
  do not update support with this extra response. In the merged
  version also publish its direct facts. The local caller can use
  its own direct response immediately after the round.

No price check of a valid direct primary in this study. No rule
can issue both E and P on a single request. A purchase consumes a
right even if it fails to improve. Unspent rights expire daily.

## Arms

Use a single right per endpoint per date unless stated otherwise.

1. Baseline no purchases, and E only. Reproduce the two earlier
   paths. P only with isolated and merged evidence.
2. Shared first eligible E or P, with isolated and merged P.
   Primary is the merged arm. No future priority or lookahead.
3. A deterministic preallocation control buys only E if cell index
   plus day index is even, otherwise only P. Include the opposite
   parity. Both merge P evidence. They have the same total rights.
4. Exposed higher-budget control with a distinct daily right for
   each of E and P on every endpoint. Include isolated and merged
   P. The total cap doubles from 96 to 192. Never credit a higher
   cap to the single-right arms.

## Scoring

Freeze selected paths before independent paired scoring, repeat both
reduction orders. Track immediate E and P gains, later change in
first-response hits, transmitted bytes, scan count, calls, extra
waiting batches, cell-days using both rights and group harm. Include
costs of all issued calls, regardless of reward. Check selected
price gains from paired stock. Compare matched trajectories when
possible. Use equal-weight means within each new order and across
the 16 orders. Report the old order separately, each roster
separately, and leave-one-date booked margins.

Require primary mean net to strictly beat E only, both P only
variants, both parity controls and no purchases on each roster,
and a positive mean difference versus E only in at least 12 of
16 orders. Require positive booked margin versus E only when
dropping any one date. Test separately whether merging paid P
evidence strictly beats isolation, and whether a second right
pays at all. Compare against the earlier one-action family only
as a restricted raw-hit reference. Do not treat repeated inventory,
arrivals, assignment seeds or hindsight as independent evidence.
