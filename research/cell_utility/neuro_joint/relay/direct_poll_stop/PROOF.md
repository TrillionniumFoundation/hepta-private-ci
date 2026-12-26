# Paid stopping rules on a fixed online prefix

All three families start with the same prior, emit the same global
proposal and use the same priority until permanently retiring to o4.
A time trigger is known before its last action. A response trigger
uses the complete set of answers charged to the current proposal,
before its assignment is committed. No reporting occurs after
retirement except to drain the outstanding queue. The last planned
assignment has no subscription, and a fifth override never opens a new
subscription. Opportunities after that point cannot change the route.

## A shared spending guard

With n pending tickets let P(0)=0 and P(n) be two plus the largest
encoded payload size for k available answers among n, over 0<=k<=n.
Each assignment and query command takes one byte since the session
has at most 68 dispatches. The two bytes of P are a command or drain
and a response count. For fixed k the quantity binom(n,k) times 2^k
does not decrease with n. Thus the maximum payload and P are
nondecreasing, including the step from zero. Let Q be the sum of
P over the three current pending counts. One decision can poll at
most once per nonempty teacher. The actual extra price is at most Q.
The updated counts can only decrease, followed by at most one new
subscription to one teacher. A subsequent immediate drain therefore
costs at most

    Q + max_i ( P(n_i+1) − P(n_i) ).

The guard checks paid bytes plus Q plus this reserve against 220.
It checks paid serial decision rounds plus the number of initially
nonempty teachers against 96. It is conservative even on the final
planned ticket, and the same reservation is applied to all policies.
If the check fails, stop before any new poll. The previous reserve
covers every outstanding reply. Induction from an empty queue proves
the two caps. A guard stop cannot remove the preceding subscription.
A planned stop knows it does not require that subscription and gets
the more favorable price. A separate run disables only this guard.
Even that run has a finite bound of 201 decision polls and 5 overrides
in a 68-call session.

## Replaying many policies without giving them the future

Until a rule stops, its queried observations and proposals equal the
original descending-upper-endpoint path. Induct on dispatch number.
The check before the current assignment uses only the previously paid
costs and the outstanding counts. Each query result and the resulting
next query are then the same on this common prefix. A reply threshold
uses only cumulative paid o4 successes and failures as of that point.
If reached, the current assignment and all later ones go to o4 with
no subscription. If not, the proposed action is committed. When the
next step is a known fixed stop, suppressing the last subscription
cannot change any prior decision or later forced fallback.

Thus prefix replay may store, for each dispatch, the spent decision
fees, number of rounds, pending drain cost before and after the proposed
subscription, cumulative o4 success margin and override count. A
candidate observes only its first trigger on the prefix before its
guard, planned horizon or lifetime expires. No point after this stop
can change that action. Terminal labels do not enter the trigger or
the score forecasts. For permanent failure the full replay uses
synthetic inactive tail labels solely to project the polling prefix.
Actual billing uses a drain and empty count for each nonempty teacher.
The synthesis cannot create a successful reply or a training label.

A separate streaming simulator evaluates candidates one at a time on
synthetic traces with actual packet encoding. Finite-delay coverage uses
the earlier common-prefix partition. Because all decisions, answers
and partial fees are constant on each segment, every retirement and
its costs are constant there as well.

## Fitting and retrospective bounds

For each budget and price sum training scores over the two disjoint
groups and five delay settings, maximizing integer milli-units. Each
request is counted once per setting. Resolve ties in the planned
cost, override and index order. The archive-level warm prior contains
both training groups. Single-group fits are a sensitivity check, not
independent folds. The verified action schedules include every candidate
so that the retrospective per-lag maximum over the union of 207 named
entries can be reported separately. Duplicate rules and duplicate
paths reduce effective diversity. The bound cannot authorize a deployed
rule to choose based on held outcomes or unknown delay.
