# Final reviewed main increment: 4e0379

The fixed main advanced from `14f3088db850d9e957c0adb6a6f9bb6471dfc3f4`
to `4e0379b3f92693ddd21eb90363f334ccbe3b2c02`: nine commits and 52 added
paths, producing a 29,679-entry tree. `MAIN_INCREMENT_4e0379.json` retains
the complete path/byte/blob/SHA256 inventory. None of the nine engineering
repair files or six joint-lowpass frozen inputs changed in this increment.

## Probability-coordinate repair

The detailed read-only review is in
[PROBABILITY_REVISION_REVIEW_43A9.md](PROBABILITY_REVISION_REVIEW_43A9.md).
The probability-revision subtree is identical at 43a9 and 4e0379. Analytic
amplitude editing improved the original direct readout's Alice NLL from
4.769873/4.752126 to 3.044970/3.041641 without new gradient updates. The
new NLL-selected probability solve reached 2.994752/2.997454. It outperformed
the declared matched squared-objective 200-step BP comparison, while remaining
behind the earlier cross-entropy BP and same-training-pool bigram.

The frozen Oz diagnostic retains that ordering. Selection was bound on the
validation set; this does not restore a fresh blind-test status to the already
observed Alice chapters. The BP arms borrow the direct grid's ridge/smoothing
choices and have no independent hyperparameter grid. The read-only review
does not deserialize private trained weights, retrain or run new forward passes.

Shared SVD/weight construction is cheap for this fixed small linear subproblem.
The validation grid costs much more than the solve, so complete task cost must
include encoding, caches, selection and evaluation. Neither a formula time nor
an improved legacy head establishes replacement of full-model BP.

## First-passage/reset law and Mills hardening

The exact one-date count law assumes homogeneous Brownian active dynamics,
strictly positive reset distance, positive deterministic refractory time and
independent restarted increments. Its 1,602 saved checks bind the archived
v1 model. The later inverse-Mills-ratio repair binds 258 targeted checks and
preserves the original overflow observations. All nine declared source
identities and the parent result SHA match; the evidence is in
`evidence/first_passage_increment_4e0379.json`. This audit ran zero new
scientific checks on those implementations.

The algebraic Mills reformulation avoids subtracting enormous nearby negative
logarithms. It is not a full floating-point proof over all possible inputs.
One-date count marginals cannot be independently sampled to build a correct
joint event path or substituted for the full online state. Positive drift away
from the barrier gives defective cycles and almost-sure eventual cessation;
that is a declared model property, not a numerical defect.

## The remaining generator integration

Three distinct processes now have useful results: Brownian reset-count laws,
binary-readiness finite-memory PDMPs, and the deterministic z-driven HX/theta
state used by the learning experiment. A production stem must choose an explicit
canonical state/transition and map the other operators to observations or
qualified approximations. Their separate results do not yet prove one unified
production generator, persistent CellKernel or recursive-improvement system.
