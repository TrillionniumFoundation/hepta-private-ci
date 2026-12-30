# Fresh single-input parameter-field experiment

Frozen before the first new model observation. User-facing date: 2026-12-13
(America/New_York). Continue `hepta-private-ci@b8cc0561807c4c3e4e98cadd1871edd2a89d6843`,
`qualification/pft-anchored-head-20261210/continuation/`.

## Scope

Test the existing Q24 heads and a new conditional output field on fresh
full-model, free-running generation including EOS. Historical teacher-forced
caches and arithmetic parity do not answer this question. The new candidate
removes a fixed training-estimated nuisance subspace and extends target logit
corrections in the projected distance. It receives one current hidden state,
without answers, key IDs, template IDs, future inputs or the test-batch mean.
This is a conditional readout, not reconstruction of a historical network or
a solution of the original training-time PFT FBSDE.

## Identities

Archive exact five Q24 head/preprocessing files from the source above, with SHA-256.
The first/gate/two-tail generation path executes four physical heads. The
alternative first-step head is hash-checked and covered by arithmetic fixtures,
but this experiment does not use the historical two-reference early-answer rule.
Use public `EleutherAI/pythia-70m`, verifying original bytes before load:

| File | SHA-256 |
|---|---|
| model.safetensors | ebfa4e2f18696ebd83716a0d39fe2c025f2ff8483f72a83ca59c475692fc9d15 |
| config.json | 002050231a9b1ec3ac77aa6b9b3bbdc4d923f4068a7dd33b8da72a9bd6ad9a43 |
| tokenizer.json | c24618a1b3e6a38167beff1c72cffd126c3a66254347304b50547d12c5f25624 |

Freeze FP32/eager attention, disable TF32, record provider job, hardware,
libraries, source/input hashes and elapsed times. Field construction uses F64;
modified output logits are rounded to F32 before selection. CPU/GPU roundoff is
not byte equality.

## Data and information boundaries

Use the historical 16 key/code associations. This tests known associations under
new wording, not invention of unseen facts. Freeze four training, two calibration
and four test templates in source before execution. Include EOS in every target.
The three old templates are a historical regression panel, not independent data.

Fit the nuisance basis only from differences of same-key, same-step training
states. Predeclare ranks 0, 4 and 16. Fit the field from training states, target
logit corrections and training negative anchors. Calculate the minimal Lipschitz
constant from these anchors. Conflicting targets at zero projected distance reject
the candidate. Calibration never changes the basis, anchors or field scale.

Select the rank with most exact calibration answers among candidates with zero
edits on 64 calibration negatives; tie-break to lower rank. If none qualifies,
select the parent. Persist selection/hash before observing any new test template.
Report all three ranks as predeclared diagnostic arms; only the frozen selection
is primary. All templates and negative prompt formulas are frozen in source.

The 128 negative test prompts contain unknown archive keys, known keys in
unrelated requests, and ordinary text. Unknown keys have no answer labels;
the expected operation is to preserve the parent. This is a diagnostic panel,
not an IID population sample. Zero failures do not imply population safety.

## Arms and outcomes

1. Frozen parent.
2. Archived Q24 heads with the frozen training first-step center: single-input.
3. Archived Q24 heads with the mean of all 16 current prompts: explicitly
   cohort-assisted and separately reported.
4. Conditional fields at nuisance ranks 0, 4 and 16, with calibration selection.

Generate from the model's own chosen tokens, never the correct evaluation prefix.
Report exact answers through EOS, first-token accuracy, edited steps, wrong
accepted answers and no-change. Negative preservation includes all-vocabulary
max logit change and changed top-1 count. Separate construction and inference
costs. No whole-model backpropagation speedup, independent-operator decentralized
training, large-model efficacy or production adoption is claimed here.

## Completion

`live.py` is the worker; `field.py` is the numerical construction. A submitted
wrapper carries exact code/fixtures with hashes. HeptaRuntime routes to Kaggle
or Colab. Retain a single request identity through execute/inspect/collect;
do not resubmit uncertain execution. Completed provider receipt, collected
outputs, source hashes, full generated sequences and negative results are
required before closing the fresh-execution gap.
