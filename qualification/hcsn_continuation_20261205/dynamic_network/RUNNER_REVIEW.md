# Independent review of the training and evaluation runner

Scope: `experiment.py`, `PROTOCOL.md`, their interaction with the reviewed
`model.py`, and cached artifacts present while the fixed primary run continued.
The reviewer did not change the executing source or rerun training.

## Result

No blocking training/test leakage, target-shape error or candidate-selection
bug was found. The observed source files match every SHA256 in the primary
`task_run/SOURCE_SEAL.json`. The following qualifications are necessary for
correct interpretation and motivated a separately declared head-control study.

## Splits, labels and selection

The generator creates input arrays of shape (N,40,5) and target arrays of
shape (N,). Targets use the original late query to choose the first or second
uniform message. Train/validation/test sizes are 128/64/256, generated with
seeds offset by 0/10000/20000. The verification data use another seed.

The reviewer reconstructed labels, query repetition and four-step second-message
masks from both cached datasets available at the review snapshot (65201 and
65203); they matched exactly. Cached HCSN/frozen predictions reproduced their
reported MSEs, and their `best_epoch` values matched the earliest minimum in
the saved validation trace. These checks reused arrays and ran no model training.

For each arm, ridge uses only training features and labels. Validation evaluates
step zero and steps 10,...,80. The strict comparison `val < best_loss` retains
the earlier candidate in exact ties. The frozen arm executes zero Adam steps.
Test loss is absent from every update and selection expression.

The runner freezes the **current arm's** selected weights in memory before
that arm's test evaluation. It then trains the next arm. Thus the comment
"All candidates are chosen before any target ... is read" is only valid
within `train_one`; it is not a run-wide barrier that freezes all 15 candidates
before any test evaluation. Source and protocol were sealed before execution,
and the fixed runner has no feedback from earlier test scores into later arms.
The saved candidate NPZ is written after evaluation, so the chronological
evidence is the sealed program and trace, not a separate pre-test weight seal.

Training-data generation and weight initialization each construct an RNG with
the same seed integer. Validation and test use different seeds, so this does
not expose held-out labels, but initialization and training-data randomness
are not independently crossed. The three runs vary both dataset and
initialization; they are not three initializations of one fixed dataset.

## Information, parameters and optimization

All five arms use the same input/label arrays for a given seed. Initial weight
arrays have the same values and geometry across architectures. Trained arms
have 265 learned scalars; frozen HCSN fits 25 and retains 240 fixed. Stored
state is 224 scalars in all arms, but probability models have 216 independent
coordinates whereas the tanh bank has 224. These quantities are reported.

Initial ridge minimizes a **sum** of squared residuals plus
`0.01 * ||readout||^2`; the intercept is unpenalized. Adam then minimizes half
the **mean** squared error without ridge regularization, with full-batch
gradients, global norm clipping and the declared optimizer constants. This
objective distinction must be explicit when comparing frozen and trained arms.

The trained HCSN changes hidden weights and the head simultaneously. A nonzero
hidden-weight delta proves an actual hidden update, but an improvement against
the fixed ridge arm does not by itself identify a causal hidden-representation
gain. The primary grid lacks a frozen-hidden/head-Adam arm, and lacks refitting
the same ridge head objective on both frozen and selected hidden features.
The separately registered `readout_controls/` study addresses those specific
comparators after partial primary results were already visible.

The architecture ablation is not a full force-by-reward factorial design.
`generic_rewards` holds the financial force while replacing rewards;
`generic_force` replaces both. Therefore the latter contrast cannot be called
a pure force-only intervention. Fixed feature scales and time constants are
also part of each architecture's inductive bias and optimization geometry.

## Diagnostic interventions

The second-message ablation zeros only content channel 2 and keeps its presence
mask and original labels. Query permutation also keeps original labels. These
test how much predictions depend on information required by the original task;
they are not accuracies on newly relabeled tasks or fresh test populations.
Permutation leaves some binary queries unchanged. Comparisons must remain paired
within the same stored episodes, and cannot count diagnostic runs as new trials.

## Cost and numerical evidence

Initial feature extraction, ridge, Adam forward/backward/update, validation and
final evaluation have separate timers. Evaluation includes all three original
and diagnostic forwards. Whole-arm time additionally includes setup, allocations,
serialization and artifact hashing. Whole-run timing begins **after imports**
and includes qualification, data generation, all arms and their serialization;
it is not process lifetime, cloud allocation, energy or monetary cost.

The code does not enforce a single BLAS/OpenMP thread: that restriction belongs
to the recorded launch environment. Probability invariants are checked on every
forward executed through `checked`. Reported aggregate mass/minimum fields cover
training and final diagnostics, while validation invariants are checked but their
extrema are not accumulated in those final fields. No test-loss threshold is
used to decide numerical correctness or suppress a weak arm.

The result supports only this fixed synthetic benchmark and execution scope.
The three seeds, 80-step optimizer budget and structured tanh comparator do not
establish optimized baseline performance, SNN/Transformer superiority or a
foundation-model scaling result.
