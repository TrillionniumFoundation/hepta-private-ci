# Admission without using uncollected proceeds

All units are .0001 score. Every deployment is conditional on a
pre-agreed capacity for the incremental service. Let m be the number
of issued purchase requests, W the public price traffic and F the
complete combined audit fee, including notices for denied requests.
Require m ≤ 2 and W+F+13m ≤ 512. These are external commitments
needed for the theorem. Testing them on a recorded workload does
not supply a live mechanism to enforce them.

If starting balance B is below 512, do not open this service.
Otherwise hold 512 separately through audit. Every incoming remote
buyer request costs 13 bytes including acceptance or rejection and
its receipt. A local request costs zero. These charges and W+F use
only the hold. After service return the unused amount. A buyer may
withhold monetization consent after requesting. This does not remove
its own control record. For an admitted request the planned check
still runs and costs 1000 units even on a failed outcome or refusal.

## What to reserve for an admitted check

For a check let H be seller invitations and outcome messages beyond
the already reserved buyer control. A root buyer can contact seven
remotes and a remote winner, costing at most 7×13+5=96 bytes.
A remote buyer can contact six remote sellers plus the local root.
Its result exchange and a remote winner cost at most 6×13+10=88.
Let g in {0,1} indicate a paid success. For immediate collection
the largest additional drawdown is exactly 1000+H since a success
pays 10000 before the 8000 reward is due. For deferred collection
it is 1000+H+8000g until the next settlement. Maximize that number
over the visible ordered candidates and possible outcomes, or use
the uniform bound 1096 plus 8000 when delayed.

All buyer decisions in one batch precede that batch's results.
Because each request's replies vary independently, the sum of the
individual worst drawdowns is the exact required amount before
admitting the batch under this hold. Contributions to this amount
are consumable reservations, not new charges. After response,
charge the actual expenses and insert the dated future collection.
No pending amount is added to available cash. Induction preserves
nonnegative free cash on all exercised response paths, including
all refusals. The fixed quota uses floor((B−512)/uniform) slots
at opening, with no reuse. Refilling after settlement cannot make
a paid obligation disappear.

## Why two retrospective comparisons differ

Enumerate every subset of arrivals to serve on the realized,
all-accepting path. For the first upper bound, retain the 512
hold and test the exact per-batch worst drawdown before spending
on that subset. The best feasible count is an upper bound for
any policy obeying the same protection, since any realized path
chooses one of these subsets. A plan for the recorded path can
always deny all future arrivals after any unexpected outcome.
No policy knows whether future arrivals match that plan.

In the second comparison, pretend all costs and outcomes were
known in advance. Reconstruct actual buyer control, grants,
check, delivery, audit and collection order and apply the prefix
test without an upfront hold. Those constraints are weaker and
give a second upper bound. It cannot lend money against a later
credit. This exact-fee upper bound can be positive when the safe
protocol cannot open.

With at most two requests, the first-come rule using the exact
visible risk is count-optimal under the first bound. If the first
is inadmissible, no rule using that hold can admit it. If the
first is admitted and a second cannot be admitted, no different
two-admission prefix exists. This argument says nothing about
the cheapest single selection, a larger workload or the value of
a current failure. It does not assert superiority of a learned
priority.
