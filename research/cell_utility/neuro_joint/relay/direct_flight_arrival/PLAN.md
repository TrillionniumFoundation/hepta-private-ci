# Change the arrival process before judging a timing gain

Previously [boundary-only feedback](../direct_flight_implicit/README.md)
improved over K=4 in 12 of 16 logical assignments. All 12 additional
successes came from May 28. Those assignments permuted only the eight
cells inside each round. Arrival time was held fixed. Test sensitivity
to completely rearranging the 384 arrivals within each date on the same
already studied static public simulator, retaining the inventory, warm-up,
costs, number of cells and calendar. No new independent flight labels,
live users or assumptions of exchangeability for real-world arrivals.

## Crossed comparison

Create 16 orders indexed j from 0 through 15, sorting each date by the
existing hex digest of ["flight-arrival-v1", j, day, origin, dest, profile].
Disallow any tie or any order identical to the previous schedule. Each
order uses four endpoint placements, the unpermuted slots and user
seeds 0, 1 and 2 from the prior assignment test. Those placements change
only the endpoint after the order has fixed the round. Include the old
arrival order separately for those four placements and check old values
against locked reports. Preserve actual calls and publication accounting.

Use exactly the deployed private, global K=1, 2, 4, 8, 12, 24, the
prior daily change-count controller with first day K=4, its two-day lag
control, the within-day 4→change-count controller, its delayed morning
control and the fixed 4→8. Each policy uses its own realized state,
with no recovery of other policies' state or outcomes. Record whether
the earlier observation of a common day boundary holds on these paths.
These finite comparisons give no new upper bound over every schedule.
Observe only actual requests, allowing the harness to reuse a requested
action among replicas without giving a deployment a fee discount. Lock
choices and realized ledgers before querying both actions for scoring.
Run both orders of evidence reduction. Count logical charges separately
from physical queries and simulation time.

## Criteria

A single arrival order is one sensitivity case. Average the four coupled
placements inside each case, then compare totals across the 16 cases.
Show overall mean, minimum, maximum, wins and ties relative to K=4 and
private, and the day contributions, aggregate count of hurt groups and
worst assignment. Also compare the daily and midday controllers to their
delayed controls and fixed alternatives. The daily controller's original
timing advantage survives only if its mean beats K=4 and its own lagged
control, the mean beats K=4 on at least 12 of 16 orders, it stays at least
even with private on every order average, and omitting any one date's
booked contributions leaves a positive overall margin against K=4.
Keep subsequent actions fixed in that diagnostic. Apply the same rule
to the within-day controller, using its own lagged control. These gates
only assess this finite set of perturbations. Do not infer a population
p-value, a realistic traffic model or new task accuracy.
