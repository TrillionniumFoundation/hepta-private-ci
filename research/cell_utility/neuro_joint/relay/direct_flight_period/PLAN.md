# Can yesterday's evidence choose today's synchronization period?

Use the [fixed delay comparison](../direct_flight_delay/PLAN.md) roster,
same 16 assignment seeds and original order, original warm-up, 48
rounds per day and only the global topology. Equal one-call serving,
no cached discounts. The fixed K=4 and K=1 results are already known.
This is an exploratory control experiment on a public historical
simulator. User permutations are logical placements of requests.
No real teachers or external confirmations.

## Actions and feedback

Choose a single K in 8, 1, 2, 4, 12, 16, 24, 48 before each day.
Use this priority order for equal scores and K=8 at cold start.
Initialize the first day from the published warm-up table. Carry only
the chosen policy's end-of-day table to the next evaluated date.
The local provisional and global publication rules remain unchanged.
All K divide 48, so terminal publication each day produces a common
next state. Never decide using current outcomes or future requests.

1. Fixed K on its own entire path for all eight periods. K=4 is an
   exposed prior sensitivity winner. Include K=1 and K=8 as anchors,
   and private learning without exchange.
2. Chosen-only. Each remote sends a single daily feasible-result
   count in 0 through 48. The root also knows its own count and the
   actual wire size. Use only this observable proxy minus the daily
   protocol bytes at .0001 per byte. Among periods with no accepted
   observation take the first in priority order. Once each has an
   observation use highest exact mean. No cheapest-price labels,
   alternatives, verification calls or other period feedback.
   Recompute this selection using only the selected-arm transcript.
3. Verified leader. Start all eight shadow alternatives each day from
   the deployed morning state. Compute each day's relative minimum-fare
   gains on the union of disagreement requests, at most one extra
   action per differing request. Never give an observed action to a
   path that did not select it. Score a period by cumulative daily
   relative gains versus K=1 minus differences in deployment wire
   cost at .0001 per byte. The common unknown successes cancel.
   Select the leader using only accepted previous days. The deployed
   history is independent of any shadow ending state.
4. Previous-day verified. Same acquisition but retain only the most
   recent usable report. Also compute the chosen-only and verified
   leader variants with delayed, dropped and stale observations below.

## Expiry, missing observations and fees

The standard next-evaluated-day report has a 30-calendar-day life from
its observation. A delayed variant arrives on the second subsequent
evaluated day, expires after three calendar days, and can be used at
age exactly three. A missing variant drops reports from one-based
observation days 3, 6, 9 and 12. A stale control arrives two evaluated
days later but expires after one calendar day. It must never use a
report. Older eligible observations fall out when expired, before
selection. The gap over May 23 counts as real calendar time. Missing
or expired signals are never filled with scores or assumed zeros.
Charge all acquisition attempts including delayed, dropped, expired
and final unused signals. Track arrivals, discards, usable histories
and choices. The lag pertains to the scalar evaluation signals. It
does not alter the daily update of the deployed evidence table.

All adaptive policies pay seven acknowledged one-byte commands each
day including day one. Charge five framing and receipt bytes per
message. Chosen-only policies also pay seven acknowledged daily
single-byte count reports. Verified policies instead require each
non-root's complete day report in fixed public order. Charge one
acknowledged frame per peer with four bytes of minimum price (or a
missing marker), one byte of observation count and two bytes per
observed endpoint record for each of 48 selected queries. The extra
tool calls are made by the central verifier on the same immutable
public simulator. No additional permission or transfer is assumed
for them. Count .10 per physical tool call, .0001 per wire byte and
the common 3,080 initialization and connection bytes. Actual transport
is a logical accounting model. Report CPU, scans and the offline
double-query reference separately.

## Tests

Lock code before running. First generate and freeze the controller
trajectories without opening complete scores or the prior delay results.
Then verify them against a fresh full-pair lookup and the already
published fixed-period controls. Check actual selected observations,
next states, fees, assignments, reports, unobservable-label cancellation
and all delayed histories. Repeat with reversed reduction order.
Show the cost of extra labels and communication separately. Distinguish
one-day alternatives evaluated from the chosen state from fixed-period
policies on their own histories. For each path show net differences
to private, K=1, K=4 and K=8, worst assignments and group-level harm.
The verified leader must beat the chosen-only control and all four
anchors in mean net across 16 permuted assignments, be nonnegative
against private in all of them and never access an unripe report.
The other variants are controls. No tuning or automatic publication
based on these outcomes.

The simulator harness can memoize an identical public (request, action)
across the many policy replicas once that action was actually requested.
Publish both the number of such distinct mock calls and the per-policy
work before this harness shortcut. No policy gets a cached fee discount
or can inspect the memo table. Exclude the full pair evaluator until
the selective trajectory has been frozen.
