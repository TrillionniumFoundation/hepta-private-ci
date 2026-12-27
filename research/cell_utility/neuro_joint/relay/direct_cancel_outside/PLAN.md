# Keep other branches useful after a supplier stops replying

Use every-request purchases and the same public simulator streams as
direct_cancel_lag. Compare the reliable all-sum and the strict
all-suppliers-required protocol against a tree storing cumulative
counts per incoming branch. Parents send each child the cumulative
sum outside that child's subtree, including the newest accepted
versions from the other subtrees. No new field, no key transfer and
no routed double counting. Verify by tracing the exact source and
origin epoch of every contribution in a separate diagnostic ledger
that cannot influence the prediction.

Compare the original binary tree against a star with the same root,
same 46-byte transfers, same static training and the same fan-in total
when all links work. Cover intervals of 1, 8 and 32, both task orders,
and all three panels. Isolate failure of the first uplink of 7 and
its permanent failure at all intervals. At interval 8 also test every
non-root supplier's permanent uplink loss. An unavailable supplier
and its descendants keep participating locally and can still receive
downlinks. Timeouts cost the initial 4-byte request. No claim is made
about a wholly disconnected or permanently departing user. Preserve
strict and no-sync baselines. Keep any retained, stale subtrees visible
in the audit. Report per-peer and aggregate Brier change, extra bytes,
root load and loss of fresh contributions compared to an isolated
single supplier failure. Freeze all predictions before reviewing
effects. This is an offline repeated test with an imposed synchronized
round schedule and no production activation.
