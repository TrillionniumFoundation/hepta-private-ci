# Paying for a price check after a successful transfer search

Use the locked K=4 [conditional merged retry](../direct_flight_retry/PLAN.md)
as the unchanged starting policy on both route rosters and the original
within-date order. Keep the original placement separate from the 16
shuffled cell assignments. We already know the historical paired task
and conditional retry feasibility, so this is an exploratory public
simulation. The comparison changes the price-check decision and the
answer delivered, without changing support state.

## Eligibility, history and resource limit

After all primary results of one round are known locally, only consider
a **feasible transfer** whose frozen directional support triple is
nonzero, meaning another profile has positive support. There is no
concurrent retry on that request. The ordinary empty-result logic and
all support updates are unchanged. Before reading the other result the
cell may purchase the direct action. Each cell gets at most one such
purchase per evaluated date, without carryover. This is at most 96
additional actions per deployment. The answer changes only for a
strictly lower valid price. The reward for one such change is exactly
one new minimum-fare hit, irrespective of the amount saved. A tie
or no valid direct reply is not an improvement. No extra inter-cell
traffic, no cross-cell history or unselected price labels. Do not
merge new direct observations into support. Paid evidence affects
only the local purchase history. Each cell sees only its own past
purchases that have completed before this round.

The primary rule uses Beta(1,1) pseudo-counts and buys when its mean
improvement probability exceeds the price per call expressed in
success units. This is a heuristic. Compare each of the following
at prices .05, .10 and .20, with .10 primary. Rerun decisions at
each price. Use exact integer comparisons, with strict inequality.

* Never buy. Also buy the first eligible case per cell per day.
* Shared-across-profile local Beta(1,1), Beta(1/2,1/2), Beta(1,9)
  and Beta(2,8). Include a local per-profile Beta(1,1) variant.
* Buy every eligible case, reporting separately where it exceeds the
  daily cap. This is a diagnostic control, not a capped policy.

No policy receives another's paid results. Report cell purchase,
improvement and candidate counts, cells with no observations, ranges
across placements and prior sensitivity. Do not infer independent
trials, a calibrated posterior or statistical significance from
repeated deterministic purchases. Show exact fee break-even on
frozen trajectories, counting all attempted price checks, with
extra latency rounds that would extend a previously undelayed batch.
Report time, calls, scans and one-call overage separately.

## Checks

Lock programs, then commit the selected purchases before independent
paired scoring. Confirm every base trajectory and byte total, including
conditional retry calls. Verify the exact immediate gain among purchased
cases, eligibility and per-day caps. During scoring only, count missed
opportunities outside the eligibility filter, opportunities missed
by the cap, and purchases a hindsight selector with the same cap
would actually need. Never give those labels to the online policy.
Check paid-only transcript recomputation, repeat in reverse reduction
and query order. Require the primary at .10 to exceed both never and
first-eligible mean net on each roster, with no loss against never in
any of the 16 placements. Keep failed priors and zero-purchase cases.
