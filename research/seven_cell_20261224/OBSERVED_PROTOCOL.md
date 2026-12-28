# Owner observation integration check

This follow-up is an engineering check of the already frozen policy pair.
It does not add evidence to the original C experiment and must not select
another policy. No approval for real users, model release or external actions
is implied.

Run in an isolated directory, using the exact public IDX training files. Keep
the two original A/B partitions, support arrays and version decisions. The A
task executes the parent with paid views only. The supervised training
snapshot separately obtains cheap votes and full votes on A. The training
process reads the snapshot. A distinct B process reads the same reference
exemplars, an unmodified B partition and two frozen versions. It emits
cheap words plus only the acquired full words and observed labels at B
disagreements. An independent Rust reducer verifies each paid observation,
the two stopping processes and the decision. Compare both decisions with the
already frozen generation receipts. Do not add labels to cheap-only B rows.

Use the remaining train-file ids 52896..56448 and 56448..60000 (half open)
only as subsequent distinct consumption tasks in that order. One view per id
from NumPy default_rng(932811).integers(4,size=7104) in original order.
No use for fitting, selection, tuning or benchmark claims. The fresh consumers
read back the chosen version and must recompute one charged action and verified
output per id. Retain local rows only inside the private experiment. Publish
hashes, aggregate counts and timing, not images, per-example labels or paths.

Require the in-repository cell-scoped learning coordinator to reach actual
next-use on both paths, with a new bundle after adoption and unchanged bundle
on retention. Require snapshot reconstruction after every receipt, a second
read-only process replay of retained evidence, and rejection of damaged or
mismatched observation, selection and usage files. No marker or digest can
stand in for acquiring and rechecking the observations. Local actors run
under a common operator. They do not provide independent organizational trust,
production signing or an ordinary-daemon activation path.
