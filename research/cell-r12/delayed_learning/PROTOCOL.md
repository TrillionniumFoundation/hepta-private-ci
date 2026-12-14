# P03: delayed receipts must drive learning, not only the spending guard

Frozen before the first R12 replay. Baseline research commit:
`3442fe7b416365b0ed565705ebe89cb3679832d3` (R11).

R11 `async_guard/replay.py::sources` first runs the immediately supervised
`online.policy`, then delays receipts for its fixed action sequence. That is a
valid risk-ledger experiment. It does not establish that a learner whose
feedback is delayed makes the same decisions. This experiment tests that gap.

## Fixed comparison

Read all four R11 circuit panels (`route`, `hour49`, `hour97`, `hour193`), preserving
every existing series and calibration boundary. The input is exactly the six
existing binary model predictions. Do not expose the seventh, previous-direction
feature to the learner: it can reveal a missing previous label. No models are
refitted and these previously used panels are not new independent test data.

For each window start six scores at zero. Issue a prediction by the first maximum
score. Each admitted label adds its correctness bit to each of the six scores.
Freeze a comparison expert at the end of that mode's observed calibration
prefix; compare it with continued causal updates on the same predictions. Run
three fixed receipt schedules: after every decision, twelve steps later, and a
label-independent hash schedule with omissions, late, duplicate and conflicting
receipts. Zero-delay labels still arrive after the corresponding prediction.

Missing outcomes never generate credit. The first trusted receipt wins;
conflicting later data does not rewrite it. No deadline generates a negative
training label. All arms share the same outcome for a point: this is a
full-information supervised task, not off-policy bandit identification.

## Evidence and limits

HIA directly compiles `choose6` and `credit_add`. The R10 compiler archive and
wrapper are pinned and require direct machine code without fallback. Python
owns scheduling, SQLite, feature extraction, provenance and offline scoring.
Compare the entire fixed output with an independent scalar recount. Record
native call count and whole-replay CPU/wall time including SQLite and tracing;
do not turn this into a GPU or optimized-kernel speed claim.

Check unseen-outcome prefix invariance, generation rejection, repeated issue,
duplicate/conflicting receipt, genuine late receipt, reopening a persisted
owner, concurrent duplicate receipts, transaction rollback after a mid-vector
failure, and source withdrawal.
Withdrawal rebuilds local statistics. Dependent candidates are rebuilt from the
changed predecessor; existing descendant state and committed actions stay
unchanged. Candidate installation, deployment revocation and production training
queue integration remain separate work.

Report empirical hit counts, decision changes, observed/missing labels and
costs. Do not select the best arm, claim unseen-task superiority, close P03's
production integration gate, or infer recursive self-improvement.
