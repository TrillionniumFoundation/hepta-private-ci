# Train a single tree on separate accounts and measure out-of-sample resilience

Use exactly the 1,890 labelled eight-Cell trees of maximum degree
three and depth two, root zero. Retrain on the old training split
only. Split the active training accounts by the original
direct_cancel_graph pilot split. The full panel uses all pilot
observations and validation tasks. An unseen-number panel may use
only the opposite number side for pilot counts and only validation
tasks with every flight allowed. Leave mixed validation requests
out of these two panels. Fit a separate tree for each training
condition. Keep the full training refit, predictions, prices,
permanent single uplink failure and every-eight-round period from
direct_cancel_cuts at deployment.

Dynamic rule. Train on both digest orders of the inner validation
requests. Simulate local updates using only the purchases from
each immutable status history, with the pilot as the dense prior.
Share interval snapshots. Each receiver calculates how much
its own Brier sum improves against no sync under every subtree
cut. Transmit per-receiver gains, averaged over the two orders,
as rounded signed Q19 words. The root maximizes the minimum
aggregate gain over seven failed uplinks. Break ties using the
structural rule. A second static rule treats pilot tables as
one set of newly received increments with no prior observations,
other than each receiver's own pilot samples. Use only local
pilot keys, no validation updates, and the same score messages.
Keep the exact no-rounding optima as diagnostics.

Controls. Include the public slot-minimizing tree, a volume rule
that minimizes the maximum lost donor sample volume times affected
receivers from the full refit counts, and an independent uniform
tree. For the random control report both the mean of per-draw
worst cases and the worst failed provider under expected gains.
Also report the original binary tree and star with their different
budgets, the no-sync gain of zero, healthy sync and each same-budget
hindsight upper bound. For the combined unseen group the same
provider fails in both panels. Allow separate trees for the two
panels and calculate the exact joint hindsight upper bound by
enumeration. Single-tree controls share a common rule across orders.
Keep each direction and both orders separate. Use aggregate
Brier gains with signed deltas. Distinguish worst-case change
from worst paired change for a fixed failed provider.

Use only previously purchased training labels. Charge all pilot
exchanges explicitly, including any all-to-all validation phase
and setup needed to support it. Report one-time model assignment,
online bytes and break-even reuse separately. Do not assume the
training protocol meets the online degree limit. Freeze source,
training choices and held predictions in sequence before
scoring. Repeated public simulation, not a fresh sample.