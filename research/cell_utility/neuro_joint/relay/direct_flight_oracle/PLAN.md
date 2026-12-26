# Reachable daily state graph and a hindsight bound

Use the same 12 observed dates and eight global synchronization periods
as the [online period controller](../direct_flight_period/PLAN.md),
the same 17 placements and constant initialization. Consider all 8^12
complete schedules, including ones chosen with full outcome knowledge.
The adaptive period experiment already suggested that nonterminal
morning states may coincide because its memoized daily computations
equaled 17 × 12 × 9, including the private comparator. Test this
directly. No fresh statistical claim and no application of hindsight
choices to a real online learner.

## State and verification

At each day boundary all eight global participants have one common
384-bit published support table. Provisional updates have been
reconciled. Day-local suppression and validation evidence reset.
Fix inventory, date, request assignments, and protocol. Test the
Markov property in this finite setting by merging equal morning tables,
enumerating all eight periods for each reachable node, and counting
the multiplicity of complete prefixes. Check terminal states as well,
although there is no further decision after day twelve. Recompute
forward maxima and backward dynamic-program values independently.
Compare fixed schedules with the older scores and replay all recorded
adaptive choices on the graph. Include a small exhaustive branching
example that disproves unconditional state invariance and explicitly
tests non-greedy scheduling.

Use a 64-node per-day per-placement limit and at most 4,096 retained
transitions per placement. If exceeded, report truncation, count
pruned prefixes, lower bound from retained complete schedules and
upper bound from each omitted prefix followed by perfect attainable
daily service and the minimum 70 synchronization bytes per day.
Show the resulting rigorous objective interval, never present a
truncated graph as exact. Keep canonical tie order from the controller.

## Metrics

Report the maximum minimum-fare successes minus .10 per required
deployment call and additional wire fees of 0, .0001 and .001 per
byte separately. Include setup bytes and extra day-end publication,
while excluding controller choice, observation and audit overhead from
the ideal schedule. Compare with separate private learning, fixed K=1,
K=4 and the best finite-horizon fixed K, and the actual charged verified
leader. Report the maximum extra acquisition fee the hindsight schedule
could afford at each rate, including the impact of seven daily one-byte
acknowledged commands. Compare to actual signal costs without calling
that an achievable online policy. Keep the original placement separate
and report worst and average across the 16 permutations.

Show the canonical optimum's number of harmed groups, motion in raw
success and net group value versus private, and worst group. If there
are tied optima, bound harm by computing each group's exact minimum
and maximum over optimal continuations, explicitly distinguishing
coordinate-wise extrema from jointly attainable counts. Re-run with
reversed reduction order, checking stable non-clock aggregates and
separate wall time, CPU, mock calls and simulated transitions.
