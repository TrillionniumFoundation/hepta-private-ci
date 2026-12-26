# Can observed utilities choose the number of groups?

The 3x4 experiment fixed the number and sizes of communities and saw that
the sole best partition on the prefix was exactly the generating teacher
partition. Remove that information and measure discovery, sensitivity, and
whether fixed membership has any value beyond identifying a source.

Use exactly the prior 12 options, 12 streams and time discipline. At prefix
lengths 8, 16, 32, 57, 80 and 114, find a partition maximizing
the sum over within-group unordered pairs of q_ij+q_ji-2/n. Here q_i is
the local exp-weight on all n candidate streams, including self. A uniform
row gives zero pair contribution. Singletons allowed. No teacher ID, number
of groups, size limit, minimum group size, or graph threshold tuning. If
ties to 1e-12, prefer smaller blocks at the earliest still unassigned
endpoint, then lexicographic order. Compute the best alternative value with
a different partition and an exact optimum on integer weights normalized
to 1e12, not a heuristic merge. Check independently on small graphs.

Primary endpoint is prefix 57, with fixed membership on the last 57 tasks.
High agreement with teacher identity alone is insufficient. Retain the
local, uniform and learned soft comparisons; require lower Brier than all
three controls on each source with strictly negative paired intervals and
no loss of hit rate against self. Report unfavourable results. For this
test always keep a receiver's own current model and average with the latest
snapshots of other members, self alone for a singleton.

Check generality without parameter changes: drop each source in turn and
rerun, then each source alone. Also compare loading one, two and three
different sources with identical task keys. Compare eight deterministic
alternative task orders and a trial-wise cyclic time shift to test whether
matched tasks or the teacher alone support grouping. Do not interpret
these dependent comparisons as independent holdouts. Preserve no per-task
labels, edge maps or model state in the public output.
