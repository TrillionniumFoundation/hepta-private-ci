# Can a circuit use one independent phase for many placements?

Use only the certified full-fit route banks and previously studied
placement rows from [regret](../direct_flight_regret/README.md).
Do not relabel the same schedules as new evidence. Keep every
role, clock visibility, source mechanism and shared-load threshold.
Matched with times remains the main comparison. Preserve the
older placement separately. This experiment assumes the same
endpoints and rule bank across sixteen deployment resets. Do
not reuse a bank across leave-one refits.

## Arrangements decided before seeing the current placement

When there are two support policies with probabilities a/b and
1−a/b, compare independent private draws with confirmation each
deployment, one common draw for all, and a phase h drawn once
uniformly from 0 to b−1. In the phase version use policy zero
when (j+h) modulo b is below a for public reset index j. Also
measure deterministic h=0 without a negotiation and its worst
order over all placements. A single route requires no phase.
Confirm the phase or constant draw in an ordered, prior setup.
A sequential clock is public only on a reliable common session.
Price two extra bytes when both announcements can piggyback,
eighteen for dedicated writes, whole-bank or selected-route
initialization and explicit per-reset index synchronization.
Report the cost of gaps, duplicate out-of-order attempts and
full resynchronization. All failures must abstain or abort.

For each fixed law and assignment, compute exact conditional
expectation over current availability. Average these values
exactly over the independent common draw. Do not infer independent
outcomes across deployments from this equality of means. Include
the range and variance of conditional expected gain as a function
of the draw, and the fraction of draws worse than the fixed
two-price filter. Derive and verify extrema over every order of
the sixteen placements when the phase is already known. Compare
to the case where the order has to be fixed before the phase.
Give a small exhaustive permutation test. Preserve the rejected
control of using a correlated public index as if it were random.

Report the true net gain against fixed filtering after selection
and cold-start charges. Distinguish one-session versus one-batch
and repeated amortization. Also bound regret under visible-phase
reordering against the registered known-law optimum with the
same observations. No new online selection may inspect the
tested trace, future outcomes or hindsight adversary's order.
