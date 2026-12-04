# Compile and verify a joint Belief / Continuation-Q repair

This evidence closes a specific finite-model problem: after freezing an accepted
Belief edit, a single affine program changed 46 continuation-Q words and realized
the selected multi-step policy in all 792 native states of two already disclosed
fit53 schedules. The unchanged full Runtime accepted the combined 58-word edit
relative to the previously published continuation incumbent and restored the
complete original artifact. A matched gradient feasibility control realized the
same native quality. Neither method establishes generalization or market value.

## Provenance correction: three different starting points

The training-final model is 384,440 bytes, SHA-256
`608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937`.
It was recovered from the original training archive, whose 3,550 regular members
were verified. `provenance/TRAINING_RECOVERY.json` retains the actual differences.

The earlier frozen input is 384,444 bytes, SHA-256
`d64fe724e54a73aed5ae4bb638e8b2f0ffd2168668016b038cfd57d5b72b8f0c`.
It is a **previously edited continuation incumbent**, not the training-final
checkpoint. Exactly 147 Q-head F64 words differ; encoder, Belief, physical fields,
stored T/C tables, and other metadata agree. Old immutable plans, receipts, and
the gradient sub-bundle use the label `original` for this derived input.

The historical source chain is `hepta-private-ci` commit
`2d0120e208ed81515837a7530c9f6943af03e87f`,
`tools/hcsn/wsp_20261104/joint/records/results_checked.json.gz`, followed by
commit `5669aa349fde9eb0b6692dbfaa55a1b9897f6e69`,
`tools/hcsn/wsp_native_value_20261105/value_edit/prepare_inputs.py`.
The earlier method used proximal masked least squares and selected lambda 0.001
on the original 16 validation worlds. Its 341 TRAIN rows came from 64 worlds;
69 VAL rows came from 16 worlds. This historical edit is not counted as work by
the present Q147 compiler. It does not make these schedules a fresh holdout.

The present combined candidate is SHA-256
`1ef287f2a0bbe286116d85167541371377b3e17a6e18846c4447d5e9d9d109f7`.
It changes 58 words relative to the derived input, or 159 relative to the actual
training-final checkpoint. Both comparisons are retained separately below.

## The compiled program

Freeze all non-Q words, including the already compiled 12-word Belief change.
The editable coordinates are three 48-coefficient continuation rows and three
biases: 147 scalars. For each native state, the fixed terminal winner among
STOP / PUT / CALL is the only terminal action reachable by changing Q alone.
An exact-rational finite-DAG calculation selects a policy from that restricted
action class and also computes an unrestricted reference upper envelope.

The compiler turns the selected argmax decisions into 651 affine inequalities,
uses one minimum-L1 LP with L-infinity bound 16 and L1 bound 128, and verifies the
actual serialized F64 words as exact dyadics. Declared decision margin is 2^-20.
The internal doubled-margin solve has 18 tiny strict residual violations, which
remain in the result; the declared margin has zero violations. No tolerance is
used to relabel those 18 internal violations as feasible.

The single LP took 0.130780 seconds; compilation including exact checks took
1.078732 seconds. It changed 46 Q coefficients and no Q biases, with L1 change
59.99298169967596 and maximum absolute change 7.354941818286695. The independent
implementation in `gradient_followup/independent_primary_review/` reconstructed
all 792 state targets, all 651 inequalities, parameter budgets and the same
18 internal residuals without importing the compiler or running an optimizer.

These are explicit constraints over a fixed sufficient policy class. This is
not a proof of globally minimum edit support, globally optimal unrestricted
neural weights, or an identified biological circuit.

## Actual native results and causal ablations

All values below use the native verifier's exact row-normalized **learned-model
T/C law**, represented successor charge-word fees, and fixed deadline-six target.
The two publics are previously exposed IID/0 and OOD/0 schedules. The quality
gate requires complete statewise noninferiority and positive cohort mean gain;
a positive mean alone cannot pass it. All full single-world results are retained
even if a multi-world cohort response exits early on a failed world.

| Frozen variant relative to derived incumbent | Mean root gain | Native all-state gain gate |
|---|---:|---|
| Unchanged input | 0 | No strict gain |
| Belief only | +0.02368552505 | Pass |
| Q only | -0.09706508098 | Reject |
| Belief + Q | +0.25491797809 | Pass |

