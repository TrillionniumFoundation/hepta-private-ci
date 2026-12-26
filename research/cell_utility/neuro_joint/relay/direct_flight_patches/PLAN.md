# Deterministic policies without a per-reset handshake

Reuse the [same](../direct_flight_regret/README.md) finite laws,
prices, visibility, quote rules, roles and placements. Compare to
two policies already agreed in the session software. The first
asks exactly at a double quote. The other also asks at subsequent
single quotes while the last purchased status was a success,
with an observed failure clearing that permission. Declines have
no status and leave the last purchased result unchanged. All
history clears at reset. No preloaded identifier for the current
placement or fault law. Both fixed formulas need no synchronization
beyond prior software agreement and existing receipts.

As a broader class allow the root to send an explicit patch to
the first formula. Transmit only prefixes that invert the default
decision. Verify both endpoints reconstruct every tested action.
New prefixes retain the default. For each distinct bank require
one reliable acknowledgment on a dedicated ordered setup, with
sequence, framing and rejection tests for incomplete installation.
Separate piggyback bytes from two added writes.

## Optimization target

Find the exact optimal deterministic worst regret before fees.
Separately optimize worst guaranteed gain over double filtering
and worst regret after charging for the signed patch cost at
one, sixteen and 256 batches of sixteen deployments with the
same table. Also include a fresh table per deployment. Hold fixed
the two endpoint roles during reuse. Give a Pareto dynamic
program over four expected gains and serialized size, check a
small case against all deterministic actions, cap any runaway
frontier with a clear unresolved status rather than pruning by
roundoff. Include the previous randomized bound and simple fixed
policies for reference. A minimax-regret rule need not improve
net gain. Count actual transmission, price of dedicated writes,
table changes, failures and unattempted positive opportunities.

Fit on the shared sixteen and keep the older placement apart.
Then fit on fifteen and test on the excluded assignment independently.
Charge each replacement, report outcomes under all four laws and
the potential loss when a patch trained for one set of placements
meets another. Distinguish independent refits from separately
preloaded public rules. Repeated training labels are never new
measurements. No payment claims.
