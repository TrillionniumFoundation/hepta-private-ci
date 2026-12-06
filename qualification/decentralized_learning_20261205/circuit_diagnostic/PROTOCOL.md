# Frozen HCSN dynamic-message diagnostic

This is a post-hoc diagnostic on the original 64 validation episodes that were
already used to select each readout. It is not fresh evaluation, training,
topology learning, a new candidate, or a foundation-model result.

## Fixed inputs

Use only HCSN model seeds 65201, 65203 and 65209 from the standardized FP32
readout artifacts at hepta-private-ci commit
951e6f06b6b5a0595a3714df7767426f8e71c546. Keep each input/bias/recurrent weight,
serialized readout, center and scale unchanged. The run reads train_x (128),
validation_x and validation_y (64) from the original data files. It does not
decode the test arrays or use train labels. Source and input bytes are frozen
in SOURCE_SEAL.json before numerical execution.

## Intervention and implementation

The ordinary recurrence computes 24 FP32 source features before each of the
40 steps. A receiver gets its own three features unchanged in every condition.
For all other senders, select exactly one of:

- original: the same current episode and timestep;
- zero_cross: three exact FP32 zeros;
- mean_cross: the sender's three fixed train-only mean features;
- permuted_cross: the same timestep from a different validation episode.

The mean is computed from the ordinary 128 training trajectories, all 40
pre-step message vectors: FP64 arithmetic mean across episodes and timesteps,
then one conversion to FP32. It is independent of labels and is not fitted.
For each source j, make one 64-cycle derangement using NumPy default_rng with
seed model_seed + 772000 + j. Reuse that exact permutation across all steps and
receivers; restore each receiver's own features before the recurrent multiply.
All permutations are retained. This cross-episode intervention is an offline
causal diagnostic, not an online inference mode.

To avoid changing recurrent floating-point reduction order between conditions,
each receiver uses a complete same-shape message-matrix @ R.T multiplication
and retains its own output column. All four conditions perform the same eight
small matrix multiplies per step. The ordinary condition is checked against
the unmodified Network32.forward. The numerical state step is inherited from
the exact original backend. BACKEND_DIFF.patch records the explicit changes
from the original forward method; the original sources are never modified.

## Mandatory baseline gate before interventions

For all three seeds, require bitwise equality (including floating point bit
patterns) of instrumented train final features with saved raw_train_features32;
instrumented validation features with both unmodified Network32.forward and
saved raw_validation_features32; validation normalized features with saved
normalized_validation_features32; and final standardized predictions with the
saved grid_validation_prediction32 at selected_grid_index. Also require that
the candidate head and normalization arrays exactly match those selected
saved arrays. Any mismatch is retained as a failed result and stops the run.
Do not change the model, thresholds or protocol to rescue a failed baseline.

All predictions use (features-center32)/scale32, then the original FP32 affine
head. Do not apply a standardized head directly to raw Network32 features.

## Invariants and outputs

Every condition executes the existing FP32 state update and validates dtype,
finite states/features/predictions, maximum probability-mass drift <= 1e-4,
and minimum state >= -1e-7. No clipping or renormalization is added.
Store every condition's predictions, raw and normalized features, final states,
and per-step invariant trace. Retain train messages, their means and the
validation permutations so an independent reviewer can check the preprocessing.
Report MSE and paired squared-error differences; descriptive values are not
independent generalization tests or proof that a retrained isolated Cell loses.

## Compute and stopping

One CPU numerical thread, no GPU, no external calls, no fitting, no label
updates. Entire runner process is limited to 60 seconds wall and CPU; its own
55-second check leaves time to record failure. Include imports, source/input
checks, loads, geometry, three train forwards, three validation baselines,
three original-backend checks, nine interventions, scoring, serialization and
final source verification in the process timing. Record individual stage times.
Code authoring and protocol preparation are separate from execution time.
Run only this declared matrix. No follow-up seeds, tuning or training are
authorized by this protocol.