The combined edit's IID root gain is enclosed by
`[0.009269838034816832, 0.009269838038909985]`; OOD is enclosed by
`[0.5005661181410131, 0.5005661181529718]`. Relative to the accepted Belief-only
candidate its mean gain is
`[0.23123245303956735, 0.23123245304759324]`. Neither comparison has a negative
or unresolved state. Both independent reader invocations match all 792 target
actions. The original full CI-bound owner accepted the 58-word patch and restored
the entire 419,464-byte artifact, with source input unchanged. All 39 checks pass.

The OOD root has negative one-step advantage of about -0.03 and positive full
policy gain of about +0.500566. In total, 2 IID and 52 OOD states have negative
one-step advantages compensated by subsequent policy behavior. The experiment
keeps the all-state guard; it shows why a myopic one-step rule is insufficient
for this joint multi-step edit.

The fixed factorial plus all 58 single-coordinate restoration ablations required
62 native calls, returning 49,104 state rows in 5.638497 seconds. Only three
leave-one-out variants passed the gain gate: restoring words 4237, 4243, or 4255.
They changed 21, 22, or 10 actions relative to the compiled target, respectively.
No leave-one-out preserves all target actions. These results do **not** prove
minimum L0: three restorations retain the root gains and all-state acceptance,
and combinations of restorations were not searched.

## Recovered training-final anchor: no refitting

After recovering the true training-final checkpoint, a separately sealed study
froze three existing Q heads crossed with two existing Belief heads. It made
six native calls (4,752 rows), without modifying or selecting any coefficients.

| Q head / Belief head | Changed words from training final | Mean gain from training final | Full gate |
|---|---:|---:|---|
| Trained / trained | 0 | 0 | No strict gain |
| Trained / compiled | 12 | -0.02131447495 | Reject |
| Prior derived / trained | 147 | +0.05395966596 | Reject |
| Prior derived / compiled | 159 | +0.07764519101 | Reject |
| Newly compiled / trained | 147 | -0.04310541502 | Reject |
| Newly compiled / compiled | 159 | +0.30887764405 | Pass |

The combined mean interval is
`[0.3088776440490326, 0.3088776440589659]`. Only the complete B/Q repair passes
the original all-state gain gate relative to training final. The study took
0.833699 seconds and confirmed identical state and environment-law signatures
across all six cells. `anchor/MODEL_SET.json` binds the actual files for future
evaluation; it is not an instruction to deploy them.

## Matched gradient control

The FISTA control receives the same fixed encoder, Belief head, 651 constraints,
147-coordinate starting point, bounds, and target policy. It receives no LP warm
start or candidate coefficients. It minimizes a nonnegative squared hinge
feasibility objective, whereas the LP additionally minimizes L1 displacement.
Thus this is a matched feasible-region / quality comparison, not a claim that
the two solvers optimize identical secondary objectives.

FISTA reaches exact zero internal hinge loss after 52,000 iterations, taking
2.368944 seconds for updates (2.792711 seconds including preparation and checks).
Its 147 Q words all change; L1 displacement is 92.6559387590049 and L-infinity
is 4.780886080684052. Actual native target actions agree in all 792 states, and
the three quality objects (derived baseline, accepted Belief baseline, full
owner) are canonically identical to the LP's quality objects. The owner restores
the original artifact and all 37 checks pass.

The direct program is sparser and has smaller L1 change, while FISTA has smaller
maximum-coordinate change. Both complete in seconds. The measured result does
not show a quality advantage over this gradient control or establish an
end-to-end compute saving after accounting for reasoning and prior experiments.
The gradient plan retains the earlier unresolved Colab/Kaggle effect-unknown
status and links its prior evidence; those ledgers are not resolved by this run.
No claim is made that those attempts executed or that no remote execution occurred.

## Unclosed scientific scope

The original benchmark generator and TRAIN-calibrated decoder are a separate
reference law. The present positive quality certificates use the checkpoint's
own learned T/C law. Generalization to new schedules and the independent law
must be evaluated separately on these already frozen coefficients.

The cost-only clipped Q32 NDU study is also a different objective: it found two
OOD state regressions relative to accepted Belief-only behavior even while root
values approach that objective's optimum. The linear-utility certificate here
must not be reused as an NDU retention certificate. No active-pointer change,
live model switch, service restart, broker order, or production admission is
part of these experiments.

## Reproducibility

`verify_archive.py` checks the published manifest and cross-file result
consistency without rerunning a private model or fitting another candidate.
The included gradient verifier additionally supports the private task inputs.
`PRIVATE_EVIDENCE_PINS.json` binds complete source/result/response archives and
the private constraint, target and actual candidate files. The ENOSPC failure
before ablation-plan sealing and the gradient seal failure are preserved.
Source, plan, artifact and executable identities are retained in each study.
Repository CI remains a separate qualification gate.
