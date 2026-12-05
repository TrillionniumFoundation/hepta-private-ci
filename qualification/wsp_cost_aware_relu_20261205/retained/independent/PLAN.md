# Independent whole-interval Bellman and ReLU certificate audit

This checker is written before reading the new producer result. It does not
import cpwl.py, run_once.py, their graph parser, or prior proof implementations.
It reads the original SHA-pinned complete 312-state native request/response,
the prior native NDU digest record, the exact 62-state closure and the newly
retained affine partitions and rational network.

For each continuation, enumerate all vertices of the probability box-simplex
by fixing all but one coordinate at a bound. On the common partition of child
shifted knots and the submitted action curve, form each vertex's affine
expectation. A claimed minimum must equal one entire vertex line and be below
every vertex line at both endpoints; maxima use the reverse inequalities.
This proves the Bellman identities on each whole interval without trusting
the producer's branch-order crossing or greedy allocation algorithms.

Verify V by the same affine dominance/equality argument over all legal action
curves. Reconstruct every sparse network output by its rational hinge weights
and compare both affine coefficients on the union partition. Prove inactive
one-hot units vanish from their exact weights; inspect all legal state/channel
pairs and reject unsupported state/output weights. Verify the exact policy
tie rule at every independently reconstructed root action intersection, as
well as open cells, and recompute uniform upper/lower envelope widths.

Rebuild the complete original graph, fee and score digests with an independent
IEEE bit decoder and nearest-even Q32 conversion. Compare the submitted graph
slice to the complete original rows. Bind all original model/reference/source
identities; check the already published finite certificate at every scoped
cost. This is an independent certificate check, not another original-model
forward or a second cost-aware optimization run.

One execution, 1 CPU, 1 GiB memory, 120 CPU / 150 wall seconds, 170-second
outer allowance. At most 1,000,000 verified affine cells, 4,096 bits per
serialized rational, 64 MiB combined new evidence read, and 8 MiB output.
Original pinned input sizes and the producer's frozen PLAN bound all reads.
Abort on the first mismatch or cap; do not rerun or adapt a threshold from
the result. Every consumed byte is rehashed at completion. No model calls,
new labels, gradients, LP, new schedules, artifact changes or live effects.

The exact network accepts authenticated full-State one-hot plus C. No F32/F64
serialization, original 85/48/4 equivalence, market value or native-owner
qualification is asserted.
