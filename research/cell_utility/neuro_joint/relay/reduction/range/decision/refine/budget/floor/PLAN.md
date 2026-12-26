# Guarantee some resolutions even among initially uncertain rows

Preserve the three models, corpus, 512-row boundaries, rates, exact
reference, trusted parties, five stress and real panels and two-bit final
status of [hard budgeting](../PLAN.md). Freeze code and previous results
before scoring. No new task evidence or payments.

Use at most two residual waves. Send all initially uncertain positions
as a bitmap to each endpoint. In a nonempty selection send a two-byte
count per endpoint per wave, followed by a zero count that closes
the sequence. Place each residual response in deterministic order over
the bitmap. Finally send each endpoint an exact-response bitmap over
all attempted positions and receive all authorized full replies. Bill
each byte including counts, both bitmap rounds and status. If the cap
does not permit starting a wave, select zero rows and abstain on all
uncertain positions. Reject before transmission if mandatory costs
cannot be met.

Let B be the original status, initial projections and first bitmaps for
n positions. Let q be the largest integer up to the number of uncertain
positions satisfying

    B + 28 + 35q + 7 ceil(q/8) + 280q <= Q

or zero if infeasible. For each wave attempt the largest additional
prefix affordable under the cap Q while reserving all controls, exact
bitmap and enough exact replies to reach q, even if the new wave
resolves nothing. Stop after the second wave or earlier when no
additional position is affordable. Use any remaining funds for complete
exact responses from pending rows in the same order. Prove at least q
of the initially uncertain rows are resolved under successful delivery.
Compare to a bound that skips the residual stage entirely on a workload
where every row needs full precision. No claim of worst-case optimality
over different codecs or total service under faults.

Primary policy traverses the set of uncertain positions by increasing
nine-bit reversal of the original within-batch index, spreading work
across the batch. Secondary policy preserves chronological order.
Deterministic ordering offers no protection from an adaptive source
that knows the permutation. Compare to the previous hard cap. Report
real and stress coverage, abstention by label where available, debits,
errors, q and the number of waves. Require zero overspend or emitted
disagreements and no q failures on all panels, and at least 99% real
coverage in each model at 40 bytes per row for the primary policy.
Report both burst directions and all rates without selecting a winner
after observing the outcome. This tests the bandwidth and availability
tradeoff. It cannot prove accuracy, network reliability or settlement.
