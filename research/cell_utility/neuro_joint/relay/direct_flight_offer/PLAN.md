# How much of a cheaper purchase can be attributed to an offer?

Start from [the previous price gate](../direct_flight_witness/PLAN.md),
its own exact K=4 service and [full-ordinal transport](../direct_flight_carry/PLAN.md).
Keep the two rosters, initial placement separate, and all 16
reassignments. This replay studies allocation of the already
observed incremental gain among eight eligible price publishers.
It does not remove an endpoint from search, remove a user's own
requests, or alter support computation. Those interventions could
change the underlying history. Never count repeated placements of
the same query as independent savings.

## Recompute choices for all 256 publisher subsets

All endpoints still serve the same base traffic, receive published
prices and retain their own earlier legs. Only the subset may send
remote price hints. Include the root in this restriction. Derive
the local proposals using exactly the paid earlier responses. Each
subset must recompute the improvement over its **own** earlier public
minimum, including alternatives suppressed by a different publisher.
Charge a personalized reply against that endpoint's actual proposal.
Apply the same synchronous expiry and full-ordinal protocol. Optional
empty price blocks cost nothing. The support baseline stays fixed.

A buyer still has one final extra transfer check per endpoint-day.
Recompute first-eligible purchases under each subset. Check the
requested event identity, not just purchase count. This check
neither affects the base policy nor supplies future price evidence.
Use the published zero-cap-loss condition only after verifying
it for every full placement. In that case a new subset's actual
purchases are among the previously paid ones. Reuse only previously
accepted lower quotes. A synthetic cap-saturation case must show
that dropping an early offer can otherwise change the chosen query.
Refuse to take prices for a newly selected but previously unobserved
query from any truth table.

## Allocation and failure cases

Report extra purchases and switches relative to local, delivery
cost, incremental scans and waiting batches, and net gain charging
.10 per check and .0001 per price byte. Compute each sender's exact
average marginal gross, byte and net contributions by subset weights.
Check all 40,320 arrival orders independently and reconcile the
totals exactly. Test the coverage formula under a one-per-day cap.
Compare final entry with fair shares, and include worst marginal
outcomes. Admit a negative contribution when unused offers cost
more than the gain. Give prior full totals and a hindsight best
subset, never treating that result as an online policy.

Separately mute one sender at a time. Track lost purchases,
substitute senders at an equal or higher still-useful price,
reselected requests, and any case where dropping only that
sender's observed uploads gives a different forecast from letting
others change their bids. Attribute no whole-user dropout effect.
Explicitly distinguish the actual accepted hint, an affordable
backup, and the conditional value of eligibility to offer. Study
a small synthetic case with competing quotes and an unused sender.
Do not treat this as an enforceable payout rule.
