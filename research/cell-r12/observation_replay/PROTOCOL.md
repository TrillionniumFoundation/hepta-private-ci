# Unified observation and feedback visibility, v1

Freeze this file and executable sources in FREEZE.sha256 before any scoring.
The full run is 64 independent synthetic streams, each with 256 prediction
targets and one initial anchor. Local qualification uses 2 streams x 32 targets.
Do not select a mode or predictor from its resulting accuracy.

## Task and source times

At clock t predict 1[value[t] > value[t-1]]. Initial value[0]=0 is visible at
clock 0. Subsequent observations become visible no earlier than t+1, so the
current target value cannot be an input to its own prediction. The deterministic
generator combines an 8/16/24-step direction cycle, changing drift, and hashed
integer noise. This is a correctness fixture, not independent real-world data.

Three schedules are fixed by series/index hashes, never by values or labels.
All delays below are relative to the first deliverable clock i+1, not clock i:

1. observation_now: observation i at i+1; credit nominally at i+13.
2. both_delayed: observation i at i+13; credit nominally at i+13.
3. mixed: approximately 10% observations absent, 10% delayed 40 clocks, the
   remainder delayed 0..10; approximately 10% nominal credits absent, remaining
   nominal credit delays 1..24. Initial anchor is never absent.

A label receipt is admitted only when its nominal time and BOTH source
observations have arrived. Its visible_at is the maximum of these three times.
If either source is absent it never receives credit. This rule also applies
across out-of-order observation delivery. In observation_now the direction can
be inferred before explicit credit: this arm measures delayed credit, not hidden
outcome information. All modes transparently retain that distinction.

Before each decision flush all eligible sources and receipts. The six frozen
predictors use only delivered observations: last observed direction, direction
across the last eight observations, reversion toward their mean, exact lag-8
direction if both indexed sources exist, constant zero, constant one. These
rules never refit. Gaps retain original source indices; lag-8 never uses the
eighth available observation as a substitute. Ties/missing evidence predict 0.
The existing Owner/HIA choose6 and credit_add select and update cumulative
correctness scores. Owners reset per stream/mode; no inherited model state.

## Frozen checks and measurements

Use 2 streams x 48 points for native/scalar equivalence and raw-value
interventions at source indices 6,17,31 (add 1000 to just that raw measurement).
Rebuild every later feature, prediction, label and credit by rerunning the entire
source pipeline. Before the altered raw observation's visible_at, decision
records must match exactly. Missing observations must have no decision effect.
At least one predeclared visible intervention must change a later decision;
report all counts, not only successful examples. A measurement intervention
holds other raw measurements fixed; it is not a change to the generator's
latent dynamics. Also test one absent source per mixed stream when available.

Save per-decision JSONL gzip records with source index/visible_at/value tuples,
observation frontier and count, six votes, committed scores and selected action.
Offline truth is used only after issuing the action to count accuracy. Compare
native and scalar full trajectories; the owner/scheduler is shared and therefore
requires the separate visibility/intervention checks. Record source/bundle and
native hashes, actual operation counts, CPU/wall time, log bytes and environment.
Report decisions changed across modes; retain all arms. No sklearn, GPU, model
fitting, production deployment or RSI claim. The requested cloud execution is a
CPU experiment with an external 300-second timeout; a timeout is not a pass.
