# Follow the joint value gradient through all four input routes

Start with the fixed-risk update from [the joint experiment](JOIN_ZH.md).
The old evaluation results are known. This is a mechanism and transfer
diagnostic. No speaker from the reserved GRID panel enters this test.

Use the original model revision, 15 files and full processor. Verify the old
Hepta and suffix digests, then differentiate in evaluation mode without
dropout. Begin with the first training example. If that succeeds, aggregate
all eight training examples at the same starting point. Use the same soft
quality and all 73 terminal paths. Minimize log mean exp of minus fixed-risk
value. Do not change the conditional policy tree. No update from evaluation
targets. Do not export media, examples, per-person outcomes or weights.

1. Compute the input cotangent of the intact joint tree using the exact
   cached suffix. For each original text, picture, recording and video,
   independently rerun the encoder, compare token vectors and final pooled
   embedding, and pull the cotangent back through **all** connected
   parameters. Accumulate across modalities before stepping. Compare the
   five suffix gradients to suffix-only differentiation. Measure the
   disagreement including any effects of addition order and record
   connected, nonzero and absent gradients separately. Report group norms
   and peak memory. A disconnected tensor must be reported as such.
2. Compare one normalized Euclidean descent step on (a) the previous
   suffix and Hepta coordinates and (b) the full encoder and Hepta model.
   Also compare the complementary prefix alone. Use a common radius and
   enforce the original Hepta box. Include zero as a fallback. Test at
   $2^{-10},2^{-8},2^{-6}$ in train, keeping the lowest training loss
   (smaller step on ties). Disclose all tested points and actual movement.
   A local directional improvement has no implication for a held group.
   No Adam moment carryover or per-coordinate normalization.
3. Freeze all decisions before scoring any new weights outside training.
   Check the complete covered group of eight other people and the matched
   unmodified model at the same prices. Report mean and certainty equivalent,
   actual discrete scoring as well as soft, and a direct-delivery comparison.
   If variants diverge from the original checkpoints, retain the mismatch.
   Repeatability of the forward path and identity of the measured parameter
   change take precedence over reporting a score. This trial tests one step
   out of a trained solution. It cannot demonstrate a compute advantage or
   population-level superiority.
