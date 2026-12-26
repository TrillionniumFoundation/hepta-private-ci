# Do success bits change the five-slot decisions?

Keep the immutable releases, teacher order, warm priors, both global
and keyed updates, and the nonrefunding per-domain reserve of six in
the [five-slot study](../direct_five_slots/PLAN.md). Hold offsets at
zero. Compare zero, 60, 600 and 3600 seconds of added lag and
permanent loss, preserving the complete original selection stream.

At dispatch, a receiver in the first scenario knows which chosen
requests have returned but not their outcomes. Given all previously
purchased bits, bound each teacher's mean by completing unseen
returned bits with zeros or ones. Test whether the selected action
is uniquely determined by the intervals, respecting deterministic
ties and the spent counter. Buy a bit only when the next decision
is ambiguous. Compare earliest and latest unresolved bit first.
Compute an exact hindsight lower bound per dispatch by counting
the smallest bit certificate against every hidden returned-bit
completion. Exhaustively verify the criterion and lower bound on
small weighted cases. A response consumed at a later dispatch
cannot be counted earlier. Freeze actual paid choices before
outcome analysis. Count queries made after the counter fills,
unused reports, and how many selected bits matter to at least
one action in an individual label-flip counterfactual.

Use the second scenario to charge readiness. Compare full push at
two bytes per report, active pull at two request and two reply
bytes per purchased bit, and pull when the receiver must also
obtain a two-byte ready message per available result. Report a
one-byte ordered readiness flag control if request identity is
supplied externally. Include all normal late traffic, attempts
lost forever, task keys and dispatch metadata as separate costs.
Also account for a stopped subscription after the fifth override.
Distinguish a free shared schedule from an operationally unknown
one, a favorable retrospective witness from a real causally queried
policy, and timing estimates from actual message transmission.

Before evaluating the actual labels, use timestamps alone to bound
the number of feedback-independent dispatches at the start of
each domain. In particular, test if the retail reserve fills before
the first report could arrive even with no extra delay. This is a
test of model update utility in the reused public logs, not a
claim of independent generalization.
