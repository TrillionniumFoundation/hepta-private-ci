# Delayed scalar mixing on an unseen pen-trajectory task

The earlier fixed G2 transfer failed on an image representation. Do not
reconsider that outcome. Before downloading the UCI Pen-Based Recognition
of Handwritten Digits train/test files, specify an online check. Only HEAD
requests have been made for availability. The evaluation stream is ordered
and finite, with full feedback after a delay. This is not a bandit study.

## Frozen data entry

Use the first 800 training trajectories as references, followed by 13 blocks
of 512 calibration examples. Use 12 test groups of 288, then the remaining
42 examples with the 13th calibration table. Each of the 3,498 test items
appears once on each representation. Use all coordinates as supplied, and
separately subtract the first point from all eight points of every example.
Use full, first four points, last four points and x coordinates alone,
respectively, cyclic by within-partition row number modulo four. All methods
share the same seven-neighbor prediction and tie breaks from CROSS_PROTOCOL.
Fit I0, G1 and G2 exactly as before. Publish the predictions of these three
rules, raw vote confidence, views and predicted classes before parsing test
outcomes. Test labels are included in the source files, so the entries are
separate processes, not separate trust domains. No model selection on test.

## Causal rule

For probability q (raw) and c (G2), the mix is q + w(c−q) where w in [0,1].
Use Q22 for both endpoints. Given previous available binary outcomes y,
choose w minimizing
  (w−1/2)^2 + sum [(y−q) − w(c−q)]^2.
Use actual HIA additions of sufficient statistics and the HIA mix. Keep
one shared state per base, then separately one state per base and view.
Carry these states across all test groups. Delays are 1, 16 and 128 positions.
At t, feedback for t−delay arrives before prediction. No feedback delivered
early, no labels unavailable forever. Each state must support freezing,
resuming and processing remaining delayed observations exactly once.

## Controls and primary decision

Score Brier loss for raw, I0, G1, G2, equal mixture, online empirical by
view and max (16 pseudo-observations at q, previous available test labels)
and both online mixes. Report the retrospective best constant weight per
state, the verification of a pathwise regret bound including delay and
rounding, and the bytes and calls of each HIA mix. The future-informed
weight is a comparator only. Keep all per-group score vectors.

Primary working hypothesis at delay 16 is that shared mixing has lower
total loss than every feasible control, including the per-view mix, on
both bases. Also compare every difference in 13 groups. Overlapping
state history precludes interpreting those groups as independent samples.
Other delays, the number of effective updates and the separate comparison
with per-view weights are diagnostics. A failed decision is retained. An
upper regret bound does not imply a win, a fee-adjusted gain, or RSI.
