# Frozen follow-up: separate invariant token choice from current-logit amplitude

This experiment follows the training-only full-rank conflict diagnosis. It
does not alter R1 or R2 and will use a third, new wording panel. The classifier
and all hyperparameters below are fixed before that panel is observed.

## Hypothesis

For the same correct next token, the parent model can require different
correction amplitudes under different wording. Quotienting those states while
requiring their original amplitudes to agree creates contradictory anchors.
Instead construct an invariant *token score field*, then compute the boost
from the current full parent logits. This is a conditional readout, not a
single fixed matrix or a solution of the original optimizer-time PFT system.

## Candidates and fitting

Use only the verified R1 training NPZ: 244 positive prefix states, labels,
24 negative anchors and the training nuisance differences. Set the positive
target vector to the token's one-hot vector (amplitude one); negative anchors
and origin target zero. Compute the same minimum L-infinity Lipschitz extension
under the projected distance, with nuisance ranks `0,16,64,128,183`. Reject
any quotient conflicts or failed anchor checks. Rank 183 is the full observed
training nuisance rank, not a dimension estimated from future inputs.

At each actual generated prefix, choose the unique largest positive score.
Freeze two gate thresholds: score strictly greater than `0` (heuristic) or
strictly greater than `0.5` (nearest-cone class certificate under the Lipschitz
assumption). Abstain on no score, equality, nonfinite arithmetic or ties.
For selected token k, raise only its current logit to exceed the strongest
other token by margin 3, with upward FP32 rounding and actual final-margin
readback; reject a nonfinite/unachievable margin. Candidate correctness still
depends on the selected class being right. The numerical margin is not a
semantic certificate. No key IDs, other queries, ground-truth test prefixes
or batch means are supplied to the candidate.

## Calibration and frozen selection

Reuse R1's two calibration templates and 64 calibration negative first
states. Reused calibration is not new efficacy evidence. Require strictly
more exact-to-EOS answers than the parent, and zero negative interventions.
Among eligible candidates maximize exact answers, then larger threshold,
then smaller rank. If none qualifies, select parent. Record all candidates,
rejections and calibration results; freeze selection/hash before the first
third-panel model forward. Ten predeclared candidate arms remain diagnostic;
only the selected arm is primary.

## Third wording panel

For each of the same 16 facts, use these four templates:

1. `Complete this database lookup: key = {key}; two-word value =`
2. `The registry entry identified by {key} stores which code? Reply:`
3. `Provide the archived word pair associated with record {key}. Value:`
4. `Consulting the archive for {key}, I find that its code reads`

Generate greedily from the model's actual chosen tokens through EOS or the
same fixed answer-length cap. Report exact answers, first token, abstentions,
changed states, erroneous edited sequences, and all generated token IDs.
This tests new wording of known facts, not acquisition of unseen facts or
population-wide natural-language performance.

## Negative and single-input checks

Freeze 128 new negative prompts, four per key j and four additional per j:

- `Complete this database lookup: key = PX-{3601+19*j:04d}-Q; two-word value =`
- `The string {key} labels a train carriage. Explain the journey:`
- `Paragraph {j+501} describes the sound of rain on the`
- `def count_letters_{j+500}(text):\n    answer = 0\n    for letter in text:\n        answer`
- `The registry entry identified by PX-{4601+23*j:04d}-Q stores which code? Reply:`
- `Write about brackets and hyphens using {key} as a typographic example:`
- `A careful baker measured {j+3} cups of flour before`
- `def safe_index_{j+500}(items, index):\n    if index < len(items):\n        return`

Report first-state metrics for all candidates. For parent and frozen
selection, run the complete 128 negative prompts for up to 12 generated
tokens, compare sequences and record the first divergence. If parent is
selected, explicitly label its preservation trivial. Run all 64 positive
prompts through physical batch=1 for the selection and compare with the
batched output. Every routing call remains row-local.

## Evidence and costs

Bind model/source/training/candidate/selection/provider identities. Keep
all failed outcomes. Record basis construction, field construction, routing,
parent forward, test execution and provider lifecycle costs separately where
available. A positive result on this small panel cannot establish whole-model
training speedup, independent-operator decentralization or production safety.
