# Can additive sketches preserve a full peer mixture?

This is a follow-up to the already exposed GPT-4.1 mini panel in
[the transfer study](../README.md). Use the same pinned public simulations,
task ordering, three disjoint splits, four trials, visible features, local
model and validation objective. All policies must freeze before projecting
score tasks. No claim of external or prospective confirmation.

## Frozen comparison

Run the exact full nonnegative mixture with sum at most one and ridge
1/256 against local-only, local validation calibration and refit on both
available splits. Replace the candidate list with at most 16 groups
(primary), 4 groups and one group (compression controls). Use the native
uint16 priors and repeat the 16-group policy after rounding peer values to
uint8, preserving the receiver's own local model.

For each group, a binary tree computes and broadcasts only its count, 64
sums and 64 coordinate sums of squares. All endpoints use the same rule.
Split the group and coordinate maximizing m times sum of squares minus
squared sum, ties by earliest group and lowest coordinate. Send moments
for the half at or below the mean, infer the other by subtraction and
stop if every dispersion is zero. Replace the parent by the lower child
and append the upper child. No validation moment, identity or raw row as
input to clustering. Subtree totals and singleton means can expose priors.
Assume a trusted schedule and honest clients. No anonymity guarantee.

Each receiver subtracts its own contribution, then optimizes over group
means with penalty lambda times squared group weight divided by remaining
membership. Prove equality for groups of identical priors. Bound validation
objective loss via a tangent plane and within-group variance plus rounding.
Check the bound against full fitting and report optimization gaps and
iterations. Fail if any numerical optimization gap exceeds 1e-10.

## More endpoints versus more evidence

* Rebuild the published 12-endpoint full control. Split each domain/trial's
  fit and validation tasks separately by sorted index modulo 2 or 4. Evaluate
  all 24 or 48 endpoints on their original trial's score tasks. Equal weight
  first over shards, then trials, then tasks. Total evidence is fixed.
* Keep the first quarter of each source fixed as 12 receivers. Compare
  adding disjoint quarter-shards to reach 24 and 48 endpoints against
  repeating the original quarter twice and four times. Only score those
  same 12 receivers. Show unique task counts and probability changes.
  Repeated priors can lower the effective ridge without adding information.
* Report Brier and hit by domain with the previous tie rule. Primary
  descriptive tolerance on the 48-way fixed-total split requires a Brier
  increase at most 0.001 and hit loss at most 0.005 in **each** domain
  versus full. Also report paired 95% intervals by whole task, 4,000 draws
  with seed 2412267. No population equivalence test.

Measure single-thread CPU, wall time, peak working memory and serialized
bytes. Compare tree traffic with explicit and compact centralized delivery.
Separate aggregation, local solves and the offline evaluation harness.
Run a synthetic size sweep at 12, 48, 192 and 768 endpoints with exact
full through 192. Include duplicates, zero signal, singleton and lost
minority directions as stress cases. Synthetic size confers no evidence
about user growth. Keep platform-sensitive timing separate from scores.
