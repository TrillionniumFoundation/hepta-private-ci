# Real software retention v2: optimization repair and generalization failure

The protocol was frozen in `485b02870`; the executed and formatted source is
`8d8a702a19c32fe42935b819a11e7557fa228122`. The same original 60 TRAIN and
60 DEVELOPMENT rows were reused; this creates zero new independent data.
The confirmation file was not opened. The separate producer had already
communicated a confirmation aggregate to the collaboration; this development
protocol does not use it to choose thresholds, regularization or acceptance.
No blind project-level confirmation claim follows from this run.

## What was repaired

For direct linear and private function-space heads, the augmented TRAIN trace
bound replaces repeated guesses of an initial learning rate. All 768 proposed
private updates and all 768 monolithic updates are accepted without a retry.
The heads now produce exactly identical development predictions after the
same 256 accepted updates per context. The original v1 retry-heavy run is
preserved unchanged.

The new optimizer persists phase-start old-task TRAIN references, actual
per-context rates, current measured TRAIN losses, schedule, accepted-update
cursor, complete training-panel digest and current model digest. Every phase
actually restores this state. Shared candidate updates must improve the
scheduled task and joint TRAIN macro loss while respecting each old-task
TRAIN bound. A unit test also verifies that a restored optimizer produces the
same later weights, state and total arithmetic as uninterrupted training.

## Actual outcomes

| Arm | Final DEVELOPMENT macro raw MSE | Binary error | Charged dense MAC | Fit/checkpoint CPU, ms |
| --- | ---: | ---: | ---: | ---: |
| Shared continuation with TRAIN guard | 0.4535077 | 0.6000 | 30,448,384 | 188.8 |
| Shared replay with TRAIN guard | 0.5217761 | 0.6000 | 21,325,884 | 119.1 |
| Fixed private function heads | 0.1595300 | 0.2000 | 64,162,152 | 341.0 |
| Adaptive share-or-split | 0.1597530 | 0.2000 | 55,999,872 | 332.4 |
| Ordinary same-proposal selector | 0.1597530 | 0.2000 | 55,999,872 | 357.0 |
| Strong context-conditioned monolith | 0.1595300 | 0.2000 | 63,344,640 | 275.2 |
| Ordinary dual-ridge reference | 0.3738173 | 0.3500 | 32,807,162 | 385.1 |
| Training-prevalence constant | 0.1600000 | 0.2000 | no feature model | separate diagnostic |

Private and monolithic heads still predict the failure majority for every
development example at threshold 0.5. Their slight MSE change does not establish
useful software discrimination. The ordinary selector again exactly matches
adaptive parameters, predictions, costs and decisions; the different single-run
CPU times are not evidence of an architectural advantage. These sequential CPU
measurements are descriptive, without a balanced repeated timing study.

The joint guard removes the v1 catastrophic shared loss explosion, but sharing
still learns poorly. Numeric development loss increases by 0.007975 over two
later continuation phases. The rule bounds TRAIN loss by 0.005 per phase,
which can accumulate and does not prove a development bound. The replay arm
stops during text before accepting a text update: its serving path explicitly
returns `blocked_untrained_context`, and no cold success is fabricated for it.

Six of the seven final models, including the ridge reference, pass the cold
CellOwner replay/fresh-feature checks. Those are archived-feature executions,
not new Qwen forwards or native daemon acceptance. All 18 iterative phase
checkpoints and all three ridge phase checkpoints restore their actual state.

## Ordinary dual ridge is a negative generalization result

The reference executes 120 complete TRAIN-source-group cross-validation fits
and three selected full TRAIN fits. Both normalization choices and all five
positive ridge values were predeclared. The source groups choose hyperparameters;
DEVELOPMENT is report-only. All failed or successful fit arithmetic is retained,
and no solver jitter or fallback is hidden.

Numeric selects TRAIN standardization with relative ridge 1. Sequence and text
select centering with relative ridge 0.000001. The selected TRAIN group-CV MSEs
are 0.147123, 0.021092 and 0.005346 respectively, while the overall DEVELOPMENT
MSE is 0.373817. The near-interpolating sequence/text solutions generalize poorly.
This rules out the explanation that more exact fitting alone is enough to solve
the current semantic verification problem. It does not establish that the
foundation features contain no useful information.

A held-out TRAIN group still has related function-family groups in the training
fold, so this CV is not family-disjoint. Its optimism relative to DEVELOPMENT is
an observed limitation, not evidence that any private label entered the encoder.
The raw input identity is unchanged: TRAIN means/scales are folded algebraically
into the selected weights and bias. The final monolith has 3,075 inference
scalars; 6,144 additional mean/scale provenance scalars remain in the retained
training evidence and are not hidden as zero-cost storage.

## Remaining mechanism gap

The current adaptive proposal set compares a fully plastic shared update with
a private split. It does not include the strong alternative of freezing the
learned shared basis and training only a new readout. Therefore its split
decisions do not establish that new independent capacity was necessary.
A separately frozen next slice must include this safe-reuse control for both
the adaptive system and ordinary selection before claiming useful structural
differentiation.

The raw evidence archive, original manifest, exact source hashes and complete
process record are retained alongside this report. No efficacy, calibration,
action authority or recursive self-improvement acceptance is declared.
