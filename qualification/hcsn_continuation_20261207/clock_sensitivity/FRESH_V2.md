# Independent v2: stage reduction and matched compiled controls

This protocol follows retained v1/development failures. Training population
880001 (256 examples), validation population 880003 (128), and hidden seed
860201 have already been used for method development. They are not fresh
evidence. Confirmation populations 880701 and 880703 (512 examples each)
remain ungenerated at this seal. All six original hidden seeds and all nine
arms are retained, with the same physical input, views and frozen parameters.

Five profiles receive the identical 32-head ridge/directional grid and
selection procedure specified in FRESH_PROTOCOL.md:

- legacy32, legacy64 and legacy64_x2 preserve their original implementations.
- legacy_native_x2 gives the ordinary double-step method paired rates and a
  compiled Thomas solve, using the same compiler and flags as the candidate.
- half_euler_native uses a positive Euler half predictor, cubic full
  propagation, symmetric release, paired rates and the compiled polynomial.

The native implementation preserves the tested NumPy operation sequence.
Every job checks both native kernels against their NumPy references and
checks rate identities/bounds before any study data are generated. Compiler
binary/version/flags, C source/library hashes and build/test durations are
retained. State, finite, actual-rate and nonnegative-diagonal checks remain
inside the measured execution. Build/setup/search work is reported separately
and in total wall cost; it is not erased by inference-only timing.

## Frozen selection and compact confirmation transport

Each training shard retains every candidate, prediction and feature array,
with its complete SEAL.json. All six full shards must pass those hashes and
the common source protocol before freeze. Freeze copies each preselected
ordinary/stable head, center and scale into a per-seed immutable HEADS file;
the global seal binds those bytes and all six original training seals. No
selection occurs during export. Confirmation may transfer those compact
frozen heads instead of duplicating the full training arrays, and checks
the global seal and exact exported head hash before generating either new
population. Original full training evidence remains retained.

## Confirmation outcomes

The primary candidate is HCSN half_euler_native stable; the primary task
reference remains HCSN legacy32 stable. All original v1 numerical/task gates
remain: mean seven-view NMSE improves at least 10%, every view's mean MSE
within 1.05 of reference, ID within 1.05 of archived original ridge, final
quarter/eighth output difference at most half reference, successive internal
feature differences shrink by factors at most .4, every view beats zero,
mean predicted/target variance ratio at least .5, and all trajectories finite
and within their declared probability domain. The original measured cost
gate against legacy64_x2 is retained.

Additionally, each confirmation population/view/seed runs three balanced
AB/BA candidate-versus-legacy_native_x2 encoder pairs. Repeated features must
match the uniquely recorded features bitwise. A robust efficiency claim
requires aggregate paired cost ratio <=1 and the upper 95% t interval on
the six within-seed log cost ratios to be <=0 (ratio <=1 after exponentiation).
Each seed averages both populations, views and repeats; correlated views are
not independent replicates. All original task and seed-level uncertainty
reports remain. The first-pass and repeated inference costs are both retained.

No change to method, head, threshold or analysis is allowed after confirmation
generation. All five profiles and nine arms are reported even on failure.
Method-development failures, retries, readout searches and compute are a
separate development cost ledger, not evidence for RSI or free improvement.
The conditional smooth/age-mass hypotheses in HALF_EULER_DERIVATION.md bound
the order claim; arbitrary spikes and asynchronous events remain uncovered.
This study does not establish HCSN superiority over the other eight arms or
FP32 deployment qualification.
