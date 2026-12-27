# Independent read-only review of the prequential replay

Reviewed `online_replay.py`, `ONLINE_PROTOCOL.md`, `ONLINE_RESULTS.md`,
`results/online/RESULT.json`, `results/online/EXECUTION.json`, all five saved event
streams, the frozen fixture provenance, and the actual `CellHeadV1::evaluate`
integer arithmetic. This review did not rerun training, call teachers, change
the protocol, or alter the reported results.

## Findings

No feedback-order defect was found in the reviewed replay. For each source task,
the implementation computes all language-instance predictions for the frozen
model and both online learners before reading that task's labels or admitting
its teacher proposals. Only then does it update either learner. The unvalidated
learner receives the truth only for its wrong-admission diagnostic; that value
does not enter its weight update. Periodic batch checks use the accumulated
indices and targets, and do not reset the online inverse or import future rows.

The two learners allocate independent coefficient and inverse arrays. The
initial fitted model uses the admitted training split, and an explicit source-ID
check excludes overlap with the replay. All translations with one source ID are
processed in a single event. This establishes causal replay conditional on the
fixed historical representation and cached proposals; it does not establish that
the original teacher or feature-production pipeline was a fresh hidden test.

The native verification correctly implements the production arithmetic:
accumulate all integer feature-weight products plus `bias_q24 * 2^24`, then
truncate toward zero once. It uses Python object integers, avoiding NumPy int64
overflow in the reference. Action-major weight layout, bias placement, the four
16/16/16/12 action blocks, Q24 input conversion and fixed ridge strength agree
with the native adapter. Both output count checks match the actual shared encoder
and head evaluation counters. The binary identity is checked against the retained
native build manifest before execution.

The report correctly limits native coverage to the two final seed-41 candidates.
It does not describe each Python RLS update as a production owner adoption.
Final development-panel observations are explicitly historical observations, and
the replay panel is not reused as a final unseen test after supplying feedback.
The weak cached teacher-majority results are not generalized to current agents.

## Saved-receipt checks

Read-only checks independently confirmed that the runner, protocol and fixture
SHA-256 values match `RESULT.json`. For every event, the saved training-row count
before prediction matches the previous event's post-update count. Each event's
increase exactly matches the available proposals and declared admission policy.
The saved truth and source IDs match the fixture, each replay row appears once,
and recomputing correct counts from saved predictions reproduces the summary.

| Seed | Unique source events | Replay rows | Final validated training rows | Final unvalidated training rows | Saved correct counts agree |
|---|---:|---:|---:|---:|---|
| 7 | 232 | 2,318 | 537 | 2,432 | Yes |
| 19 | 232 | 2,318 | 537 | 2,432 | Yes |
| 41 | 232 | 2,318 | 537 | 2,432 | Yes |
| 73 | 232 | 2,318 | 537 | 2,432 | Yes |
| 101 | 232 | 2,318 | 537 | 2,432 | Yes |

The final row counts include the original 114 demonstrations. The full-process
receipt gives exit code 0 and wall time `4.216304482 s`, distinct from the inner
runner's `3.942720674 s` through result assembly. No cost boundary mismatch was
found between these labeled measurements.

One wording qualification remains useful: the five aggregate prequential scores
show that validated updates do not consistently outperform the frozen baseline.
Those aggregate scores alone are not a per-update monotonic-risk curve. The
stronger general observation that exact fitting does not guarantee future-risk
improvement is consistent with this experiment, but should retain that distinction.
