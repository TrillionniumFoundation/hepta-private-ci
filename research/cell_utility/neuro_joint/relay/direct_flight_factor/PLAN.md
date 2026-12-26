# Does publishing paid direct checks help beyond local use?

Use the [shared daily right](../direct_flight_shared/PLAN.md)
first-eligible E or P policy on its two route sets, 16 perturbed
arrival orders and four placements per order, keeping the old order
apart. K=4, same costs, same quotas and same public, read-only
simulation. The first comparison has already been inspected.
This post hoc study isolates the causal role of visibility within
the simulator. There are no new independent rota or human samples.

## Common actions and one treatment

A P purchase observes the direct answer after a feasible transfer
with nonzero support. The immediate answer always uses the better
fare, with ties keeping the first. Only further use of its direct
support facts changes. The first answers and E purchases follow
the earlier rule and always feed public support. A P right is spent
whether or not the direct reply is valid. Keep one shared right
per endpoint per date. Never propagate a private P record through
an ordinary upload unless another paid, publishable observation
independently supplies it. Always charge the resulting actual
workflow, including indirect changes in E, P and first requests.

Test a 2 by 2 design. The first bit enables private use immediately
through the end of the current four-round interval. The second
enables publication at the next boundary through the ordinary
channel, which then includes the publisher as well. Disabled
immediate use cannot influence its endpoint's next choice until
the boundary. Disabled publication erases this interval's private
P records at the boundary.

* 00 reproduces the isolated P trace, 11 the merged P trace.
* 01 transmits at the next boundary, with local decisions using
  only ordinary support until then.
* 10 uses the direct facts privately until the boundary only.
* Day is an additional strong control. Keep each P mask available
  to its buyer for the entire remainder of the current date.
  Never publish P directly. Discard private observations overnight.

All nonprivate updates still receive the usual K=4 communication.
The day control forbids forwarding P, not ordinary evidence. Thus
it has zero new direct P transmissions, while its total wire cost
can still change. Never provide another endpoint's private view.

## Evaluation

Freeze selected trace summaries before independent paired prices.
Repeat reverse reductions. Verify the 00 and 11 paths against the
prior purchase transcripts. Record immediate E and P gain, changes
in later primary hits, spending, inventory sweeps, delayed batches,
actual wire and harm by route group. Report the four simple effects,
interaction and equal-order Shapley decomposition of the 11 vs 00
effect for these two binary interventions. Also compare 11 directly
against Day. Trace the first disagreement between 11 and Day,
separating changed action, purchase, and visibility-only differences.
Identify whether the first changed decision used a P observation
from a different cell, including after a prior day. Leave unresolved
when multiple supporting observations prevent unique attribution.

Require a positive 11 minus Day mean on both rosters, at least 12/16
positive order means on each and a positive worst date-omission
margin, at call price .10 and byte price .0001. Give .05 and .20
call fee sensitivity, plus explicit per-sweep and waiting break-even.
Do not characterize the publication effect as purely cross-cell.
The treatment includes persistent support at the publisher.
