# Exact prefix funding with uncertain permission and check outcomes

The workload fixes each scheduled check, candidate order, charge
for each publication and final audit fee. Each check still costs
1000 units even if nobody grants permission. Choices are independent
across events. Values below are in units of .0001 score. Promises
concern the unchanged service and do not allow later cancellation.

## State compression

A state records the amount of pending collection by due date, the
largest current cumulative debit excess D reaching this pending
schedule, and a realizing choice prefix. Suppose two histories
have identical pending collection but different D. For any common
future response history they have identical future increments,
since eligibility, candidate order, charges and times are fixed.
Thus the smaller D cannot dominate for any *future* maximum.
Previously reached prefix maxima must be recorded before merging.

Within a batch, group responses by number g of successful grants.
For each g keep the largest authorization traffic H. A one-event
extension either keeps g unchanged or increments it by one, adding
the attempt and result bytes. There are at most n+1 entries after
processing n scheduled checks. Spending D increases through
invitation, tool and result charges to

    D' = D + 1000 n + H.

No income is available earlier. With immediate collection, D'
is a candidate maximum and the batch finishes at D'+(r−10000)g.
With later collection, the batch finishes at D'+rg and adds
10000g to the appropriate future due date. For fixed g all these
quantities are nondecreasing in H. Thus discarding smaller
communication totals with the same g is exact. The position of
the recorded peak is recovered by replaying its witness.

Publication adds the actual next charge after that batch. Each
collection subtracts only its own due amount. Final audit adds
its full fee before any post-audit or thirteenth-date collection.
The maximum over all reached prefixes is necessary by the
[one-path bound](../direct_flight_float/PROOF.md) and sufficient
for all responses under these workload assumptions. A maximizing
prefix can be extended by buyer declines since those remain
available independently. Replay the completed witness, check the
maximum and verify feasibility and failure one unit below it.
The largest final deficit can have a different witness.

With daily closing there are at most 9 pending states at a
common step, with next-date collection at most 9 × 9, with all
credits deferred at most 97, and with immediate collection one.
This uses at most eight scheduled purchases per service date.
If hidden bids or admissions can react to prior outcomes, a
pending revenue state alone need not be sufficient.

## Why two extreme histories do not suffice

Two dates with one successful-capable check apiece, 36 grant
bytes each, no other service charge, audit 42, r=8000 and same-day
closing give a minimal example in the cash model. If both fail
the maximum drawdown is 2114. If both succeed the maximum is 9036.
If the first fails and the second succeeds, the second reward
is owed before its collection. Drawdown reaches 10072. This is a
synthetic cash path, not an assertion of two price observations.

## What can be bounded before seeing a workload

Let P=3,642,408 bound visible service price traffic before audit.
Let Q=3,922,765 bound service and audit jointly, including mutually
exclusive suppressed reports. The [derivation](../direct_flight_float/PROOF.md)
also bounds check and grant traffic by K=96 × 1101. A success
already collected contributes r−10000 ≤ 0 beyond this charge.
Before audit, at most m successful awards can be waiting. After
audit, at most n remain pending. Thus the public bound is

    K + max(P + mr, Q + nr).

The (m,n) pairs are (0,0), (8,0), (16,8), (96,96) for immediate,
end of date, end of next date and after audit. This grant timing
bound can be much tighter than ignoring collections. It remains a
capacity envelope, not an estimate of the exact future workload.
Both calculations require honest charged service, the specified
settlement order and collection of successful purchases on time.
