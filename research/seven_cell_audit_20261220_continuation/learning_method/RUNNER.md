# Macro-replay runner and evidence contract

The numerical preset remains the published `protocol.json`; the original six
learning files are unchanged. This runner implements fixed-endpoint prediction
profiles. It does not perform CellOwner admission or declare the seven-cell or
RSI goal complete.

## Ordered execution

The operator publishes and verifies the complete source commit, then runs `init`
from that checked working tree with a fresh output directory. Initialization
creates a frozen source closure and run protocol without generating data.

```bash
python -B research/seven_cell_audit_20261220_continuation/learning_method/run.py init \
  --root /ABSOLUTE/STUDY --publication-commit PUBLISHED_40_HEX_COMMIT
```

Record the returned source-manifest SHA outside the study. All later commands
execute `/ABSOLUTE/STUDY/source/research/seven_cell_audit_20261220_continuation/learning_method/run.py`,
abbreviated below as `FROZEN_RUN`.

```bash
python -B FROZEN_RUN fit --root /ABSOLUTE/STUDY --source-pin SOURCE_SHA --seed-index 0
python -B FROZEN_RUN seal-candidates --root /ABSOLUTE/STUDY --source-pin SOURCE_SHA
python -B FROZEN_RUN calibrate --root /ABSOLUTE/STUDY --source-pin SOURCE_SHA \
  --candidate-pin EXTERNALLY_RECORDED_CANDIDATE_SHA
python -B FROZEN_RUN confirm --root /ABSOLUTE/STUDY --source-pin SOURCE_SHA \
  --candidate-pin EXTERNALLY_RECORDED_CANDIDATE_SHA \
  --calibration-pin EXTERNALLY_RECORDED_CALIBRATION_SHA
```

The fit example handles seed index 0 and its three correlations. Complete seed
indices 0 through 7 exactly once, or use `--case-index` for fixed indices 0 through
23. These options are mutually exclusive. Case index is `3 * seed_index + rho`.
Sharding changes scheduling only; it does not reduce the complete study budget,
replace failed cases or change a runtime's resource limits.

A scientific-child wrapper may use `runpy.run_path(FROZEN_RUN, run_name="__main__")`
after assigning the same argv. Prepare the initialized frozen input beforehand:
do not initialize and fit in the same interpreter, because initialization imports
`study_io`. A phase rejects preloaded study or Hepta packages. A wrapper may
import stdlib and NumPy before the phase; it must leave project imports to the
verified bootstrap. Separate seed workers receive identical source/protocol
inputs and produce disjoint case directories and original FIT_RUNS receipts.

Candidate sealing requires all 24 original receipts to match their retained
case, index, source, status and record bytes. All three joint pairs and both
ordinary checkpoints per case are restored, including every Adam moment and
clock. Calibration restores this whole externally pinned set before its first
label. Confirmation restores all candidates and externally pinned scalar
profiles before its first label. Source bytes and imported module origins are
checked before project imports and at stage boundaries.

The publication commit is an operator-supplied reference. The runner verifies
manifest bytes; it does not fetch GitHub to establish that reference. Python
and NumPy versions are recorded; their binary distributions belong to the
external runtime receipt. Source and run protocol JSON can have different
serialization hashes while their parsed objects must match.

## Artifact schema

