# More peers versus more independent task coverage

Use the 12 streams from the [calibration study](../context/PLAN.md) and
the same original deterministic order. Final 57 tasks are **score only**
after fitting, no online labels from these tasks. Take only the first 48
task keys from the 57-key prefix so each stream can supply precisely four
distinct tasks. All tasks are exposed public simulations. These are
behavioral sources with four trials each, not independent people.

For recipient i, its local data are tasks with zero-based position modulo
12 equal to i. In the disjoint arm give each other stream its own four
keys. In a matched identity arm every peer supplies four trials on the
same four tasks as the recipient, using its own archived actions. In both
arms the peer selection and trial assignment are otherwise identical.
Pool exact raw/coarse counts with a single regularizing prior, never four
new virtual rows per worker. This is an offline upper-information reference
with no confidentiality promise. Compare adding workers without new data
by repartitioning a fixed training multiset, and replay of an identical
contribution with and without deduplication. No claims about round-trip time.

For each receiver and each arm enumerate all 2^11 coalitions of helpers,
including the empty one. Evaluate its own held-out trials by task-weighted
Brier and hit rate. Report means for every network size 1..12 across every
subset of that size and all four recipients of each source. Count how often
adding a remaining peer strictly worsens Brier at each size, ties within
1e-12. Compute receiver-specific Shapley reductions grouped only by same
versus different source, check the signed sum numerically. No published
per-task, per-source-instance or per-coalition results. Verify independent
fits for selected coalitions; account for observation counts.

Primary condition: across all sources the entire disjoint roster must
improve on local and matched-key Brier with negative paired 95% intervals
over final task scores (4,000 draws, seed 241226111), no lower hit rate
than local, and nonincreasing mean disjoint Brier as size increases.
Separately test universal monotonicity over all one-peer additions. The
bootstrap describes evaluation keys, not training-set or sender uncertainty.
Use deterministic assignment shifts of the 48 training keys by one and
five positions modulo 12 as sensitivity checks of full-roster vs local
comparisons, without selecting an assignment from results.
