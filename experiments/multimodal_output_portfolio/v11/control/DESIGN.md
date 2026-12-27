# V11 fixed-inventory test of the first decision

This design is frozen before reading any V11 holdout outcomes. It asks whether
anticipating feedback improves the *first* decision on the V10 real-media task.
It deliberately restricts the admissible inventory. It does not replace the
variable-budget V10 experiment or assert that this inventory is globally optimal.

## Samples, clocks and price

* Use the V10 CREMA-D split, ten frozen event generators (five seeds, two
  training clocks), unmodified targets and 8-bit scoring. Fit stage-value
  models on actors 0–47. Reserve actors 48–63 for calibration. Evaluate actors
  64–90 on the two additional phrases (primary) and six reference phrases
  (transfer). No held-out outcomes enter a fit, a feature, or a policy choice.
* Group within actor. For each V10 permutation seed 412513, 412514, 412515
  make quartets. If an actor count is not a multiple of four, use successive
  cyclic groups until everyone is used equally often. Actor identity is used
  for training contrasts and grouping only. Policy inputs exclude actor IDs,
  targets, test statistics and unseen suffixes.
* For each quartet buy exactly one of each (middle, late) pair in the inventory
  (text, audio), (text, stop), (still, video), (still, stop). Thus 6 possible
  middle allocations and 4 possible completions per allocation, all legal V10
  paths. No repeats of a head in one trajectory. The quartet always pays
  4 × (3 × 54 × 32 + 32 × 1664) + 32 × 1768 = 290304 generator linear MAC.
  Count controller linear MAC separately and keep the total below 320000.
  All arms evaluate identical controller features and scores. Report latency
  separately. Matching linear MAC does not imply identical wall-clock time.
* Use V10 exponential moment exp(1.5 × loss), including the original per-path
  V10 fee for the generated output. Any constant change in shared controller
  price adds an equal CE offset to every arm. Mid sees the prompt, 12 sound
  bins and 3 frames. Late sees the prompt, 20 sound bins and 5 frames.
  Only selected heads may be emitted after the initial draft. Compare selected
  outcomes against a separate all-path score calculation.

## Contrasts, trained continuation and controls

For each early action a, define d as moment(stop) minus moment(update) and c
as their average. Pairing i,j under a costs c_i + c_j minus half the signed
gap (d_i − d_j) times the sign of the model's predicted gap. Ties use row
order. A common offset in d is immaterial. Use actor-centered regression of
the contrasts d_text, d_still, and c_text − c_still. Use the same visible
prefix features for every arm, including event state, paired image motion
and speech summaries. Ridge shrinkage and any mixing coefficient are selected
on development actors or fixed a priori. The continuation model learns from
held folds of training actors, with the generator frozen, to predict the
realized signed half gap from a symmetric function of middle prefixes. Cross
fitting applies to controllers. The generator itself has seen the training
actors. No presumed independence between late requests is required.

A. Commit both actions at the middle observation by minimizing the predicted
sum over all 24 assignments, via two within-pair maxima and six partitions.

B. Keep A's middle allocation. At the late clock, reassign each update to the
request with larger predicted late savings.

C. Score the six middle partitions using the fitted continuation instead of
the middle absolute contrast, then use the same late rule as B. A shrinkage
toward A's middle valuation may be selected using development only.

## Evaluation

Primary estimand is CE(C) − CE(B), isolating first-decision value. Also report
CE(C) − CE(A) and CE(B) − CE(A), absolute CE, assignment changes, and a
clairvoyant minimum as an unattainable diagnostic. Average *moments* within
each actor over cases, permutations and generators before logarithms. Use
paired whole-actor resampling with replacement (20000 draws, seed 4112026)
and two-sided percentile 95% intervals. Report per-generator sensitivity.
Negative CE difference favors the first listed policy. A changed decision
alone is not evidence of benefit. Report adverse or unresolved effects as
such. Any method changed after seeing holdout results must be identified as
exploratory and kept separate from this comparison.
