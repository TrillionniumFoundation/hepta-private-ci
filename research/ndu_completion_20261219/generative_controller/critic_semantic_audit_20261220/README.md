# Original critic audit and profiled-intercept repair

This is a retrospective reanalysis of the retained, already revealed 96-caption
experiment. The historical `sealed_test` name identifies the original split; it
does not make this new analysis a sealed or independent test. The first script
audits the **original 36 critics and all 23 frozen test policies**, without fitting
or changing them. The second script fits two new reference moment heads on the
original 32 training contexts, with the original primary lambda fixed to 1.
It investigates an estimator defect and does not train the decoder.

## Reproduce without network access

From the repository root, with Python 3 and NumPy available:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -B \
  research/ndu_completion_20261219/generative_controller/critic_semantic_audit_20261220/audit.py \
  --out /absolute/new-audit-directory

OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -B \
  research/ndu_completion_20261219/generative_controller/critic_semantic_audit_20261220/profiled_critic.py \
  --audit-results /absolute/new-audit-directory \
  --out /absolute/new-profiled-directory
```

Each destination must be new. The original 61,956-byte critic/decision archive is
restored byte for byte and retained as `original_critic_artifacts.tar.xz`.
Its SHA-256 is `ee5a0e2feb71926879b0c57b379c0da7ee91b64b17a8c7a5353620ef0ada4af3`,
matching the pre-existing `../actual_retention_v1/PACKAGE_VERIFICATION.json`.
Every archive member is checked against the original package manifest. No archive
paths are extracted. Previously published labels under
`../../conditional_bridge_20261219/reproduction/scoring_only/` are checked against
the original selection manifest. Source annotations retain
[CC BY-NC 4.0 attribution](../DATA_ATTRIBUTION.md).

## Completed findings

At eta=1/256, none of the 96 retained refinement paths has positive net improvement
over its paired initial path under either projected byte-edit quality or
missing-character accuracy. Only one initial training example recovers any
missing character; all refinements have zero missing-character accuracy, and both
actions have zero exact captions. The realized two-path hindsight envelope has no
gain over stopping. This does not identify the true conditional transition law or
prove that every future refinement must fail.

The original primary critic's test-split moment RMSE is 0.122381 for stopping and
0.118603 for refinement. A constant equal to the corresponding **training-only**
mean moment gives RMSE 0.026842 and 0.028318. Correct stopping on these retained
paths therefore coexists with poor moment prediction.

The original objective penalizes every coefficient, including the intercept.
Since x[0]=1, its first-order condition is

\[
\frac1n\sum_i(\widehat m_i-Y_i)=-\lambda w_0.
\]

The primary training-sample mean moment offsets are +0.130025 and +0.124270.
All 72 original heads satisfy the corresponding numerical stationarity check
within 4.19e-11. All 12 families selected lambda=1 through policy-value selection
and the larger-lambda tie rule; a policy-value plateau does not determine moment
prediction quality.

The reference repair analytically profiles out the intercept:

\[
b(\theta)=\log\overline Y-\log\frac1n\sum_i e^{X_i\theta}.
\]

It penalizes only slopes and enforces training mean-moment matching before
clipping. With the same train split and fixed lambda=1, test-split RMSE becomes
0.026733 and 0.028075. All 96 actions remain unchanged, so this repair yields
**no new semantic gain** on the retained trajectories. It is a mechanism
diagnostic, not new independent generalization evidence. Training mean matching
does not establish held-out, subgroup, or conditional calibration.

## Artifacts and limits

- `results/CRITIC_GROUPS.csv` retains all 36 candidates, both actions, all splits
  and participants: moment prediction/residual, RMSE, training-constant baseline,
  deviance, clipping and refinement counts. No winner is chosen.
- `results/FIT_STRUCTURE.json` retains all 72 intercept checks and the original
  calibration ties. `results/PAIRED_OPPORTUNITIES.csv` retains both metrics,
  both terminal variants and all three declared rates.
- `results/FROZEN_POLICY_GROUPS.csv` includes every original policy and all four
  test participants. Prefix costs are replay costs. `PRIMARY_CASES.csv` and
  `CASE_QUALITY.csv` retain diagnostics without target strings.
- `profiled_results/PROFILED_HEADS.json` retains both new reference heads;
  `GROUPS.csv` includes all twelve participants and both old/new estimators.
  `CHECKS.json` contains finite-difference, constant-target and feature-translation
  checks. Original weights and decisions remain byte-identical.
- Result summaries bind inputs, source and observed execution time. The audit
  verified 736 frozen decisions and 384 independently computed output scores.

The retained audit summary's `source_commit: 5030a5af` identifies the audited
repository baseline. The new analysis script is separately bound by
`analysis_source_sha256`; it was added later and is not claimed to exist in
that baseline commit or to have been preregistered before the old results.

Each context has one observed path per action. Aggregate residual and proper-loss
diagnostics do not prove pointwise conditional calibration or population-level
significance. The hindsight envelope reads targets and both outputs, is
unavailable online, and is not an estimate of optimal expected conditional value.
The input-copy baseline remains in every table: on the original test split it
matches the primary policy's zero missing accuracy and byte-edit quality while
incurring no generation cost. Token fees are utility weights, not measured money
or hardware energy. These results add no media-generation, foundation-model
training, HIA speed, or independent-test claim.

## Participant-level statistical interface

[CURRENT_EVALUATION_PROTOCOL_ZH.md](CURRENT_EVALUATION_PROTOCOL_ZH.md) defines the
next independent evaluation and distinguishes it from these revealed data.
`export_participants.py --out /absolute/new-participant-export-directory`
exports 24 policies across four original test participants, with eight captions
aggregated per participant. The default independent-calibration loader rejects
this development data. Retained arithmetic diagnostics are in
`participant_export/`; all 768 rational exponential intervals passed their
independent numerical check, and the risk-constrained selection is empty.
