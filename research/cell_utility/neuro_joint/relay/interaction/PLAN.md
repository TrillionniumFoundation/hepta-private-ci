# Are missing interactions an actual limitation of the two-step ring?

Use the frozen [original relay](../PLAN.md) checkpoints and data only.
Reopen SGD train and test, never dev. Split A, B, exposed test as before.
All results are exploratory. Separate a representation theorem, artificial
feature interventions and prediction on unmodified test conversations.

## Representation and diagnostic intervention

With an additive final logit and no vote or other global signal, any
two-step ring function is a sum of functions of three consecutive
endpoints. Prove that 12 of 28 unordered pairs have identically zero
mixed four-corner contrast. Derive a lower bound on mean squared logit
error when approximating a dense reference over the intervention
distribution. Include a synthetic extremizer. The theorem concerns
logits, not a post-sigmoid probability, dialog risk or dynamic architecture.

Use all three B-trained dense 1,634-parameter MLPs as references and
the frozen numeric rings to check exact missing-pair contrasts in
float64. Take one uniformly sampled step per dialogue with independent
streams rooted at 2412840 for A and test. Pair it with a different
dialogue by a random cyclic derangement. Audit two conditions. Primary
restricts pairs to identical 64 structure bits, omitting and counting
singleton groups. Secondary unrestricted swaps can change structure too.
For each endpoint pair evaluate the anchor, each swapped block alone,
and both. These hybrids may be unrealistic even for the primary. Measure
changes in lexical norm under swaps. No new service labels are attached.
Average squared mixed contrasts equally across pairs, anchors and seeds.

Enumerate all 2,520 undirected eight-slot rings modulo rotation and
reflection. Before test choose the lowest and highest missed contrast
mass on A only, breaking ties lexicographically. Report test ranks,
coverage, numeric and uniform reference, actual intervention error
versus the numeric ring lower bound, transfer correlations and average
bounds. Count identical pair masks. Do not fit any network on hybrids.

## Natural task probe

On original B rows estimate four local scalar scores per endpoint by
linear least squares with ridge penalty 4 and intercept, using each
endpoint's eight structure bits or one of three contiguous, nearly
equal parts of its 32 lexical buckets. Center and standardize scores
using B only, using scale one if zero variance. Keep these common
local projections fixed across probes. Fit ridge heads (same penalty,
including intercept) on the original 320 inputs plus all 16 products
of score coordinates for each included endpoint pair. Do not add local
scores as separate linear columns since they are linear combinations.
Compare additive, all 28 pairs, numeric 16, A-selected 16, A-worst 16,
and twelve different uniform ring orders sampled with seed 2412841.
The full probe has more parameters and neither probe equals the nonlinear
ring. Fit one model per order and average losses for the random control.
No hybrid features in fitting or evaluating this part.

Freeze A orders, B fits, algorithm and evaluation rules before test.
A useful topology result requires less missed primary contrast on test
than numeric and the uniform mean, plus .001 lower test-dialog Brier
than each of additive, numeric, worst and the mean random probe. Report
all failures, both half-panel results, accuracy and step-balanced
accuracy, with paired 4,000 dialog resamples (seed 2412842). Report
additional parameters, operation counts and traffic assumptions. No
claim that a missing teacher interaction is necessary to predict a true
label or that a positive rank correlation implies deployable benefit.
