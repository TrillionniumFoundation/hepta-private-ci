# Owner readouts after each wave

Use each of the two orders of all six pair panels in the locked
[four-wave prediction experiment](../direct_stream/PLAN.md). The
original panels, models and scores are already known. This follow-up
is exploratory. Do not use held-out targets. The public archive is
a simulation with matched trial lengths known in advance.

## Fixed policy

Only new feedback changes the local prefix. After each wave, with
design A and labels y for the current owner's entire prefix, install

  w = beta + A^T (4 I + A A^T)^(-1) (y - A beta).

All 321 entries, including the intercept, are regularized. The primary
center beta is the last accepted model from the shared eight-owner
stream, potentially unchanged. Keep the original schedule, state,
byte accounting and tests of objective decrease for the shared path.
Local readouts never enter shared gradients or updates. A local edit
is still computed after the last wave, with no attributed predictions.
Start every predictor at .5 before any feedback and clip to [0,1].
Solve in binary64. Check residuals and compare the dual edit to the
independent primal normal equations. Compare edit times including
matrix setup, and count both initial and final unused work. A single
local solve cannot represent an entire decentralized training time.

## Predeclared controls

- Shared-only predictions, constant .5, previous cumulative positive
  rate and pooled prefix ridge must reproduce the original scores.
- Local-only ridge centered at zero and at the initial .5 model.
  Neither requires cross-owner training messages.
- Pooled prefix ridge and pooled leave-owner-out ridge, with and
  without applying the local edit. The all-owner center reuses the
  local rows. The leave-owner-out center removes that source of
  duplication. Both require extra information. Record concrete byte
  counts for one centralized implementation using the shortest
  lossless fresh frames and binary64 centers sent to seven owners.
  Do not claim this additional communication is free.
- For each focal owner individually, replay the exact shared algorithm
  with its labels intact. Randomly permute labels within each other
  owner and each new wave, preserving all counts. Use one deterministic
  permutation per domain, excluded teacher, original wave and owner,
  identical across order reversals and focal owners. Keep the original
  byte schedule regardless of compression of the permuted labels.
  Read out only the focal owner's predictions, both before and after
  local editing. Account separately for all eight such counterfactual
  replays. They are diagnostics, not a single deployable model.
- Retain each owner's features and true local labels unchanged when
  evaluating controls. The sign of the primary contrast against local
  .5 and shuffled peers is not assumed.

## Evaluation

Report task-equal Brier and strict .5 hits for all waves and separately
the later three per panel and order. Record per-domain order sensitivity,
paired counts, ties and all adverse contrasts. Report how often the
last installed center has had no prior shared update. Explicitly retain
counts of distinct tasks and repeated observations. The public
permutation control can preserve label correlations under constant
or very small groups. No claim of causal user utility follows.

Freeze source, then run the independent offline numerical comparison
twice, comparing all non-timing outputs. Separate deterministic costs
from observed clocks. This stage has no new transport implementation.
