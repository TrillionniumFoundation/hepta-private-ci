# Reweight pilot counts on flight dates outside the reservation replay

## Public test population

Use the direct_cancel_read pinned τ² public simulator, same
333 pilot accounts, eight owners, arbitrary clock, exact
period categories and read-only methods. Do not train on any
held account status. Verify the entire reservation itinerary
set using one detail read per reservation. Exclude its union
from the catalogue of all flight-number/date keys. Prior
metadata inspection found 9,000 catalogue keys, 3,448 booked
keys and 5,552 remaining keys. No new flight number is
available relative to all bookings. All thirty dates are
represented among the remaining keys.

Classify the public flight status of each remaining key once
per scenario into departed, neither, or airline cancellation.
This removes private reservation details and business eligibility
from the scored target. It changes the task. It cannot establish
transfer of the three-way business recommendation. No simulated
action is executed. Do not publish individual statuses, keys
or queries.

The earlier direct_flight series loaded the inventory and
examined availability for route pricing. Other uses of the
same public database may also overlap. The reservation replay
excluded these keys as training examples by construction.
Only metadata and earlier training summaries were used to
design this test. It is an additional key-disjoint challenge
in a reused simulator, with no claim of independent users or
a never-opened archive. Keep the previous observed shift in
booked data as a diagnostic motivating this experiment.

## Fixed treatment

Fit the identical full, 0 and 1 pilot panels from
direct_cancel_graph. Test all remaining keys in full.
In each numeric panel test every remaining key on that
hashed number side, trained only on the opposite side.
Fix receiver assignment by the first byte modulo eight
of SHA256 over UTF-8 "shift8-owner/" plus flight number.
Fix the within-receiver order by SHA256 over UTF-8
"shift8-order/" plus number, slash and date, ties by key.
Also run its exact reverse. Reset all states between orders
and panels. Counts are deduplicated within each pilot Cell.
Each new key appears once per panel and is never in a pilot.
There is one paid observation after each forecast. Never
reuse another panel's observations.

On each period row with pilot counts c initialize
p = (c + 1) / (sum(c) + 3). Retain its original strength or
cap effective strength at 8 or 32. At each new batch use
the current effective mass plus all newly visible counts.
Count actual local outcomes immediately and deliver external
cumulative counts via the existing healthy eight-round binary
tree. Keep the terminal exchange if scheduled. Exhausted
receivers must participate. Compare all six deployments,
crossing isolated, ring and dense pilot with local-only and
synchronized online updates.

Test a closed-form posterior, an exactly equivalent simplex
Brier gradient step, and the natural categorical cross-entropy
step. Check the equalities on each batch. Compare ordinary
cross-entropy gradients in logit coordinates with the same
step denominator and identical information. Round all displayed
distributions once to Q18 by the existing largest-remainder
rule. Also report a no-learning calendar control. For the
ordinary gradient retain float64 state internally.

## Prices and decision

The declared primary candidate is the ring pilot with eight-round
exchange and capped strength 8. Require strictly positive total
net unhalved Brier reduction against every original-strength
count baseline in all eight scenarios. These are full, combined,
and each disjoint-number side in each order. Ties fail.
Charge 1/100000 per serialized application byte. Count 1/10
per read of a detail or status when presenting total costs.
Charge the common pilot census of 2,000 details and the pilot
status reads once per independent panel, and one outcome read
per tested key. Compare at zero byte price and equal charges
as well. Report direct comparisons to the identical deployment
at original strength and 32, other candidates, calendar and
the ordinary gradient. Calendar is tested on the common paid
stream, with a separate read-free hypothetical tariff when
all scheduled requests are provided and no feedback is owed.
No new winner may replace the primary.
Report each period, each receiver and previous-exchange versus
cold-start contributions separately. A retrospective fixed
oracle may not update from unavailable observations.

Test empty periods, absent observations, normalization, staggered
batch arrival and extreme count ratios on synthetic data.
Freeze the public key census and training before any status
queries on the remaining keys. Lock all prequential decisions
and receipts before independent read-only scoring. Require two
archive traversals to agree. Include implementation timing but
do not infer network, device or general model speedup.
