# Can the useful fallback withstand new arrival sequences under a shared cap?

Re-evaluate the [empty-result retry](../direct_flight_retry/PLAN.md)
without retuning it across the 16 nonoriginal [arrival orders](../direct_flight_arrival/PLAN.md),
the four previous endpoint placements within each order, and both
route roles. K=4 throughout, 48 synchronized rounds per day with
local provisional state, ordinary suppression and daily final merge.
Include the previous order as a separate old check for each placement.
All dates, outcomes and order perturbations have been examined before.
No independent new dataset or assumption of exchangeable arrivals.

## Policies and common budget

Charge each actual primary and additional search at .10, each
inter-cell byte at .0001, including 252 warm-up calls and 3,080 common
startup bytes. No charges for unspent rights. Every additional action
is an opposite search only after an empty primary. Merge both responses
before updating. No feasibility-price checks on nonempty responses.
Use the frozen primary inputs and the same Python trigger as before.

1. Original no-retry K=4 baseline.
2. Original conditional merged trigger, no extra cap. It pays for all
   retries. Its prior performance is already known in the old order.
3. One extra search per cell per date, no carryover. At most 96 extra
   searches over 12 dates, no new communication. Compare conditional,
   direct-only, and first-empty regardless of support under precisely
   this cap. No future request or future expense can enter selection.

Primary hypothesis is capped conditional. Require a strictly positive
mean against baseline, capped direct-only and capped first-empty on
each roster, a strictly positive average over the four placements
versus baseline on each of the 16 orders, and a positive mean versus
baseline when dropping any single date's booked differences. The
uncapped controller is an exposed cost comparator. Report old and
new separately. All use identical ex-ante rights within the capped
set. Actual expenditure can vary by decisions and available cases.

## Measurements

Freeze selected transcripts before paired scoring. Validate the
original order against the previous baseline and uncapped paths.
Recompute all new attempts from past outcomes and counters, verify
the daily caps and the correct response timing. Record paid retries,
barrier delays, scans, success gains on retries, subsequent changes
in primary success, hits beyond the one-action ceiling, publication
bytes, group harm and the worst placement. Compare orders with
their four placements grouped. Give incremental costs under fees of
.05, .10 and .20 per call and the linear joint per-call, extra-byte
and delayed-round break-even relative to the no-retry path. A
successful price-change threshold assumes the fixed policy and does
not retrain a policy at each price. Also report discrepancies to the
uncapped path. Verify reverse reductions. Disclose harness reuse and
measure actual simulation calls, CPU and wall time separately.
