# Visible retries and incremental budgets

A first valid itinerary may be overpriced. No permitted trigger peeks
at an alternate result in that case. On a failed primary, one opposite
call is enough to determine whether service is possible. If feasible,
that second answer is necessarily a minimum by the two-action task
definition. Each such retry therefore adds exactly one immediate
success. Any other gain or loss comes from a change in the later
primary trajectory. When secondary evidence is isolated, the induction
over batch boundaries is exact. Primary actions, evidence merges,
primary scans, fees for publication and all future state are unchanged.
The additional queries can then be attributed without a model of the
counterfactual trajectory. When secondary evidence is merged the
full path must be rerun.

Let h be total success gain relative to the same-period no-retry
path, c the number of second calls, b the change in inter-cell bytes
and r the number of rounds with at least one second call. Assuming
the eight cells wait for the round's slowest call, charge a hypothetical
constant penalty t per affected batch, not per retry. This abstracts
from unequal search times, queueing and overlap with other work.
At query fee p and byte fee w, the exact condition for positive gain is

    p c + w b + t r < h.

The inequality is strict. For c positive, the price supremum at
nominal traffic and zero delay is (10000 h − b)/(10000 c). At p=.10
and w=.0001 the delay supremum is (10000 h − 1000 c − b)/(10000 r)
for r positive. Nonpositive suprema allow no positive gain at a
nonnegative fee. Analogously if b is positive, w must be below
(h − p c − t r)/b. A negative b reverses the inequality and zero b
eliminates it. Use exact integer ledgers summed across placements
for the mean test. A pooled break-even is not a guarantee on the
worst deployment. All paths pay for 252 warm-up calls, 4,608 primary
calls and 3,080 startup bytes, except the separate two-call reference
which has no warm-up or communication. A hypothetical local tool
fee does not measure an external service charge.

Each cell first freezes its profile triple and primary action. All
eight primary searches are collected. The retry predicate sees only
the frozen local inputs and the validity of that selected response.
The three policies are nested conditional on the same input, but
their trajectories can differ in merged mode. All updates follow the
last search in the batch. Records are projected with the same clock
and completeness rules as the single-query benchmark. These tests
operate only on the pinned public simulator.
