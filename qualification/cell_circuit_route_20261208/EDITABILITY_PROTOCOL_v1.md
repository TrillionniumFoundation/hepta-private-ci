# Frozen-feature editability experiment, version 1

This protocol is recorded before running the following geometry analysis. It
uses only already exposed data: 111 paired teacher training states and eight
head-selection/retention states in `hybrid_selected_student_v1`. No final
manifest, task, outcome or trajectory is used, and no new teacher is queried.

The immutable parents are the selected shared-scorer A and B Q24 heads at
lambda 0.01. Run both directions A→B and B→A. The target on the 111 training
states is the other teacher's observed one-hot action. On the eight retention
states, preserve every real-valued affine logit of the frozen parent. This is
a deliberately stronger constraint than retaining only the winning action.
It is not a requirement to satisfy incompatible one-hot teacher targets on
the same state, and is not a claim that these exposed rows measure transfer.

For each of the four actions, use its own 512 proposal features plus bias.
Editing permits four independent coefficient rows. That changes the original
shared-parameter hypothesis class and must not be credited as an optimizer
speed or quality advantage over the earlier shared-scorer BP experiment.
Value/uncertainty remain unchanged, zero/0.5, with threshold one.

## Questions and fixed methods

1. Compute exact rational full-row-rank certificates by modular elimination
   over prime 2^31−1, separately for the eight-row retention design and the
   119-row combined design. A nonzero pivot-minor determinant modulo the prime
   proves the same rank lower bound over the rationals. Report incomplete
   modular rank as inconclusive unless a separate exact upper bound exists.
2. Derive the null-space constrained edit and evaluate the fixed projected
   ridge solution with lambda 0.01. Use double precision, record singular
   values, equality residuals, costs, warnings, and coefficient/output bounds.
   Do not change lambda in response to the result.
3. Solve a separate minimum-infinity-norm interpolation LP for the new complete
   coefficient row. Equalities are exact target logits on the 111 training
   rows and original parent affine logits on the eight protected rows. Bounds
   are represented by a scalar t, not by silently clipping the solution.
   Convert the LP equality dual into an independently verified exact rational
   lower bound. A lower bound exceeding 8 is a certificate that no continuous
   coefficient row inside the native ±8 box can meet those equalities.
4. Quantize eligible complete heads once with Q24 nearest, halfway away from
   zero. Preserve native full-accumulator/truncate-once semantics. Report
   protected native-logit differences, changes in selected action, teacher
   label agreement and range refusals. Where bounds permit, execute the same
   known rows with the pinned native binary. Numerical emulation alone is not
   recorded as a native execution.

The LP and projected ridge are separately named methods with different
objectives. An accurate continuous solution is not automatically an exact
Q24 solution. A large minimum-L2 edit alone does not prove that the infinity
norm constraint is infeasible; the independent dual certificate addresses
that gap. A rank certificate establishes finite interpolation capacity, not
generalization, privacy, online-source authority, or new foundation-model
capacity. All original parents, data hashes, intermediate solutions and
failures remain in the record. No final arm is added to the existing study.
