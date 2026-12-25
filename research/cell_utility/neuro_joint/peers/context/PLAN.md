# Does any online skill transfer beyond simple calibration?

Use the same exposed 12 streams, 114 tasks, 23,897 judgments, deterministic
order, eight-task sync, original 12 local candidates, and pre-label barrier as
[the hard grouping study](../GROUP_PLAN.md). Train the tied graph heads once
from the two source domains and verify all three new stream panels. Compare on
the last 57 task keys after learning on the prefix, also show the full sequence.
No re-selection based on the suffix. Historical actions are targets, and no
simulated tool is actually invoked by a prediction.

Each local learner keeps binary observation counts by visible context. The
coarse context is previous role (user or tool), early vs later (at least five
prior assistant actions), and whether the last assistant turn called a tool.
Use fine context (coarse plus all 12 current ternary graph predictions) as
additional information. Fit a probability with four virtual rows centered at
the less specific level, starting from a fair coin. Exchange **only** eight
coarse posterior probabilities at each sync, 64 bytes per sender before
fanout and framing. Retain actual observation counts and fine context locally.
A recipient smooths its own fine estimate separately using each sender's
latest coarse probabilities. Treat each sender as a candidate, with own
latest as one candidate. Learn a separate peer distribution per coarse
context from task-average losses (sum over context rows divided by the
entire task length). Use exp weights at 1/2 and a uniform start.

Compare to a constant 1/2, local coarse, local fine, no-graph local history
(coarse then raw 64-bit visible prefix as fine key), own counts with prior
from the unweighted mean across all senders, and old linked graph mixture.
Add an identical per-context network using raw prefix keys instead of graph
keys, and a no-fine network. Quantify gain due to graph representations,
ordinary probability calibration and peer exchange separately. Require that
the graph network beats local fine, local coarse, local raw, equal peers,
raw network and the original linked mixture on all three sources by lower
mean Brier with strictly negative paired whole-task bootstrap intervals
(4,000 draws, seed 241226111) and no loss of accuracy to local fine. Never
count recovery of teacher identity as a pass. Show an example where a change
of the current label cannot affect a prediction for that task. Derive a
regret bound, check it, and quantify from the counts how fast any same-context
peer effect must shrink. Report privacy and deployment limitations. No raw
rows, learned vectors, task keys or per-client statistics in output.