| Path relative to study root | Content |
| --- | --- |
| `source/`, `SOURCE_MANIFEST.json` | Complete Python closure, local protocol/documentation, per-file sizes and SHA256 |
| `PROTOCOL.json`, `INITIALIZATION.json` | Run preset, separate source/run protocol hashes and initialization receipt |
| `cases/SEED-RHO/panels/{warmup,train}.npz` | Original features, full episodes and labels; companion JSON has panel metadata |
| `cases/SEED-RHO/TRAINING_WEIGHTS.npz` | Exact warmup/replay weights and replay task ids |
| `cases/SEED-RHO/models/*.npz`, `MODELS.json` | `neural_source`, `parallel_joint`, `coupled_joint`, `ordinary_source`, `ordinary26`; complete arrays and identities |
| `cases/SEED-RHO/TRACE_*.json` | All fixed updates, terminal observation, peers, Adam clocks and operator ledger |
| `cases/SEED-RHO/{RECORD,INDEX}.json` | Case metadata, full cost/time and index of every retained case file |
| `FIT_RUNS/cases-INDICES.json` | Original shard argv/time/imports, case receipts and summed active-case cost |
| `CANDIDATE_SEAL.json` | Complete cases and fit invocations, cold restoration and training total |
| `calibration/SEED-RHO/panels/` | Independent old/batch7/clock9 Gaussian task0/1 panels, 64 rows each |
| `calibration/SEED-RHO/RAW_MARGINS.npz` | `labels` plus all four arm margins before calibration |
| `calibration/SEED-RHO/PROFILES.json` | Alpha, fixed bisection trace and model/profile bindings |
| `calibration/SEED-RHO/{RECORD,INDEX}.json` | Calibration case evidence and complete index |
| `CALIBRATION_SEAL.json` | Complete profiles bound to the external candidate pin |
| `confirmation/SEED-RHO/panels/` | Task0/1 by Gaussian/shifted-Laplace, 64 rows each, clock9 |
| `confirmation/SEED-RHO/predictions/*.npz` | `labels`, `ARM__raw`, `ARM__calibrated`, `uniform__uniform`; old panels also have `ordinary_source__raw` |
| `confirmation/SEED-RHO/{RECORD,INDEX}.json` | All four panels, retained predictions, scores and costs |
| `REPORT.json` | Seed-unit comparisons plus old/new/family/rho diagnostics |
| `RESULT.json` | External pins, final scores, actual phase MAC, retained failures and limits |
| `ARTIFACT_MANIFEST.json` | Every preceding artifact byte, including source/failures; byte total excludes this manifest |
| `FAILURES/*.json` | Unique write-once failures, active completed costs, operator receipt and time |

Arms are `frozen_joint`, `ordinary26`, `parallel_joint`, `coupled_joint`, plus a
uniform baseline with exactly zero margin. Frozen-joint aliases the common
joint-logit warmup pair. The ordinary warmup checkpoint is also scored on old
confirmation panels to disclose its actual source risk.

## Costs and failed attempts

Each case executes 121,412,532 training dense MAC with its shared warmup computed
once. Three correlations per seed execute 364,237,596; all 24 execute
2,913,900,768 before calibration/confirmation. Each learned arm has 8,192 warmup
and 22,528 new-phase gradient-loss-row visits. Actual MAC differ between model
families and update orders; there is no artificial padding.

Prediction, calibration, scoring, restoration and validation have separate
counters. Dense MAC totals include completed products only. A failed opaque
GRU call retains an `incomplete_dense_mac_upper_bound` separately. Active case
costs transfer in `finally`; a core operator's exception receipt is retained
separately and counted once. Failures never delete partial evidence, overwrite
an output or automatically restart a case.

Stage timing records UTC, wall and process CPU, argv, Python/NumPy/platform and
the import map. Internal timing excludes interpreter startup and the final
record persistence; external process/runtime receipts cover that boundary.
PID differences alone are not proof of distinct fresh processes.

## Verification and limits

`smoke.py --output FRESH_PATH` runs eight fresh Python processes with deterministic
sinusoidal fixture seed 82593 only. It checks all phases, three bad-pin rejections
before labels, complete restores, uniform scores, actual MAC and frozen imports
despite inherited working-copy paths. `verify_runner.py --output FRESH_PATH`
uses controlled mocks to check partial failure ledgers and five original receipt
mismatches. Those focused mocks supplement the real cold-process smoke; they
are not presented as another full training experiment.

No fixture uses reserved formal seeds. Runner functionality does not establish
new-task probability quality. The fixed primary is calibrated new-task
coupled-joint minus uniform NLL, using seeds as the sampling units. Ordinary
descent concerns regularized J in exact arithmetic from the actual warm-start;
macro task weighting changes the effective ridge coefficient of each context
block. Fixed quality profiles do not inherit raw owner qualification.

Publish in reviewable stages: I/O and model/data support; fit and receipt seal;
calibration/confirmation/reporting; CLI and targeted fixtures. Preserve the
original six file pins and freeze the final complete closure before authorizing
formal data.
