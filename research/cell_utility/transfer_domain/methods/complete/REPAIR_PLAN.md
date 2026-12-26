# Replace a complete proposal only for a predicted correction

Retain the [expanded proposals](EXPAND.md), the fixed train, calibrate
and assess split by dialogue, and the original utility convention of +1,
−4 and 0. The entire archive is exposed. The prior product screen
netted 132 over 977 evaluation dialogues, while unconstrained reranking
added 63 right and 27 wrong proposals. To pass both prior point goals
one needs at least 297 correct nonempty proposals from 2,963 actual calls.
To improve net at exactly 297 hits and no correct empty calls, at most
41 wrong proposals can be retained. Keep the paired lower-bound
criterion as well.

Use only the fixed 81 quality features including provenance. Train
histogram boosted trees on exact outcomes with weight 1/k for k unique
objects at a step. A second, signed regression predicts correctness
of an alternative minus correctness of the original at the same step,
where an incomplete or missing original has zero correctness. Give
alternatives at a step total weight one. Features for this second
readout are the alternative, original, difference and original presence.
No in-sample predictions become training features. Use scikit-learn
1.8.0, 100 iterations, 15 leaves, learning rate .08, L2 1, minimum
leaf size 20, no validation stopping, seed 24122699. All masks by
dialogue. Record model training time separately.

Choose the alternative with largest exact probability, retaining it
over a complete original only when its signed gain is positive and
its exact probability strictly higher. Break no ties among competing
alternatives. Hold a complete original in a tie. If absent, the best
unique alternative is eligible. Keep the original below this cutoff
if no replacement qualifies. Apply the same global calibration procedure
as before on this resulting ranking. Compare the same probability model
restricted to original objects, the same model without the signed gate
and the frozen one-proposal product screen. As a diagnostic keep every
originally accepted proposal from that screen, then offer the additional
gated proposals at the gated threshold on other steps. Do not choose
among methods on assessment outcomes.

Measure both 2.5 percentile dialogue lower bounds, oracle ordering,
pre-threshold changes, the accepted step intersection, actual rescues,
lost hits, added and avoided errors, and paired incremental net using
10,000 fixed-seed resamples from the previous study. Require precision
at least .80 and nonempty recall at least .10 for both point and lower
bounds on the primary signed gate, plus a strictly positive paired
lower bound on incremental net against the product screen. Limit all
inference to these simulations. Never share fitted trees or individual
objects, and do not execute any action.
