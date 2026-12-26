# A paid route that can reopen after a change

Continue the [same paid-history model](../direct_flight_inherit/README.md).
The root and scheduler know only the gate and the outcomes
of paid attempts. A successfully gated singleton constitutes an
eligible opportunity. Never use an unpurchased result to change
a decision. The gate always has probability one half and is
independent across deployments. Conditional singleton success
is one half for independent answers or one for persistent
within-deployment conditions. Keep the previously simulated
two-byte opening, 30-unit reserve, 11-unit answer, three quote
policies, both roles, old placement and sixteen shuffled placements.
No actual new network observations or customers enter.

## Changes and price

Compare both stationary mechanisms and a single change between
them in either direction after every possible deployment.
Use actual order, reversed order and 1, 2, 4 and 8 copies of the
same gross amounts with fresh conditional draws. Keep order
effects separate from a change in the latent mechanism.
Report the maximum regret over these changes against a comparator
that knows which law applies and can act only after an open gate.
It does not see realized future outcomes. Hold the horizon fixed
for comparison. A best interval chosen afterward is only a
diagnostic.

Compare stopping forever after a paid singleton failure, never
purchasing singletons, always continuing, the normalized count
readout, and a reopening after d eligible positions counted
from failure, d in 2, 3, 4, 6, 8, 12 and 16. Such rules buy
at the next eligible position following success, and skip d−1
eligible positions following failure. Include d=1 through the
always-continue control. Never reset this counter on a new
deployment. Each successful query still pays the same charge.
No current or future gross amount is visible. Report attempts,
expected gain, missed persistent opportunities, first reopening
probability and conditional delay to the first successful
purchase after switching from independent to persistent.
Include cases with no later eligible opportunities. No delay
guarantee is claimed in wall time or deployment counts.

## Limits

Prove a minimum number of probes under a pathwise deadline in
eligible positions with and without the additional constraint
to continue after every success. Show when the renewal rule
attains the bound. Derive finite-horizon separation between
observationally identical paths and an order-specific payoff.
Also report a horizon-aware conservative interval chosen from a
bound on missed persistent successes versus spending under
independence, before examining the observed costs. Use the
smallest listed d minimizing 5(2+2K/(d+1))+4(d−1) with K the
public total deployment count. Include all state handoff bytes
for the finite counter bundled with simulated opening eligibility,
and state any assumptions needed to keep an autonomous schedule.
