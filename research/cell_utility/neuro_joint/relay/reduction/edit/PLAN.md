# What is gained by making only the merger editable?

Use the three B-fitted [dense decompositions](../PLAN.md), fixed 8-bit
star deployment and their B-only scales. Reuse A dialogues for one pass
of adaptation. Reopen previously exposed test only for scoring after
training has been locked. No user data, second-stage reuse of test
feedback, or independent-task claims. This studies edit cost with an
existing encoder trained by BP.

## Fixed streams and costs

Assign A dialogues by a deterministic permutation of A dialogue
positions (seed 2412870) followed by round robin to eight sources.
These are offline virtual data partitions, distinct from the eight
within-request input shards. Process sources in order, preserving row
order within each source. Versions are after sources 0 to 3, after all
eight, and after withdrawing source 3 from all eight. Train on A only.
For withdrawal delete its moment ledger and compare with a new sum over
remaining ledgers. Replay the gradient arms from the same B checkpoint
on the same remaining source order. The B model and scales were never
trained on the withdrawn source. This is an in-memory experiment with
trusted execution. It cannot prove physical deletion or protect
gradients, packets or moment matrices.

Use the deployed eight vectors of length five at the root, decoded
as before with local term kept as float64. The baseline is the unchanged
quantized model. Use four adaptation families.

* Direct output edit. Linearize the original B probability about its
  four output coefficients and intercept. Use the five features
  p(1-p) times [1,h2], solve the ridge residual, apply the resulting
  update directly to the five logit coefficients and score the actual
  sigmoid. Report the distinction between tangent loss and nonlinear loss.
* Direct additive probability correction. Fit a factor on [1,40 local
  logits] with and without 200 products between corresponding 5-vectors
  on the eight neighboring pairs of the numeric cycle. The 241-column
  correction is primary. Clip final probabilities to [0,1]. Fit to the
  residual against the original deployed probability. Use penalty 4 on
  all coordinates in each analytical arm.
* One-pass Adam on the exact same 241-column residual objective, weight
  zero initially, step .003. Use a mean batch squared loss plus total
  ridge penalty 4 divided by total A steps, fixed across versions. Also
  optimize only the original five output coefficients on the actual
  sigmoid cross-entropy starting from B.
* Full tree BP from B, unquantized float32 tree for learning, with all
  parameters mutable and fresh optimizer. Evaluate in its native tree
  representation and as a quantized star with original B-only scales.
  Compare both to show if freezing the scales changes the conclusion.

All Adam arms use batch size 512 with a partial batch at each source
boundary, no reshuffling or state reset between sources. The single
pass uses the same ordered examples, with 35 bytes per step of feature
traffic for frozen star arms and 140 in each direction for tree BP.
Report CPU and wall times, sharing no extraction time across distinct
charged comparisons. Separate feature construction, solving, withdrawal
and scoring, compare storage and replay costs and report worst
withdrawal discrepancy. No timer determines which method wins.

## Scoring

Use per-dialogue Brier and hit, both test halves and step balanced
accuracy. Average over seeds within dialogue. Paired bootstrap intervals
over 4,201 dialogues use 4,000 draws, seed 2412871. The primary correction
at the full version should gain .001 against the unchanged star and
beat or tie matched Adam, with upper 95% bounds negative against the
baseline and below .0005 against matched Adam. Require upper bounds on
Brier deterioration versus either whole-model BP deployment below .001.
Require maximum post-withdrawal probability discrepancy below 1e-8 against
clean ledger reconstruction for each analytical arm. A training-speed
claim requires lower median charged CPU and wall than whole tree BP and
matched Adam on the full pass. Report failures and intermediate results.
