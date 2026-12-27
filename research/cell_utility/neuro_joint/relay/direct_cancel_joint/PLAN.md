# Optimal one-key sharing and the value of coordination

Use the direct_cancel_match four prices, same eligible buyers,
cell assignment, panels, three batch windows, hidden uniform draws
and synchronous stable public keys. Assume all buyers consent to
the exchange used in the previous pairing control. No actual
transmission or account data. Read-only simulator only.

Find the minimum expected number of distinct queries over all joint
laws preserving each buyer's uniform marginals on its admissible keys.
Do not inspect outcomes to correlate draws. Reduce by keys already
forced by singleton buyers. Factor by connected components after
eliminating those keys. Try a finite common draw per component using
at most the least common multiple of row sizes, and verify a match
to the sum of largest per-key marginals. Treat failure as inconclusive.
For unresolved small components with at most 20,000 joint outcomes,
also try an explicit linear program and verify both primal weights and
dual inequalities with rational arithmetic. Cap the schedule search.
Where exact witnesses fail use independent draws, report unresolved
widths and retain the lower bound. Prove the decomposition, constraints
and finite bounds, including nonattainment on a triangle and the effect
of mandatory keys. Verify synthetic cases by enumeration.

Hold the root protocol identical to the previous pairing method.
Count uplink, downlink, acknowledgments, full-key exposure and simulated
calls. In addition, solve within each Cell separately with no network
and compare the remaining global value at the identical uniform prior.
Report both fixed-seed calls and exact ideal-law expectations. Measure
where physical price savings cover uploaded metadata or do not justify
any communication. Compare previous independent, shared-order and
paired controls, retaining differences for free and paid work.
Report aggregate variance and jointly losing pairs, without implying
independence of buyers or monetary settlement.

Lock the choices before scoring full outcomes. Repeated use of the
public fixture does not give a fresh holdout. No real person, real
network, cache freshness or price process is tested.
