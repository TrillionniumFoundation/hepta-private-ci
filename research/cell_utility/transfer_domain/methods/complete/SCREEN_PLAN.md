# Can a local refusal rule preserve 80 percent precision with useful coverage?

The original primary returned 5,518 complete proposals, 1,249 exact. The
fixed [normalized call](PLAN.md) benchmark has already been exposed. Do not
change teacher prefixes, the operational proposal or the outcome definition.
Only offer the original primary proposal, or abstain. No action execution.
Fit and assess a second local rule on separate groups of this same
development archive. This does not supply a blind validation or deployment.

Split by dialogue, using the first four SHA-256 digest bytes of the
ASCII string "screen-v1/" plus dialogue ID, interpreted little-endian
modulo five. Bins 0 and 1 train the quality readout, bin 2 calibrates
one threshold, bins 3 and 4 score the rule. Do not use task labels
or outcomes to allocate groups. The teacher supplies the true outcome
only after proposal creation. Incomplete predictions and replies have
no selectable object. Score against all nonempty actual calls in the
assigned groups, including missed and incomplete proposals.

Use only current and previous visible words, past calls, service
catalogue, frozen models and the proposed object. No current truth.
Fixed quality features include binary margin, method and cosine margins,
route agreement, name multiplicity and novelty, prior service, service
history length, required and optional key counts, agreement of field
choices with independent policies, dictionary and utterance membership,
prior value reuse and train support. Include simple pairwise products
of bounded features. Regress the binary exact-call outcome using ridge 4,
including the bias. Compare to no interactions and a preselected score
using the average of gate confidence, method confidence and current
literal match fraction. Give blank objects no literal bonus. Keep all
mean estimates uncalibrated for ordering only.

Per rule select the largest complete prefix in descending score at
a tie boundary on calibration groups with at least 30 proposals and
empirical precision at least 85 percent. Otherwise refuse all.
On score groups report coverage, exact counts, unknown and empty calls,
wrong proposals and abstentions. Require at least 80 percent precision
and at least 10 percent nonempty recall, simultaneously, for the primary
product-feature rule. Require both lower 2.5 percentile bounds to
meet these thresholds in 10,000 dialogue resamples, seed 24122693.
Refusal with zero proposals never passes. Include a nondeployable upper
envelope over all score thresholds for each ranking. Measure net correct
minus four times wrong. Compare with an equal-count random subset in
expectation. Assess output suppression separately from user safety or
utility. No private examples, fitted weights, object values, per-dialogue
scores or individual histories in published results.
