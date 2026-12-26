# Spend part of the absolute-code saving on a second projected coordinate

Small first experiment. Use the previously seen 12 public training streams,
four whole-task waves, cyclic roots starting at owner zero. Keep all features,
prefixes, label timing and role decisions from the single-coordinate
[guarded update](../direct_bitstar/README.md). Only the next prediction
can receive credit. The fourth update has no next prediction. No claim of
independence across streams or new users.

## Choices and pricing

Use the absolute format with the current common-direction retention flag.
In addition to the just-computed direction, the earlier common direction is
already held by all owners that declared it. To use a plane require a
preceding version, all seven declarations, a root copy, and enough aggregate
byte savings in this wave alone to cover all seven extended replies and
installations. The root decides after seeing all uploads and forming the
shared outgoing direction. Signal the choice in the downlink opcode. No
sender needs a counterfactual future price. No tentative or unbilled second
round. Hold the current direction, not the final scaled model, for next
time.

Extend the 27-byte projected reply with one more such reply and a 4-byte
cross term between the two projected columns. Extend the final payload with
one 4-byte multiplier. Thus the marginal charge is 7 times 35 bytes. Use
the original 20-byte envelopes, credit fields, roles, installation messages
and seven echoes. Count actual frames, not just scalar storage. Every wave
must cost at most its original uncompressed charge. Verify a missing
declaration and a too-small margin force the single-coordinate path.

* Plain absolute with only the current direction.
* Matched price with all extended statistics but forced single-coordinate
  model. Use exactly the same labels, first-coordinate quantization,
  history variables and installed first-coordinate behavior.
* Primary. Retain the preceding common direction. Expose the second scalar
  only if a rigorous upper bound on the change in the original prefix
  training objective is strictly negative relative to the installed
  single-coordinate model.
* Equal-price control. A fixed data-independent signed direction shared by
  construction, one bit per entry from PCG64 seed 174031, magnitude 1/16.
  Require the same prior availability and capacity even though random
  coefficients could otherwise be available on wave one.

## Interpretation and checks

Keep the same ridge penalty 4 on all original coordinates. Accumulate the
projected cross term with exact dyadic values. Account for quantization
intervals, nonpositive pivots, dependencies, and any rounding when the two
installed vectors are added. Solve the resulting two-coordinate Schur
system only for finite positive definite cases. Reject an inexact installed
sum or a failed interval guard, then install the original shared model at
the already paid extended length. Independently check full-row objective
changes for all proposed, accepted and rejected eligible updates.

Compare task-equal binary Brier and strict .5 hit after the first wave.
Report later shared scores per domain, direction and individual stream.
Require a strict improvement on every stream over both the matched and
random controls to claim uniform benefit on this panel. Separately report
means, adverse changes, how often training improvement precedes predictive
harm, and the counts of applicable and accepted updates. Retain training
and terminal-only work costs and timings. This is a single host in-memory
protocol experiment. Bind programs before measuring and compare non-clock
results across two launches. Expand the design only if warranted.
