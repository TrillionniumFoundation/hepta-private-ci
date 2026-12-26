# Can the shared bitmap select K without telemetry?

Use the exact [reachable graph](../direct_flight_oracle/README.md),
the same 17 placements on this already inspected public trace and
the same unit fees 0.10 per query and 0.0001 per byte. Every participant
sees the published 384-bit state at the beginning and end of a day.
Recompute the next period locally at all eight peers without a leader,
a command, a price label, a feedback report or any additional bytes.
This assumes complete publications and a common public calendar.
Keep all existing synchronization messages and fees. A local copy of
the previous boundary table and scalar counters has a real memory
cost. Time the scheduling computation separately from the harness.

## Rule and controls

First day K=4 for all dynamic rules. Define h as the Hamming distance
of the most recently completed day's published tables. Consider a toy
persistence model in which each of h changed slots has one chance of
being useful tomorrow. The sender is a different cell with probability
7/8. Assume independent uniform observation and need rounds among 48,
a unit gain if prompt sharing changes a later decision, and ignore
content-dependent byte costs when choosing. The predicted opportunity
lost relative to K=1 is h × (7/8) × (K−1)/96. Choose the K minimizing
this loss plus 70 × (48/K) × .0001 in envelopes, using exact integer
comparisons and the earlier period priority. This is a proxy whose
assumptions are unverified. Score actual successes and all wire costs.
The primary rule considers all eight periods. Also test restriction to
K=4 or 8 and the same eight-period rule with a two-day lag.

Controls include the fixed periods, local-only, verified and chosen-only
feedback paths, a deterministic 4,8,2 cycle and a causal sham receiving
a uniformly indexed *earlier* report excluding the most recent one.
For this sham use an integer from the digest of
["stale-implicit-v1", replica, current date] modulo the number available
and use K=4 when there are none. Run replicas 0 through 15. Also report
the exact mean, minimum and maximum over all orders of the primary rule's
chosen periods on days two through twelve with day one fixed and the
same multiset. This last contrast uses future decisions. It is only a
timing diagnostic, never a deployable controller or a statistical test.

## Checks

Lock source before running and freeze decisions on selected outcomes
before scoring. Recompute every decision independently from past
published states. Verify next-day state equality at each attainable
branch using the previous oracle graph and quantify action, success,
wire and state differences on each date between K=1 and every K.
Show how much downstream value can be attributed to distinct next
states. If the one-state condition fails, stop the permutation
diagnostic and disclose the violation. Keep original placement separate.
Report mean, worst and number ahead over 16 permutations, group harm,
the hindsight ceiling and margins against K=4, charged feedback and
shams. Require the primary mean to beat fixed K=4, both charged controls,
mean causal sham and the same-frequency diagnostic, with no loss to
private on any placement. A deterministic tie or a fee saving without
net gain fails. Reverse the reduction order for independent replay.
