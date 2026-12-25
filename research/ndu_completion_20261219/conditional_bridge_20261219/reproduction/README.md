# Reconstructing the frozen development experiment

This directory removes dependence on the original execution machine's temporary target path. It contains exact copies of all three previously scored target files, the original selection manifest, source attribution, and a portable form of the independent verifier. The original training, scoring, prediction and verification files remain unchanged.

These are **post-score reproduction labels for the development cohort**. They were not available to the original inference code, which consumed only the damaged inputs. The training process read only `TARGETS_train.json` before freezing all checkpoints and predictions. The prospective follow-up is separate and is not reproduced by these labels.

## Data identities and attribution

| File | Bytes | SHA-256 |
|---|---:|---|
| `scoring_only/TARGETS_train.json` | 7,340 | `62e22283e57d30deadb896faefe2cfd47c086ddf36c9b08bacc941e38effea35` |
| `scoring_only/TARGETS_calibration.json` | 7,347 | `81498d5db5b27e3644ded6696770f9b28d9de6a6a63ed9cdd771e9abe460ebbe` |
| `scoring_only/TARGETS_sealed_test.json` | 7,332 | `cdad7c12f42d33e22008519ee3df36750a5ecd022f99962ef381665a14806d18` |

See [DATA_ATTRIBUTION.md](DATA_ATTRIBUTION.md), [SELECTION_MANIFEST.json](SELECTION_MANIFEST.json) and [REPRODUCTION_MANIFEST.json](REPRODUCTION_MANIFEST.json). The selected public annotations retain CC BY-NC 4.0. No private user labels or media are part of this bundle.

## Working directory and dependencies

Run the following commands from the repository root. The original execution used Python 3 and NumPy 2.3.5. Its precise runtime and BLAS-thread declaration are retained in `run/TRAINING.json`; no external model download is required to reconstruct training. Plotting additionally requires Matplotlib, but it is not needed for training or scoring.

```bash
cd research/ndu_completion_20261219/conditional_bridge_20261219
export OPENBLAS_NUM_THREADS=1
export OMP_NUM_THREADS=1
export MKL_NUM_THREADS=1
```

Every generated output path below must be new. The scripts refuse to overwrite a run or score directory. The original `run/` and `scores_20261219/` are immutable evidence.

## Rebuild all three models and predictions

The public actor-input JSON files and original selection manifest are already in `../generative_controller/new_cohort/runtime_v2/selection/`. The following command trains the conditional NLL and NDU arms for the frozen 100 steps, starting from the same training-count initialization, and generates all 2,016 outputs before creating its own freeze manifest.

```bash
python3 -B run_experiment.py \
  --selection ../generative_controller/new_cohort/runtime_v2/selection \
  --train-targets reproduction/scoring_only/TARGETS_train.json \
  --out reproduction/rebuilt_run

python3 -B score_bridge.py \
  --run reproduction/rebuilt_run \
  --selection-manifest ../generative_controller/new_cohort/runtime_v2/selection/SELECTION_MANIFEST.json \
  --target-dir reproduction/scoring_only \
  --out reproduction/rebuilt_scores
```

This reconstructs the experiment from published source, public inputs and reproduced annotations, without the original machine's scratch directory or access to the archived weights. Runtime measurements will differ. NumPy/BLAS/platform differences may cause small numerical differences. Repackaged NPZ/ZIP containers may have different bytes; matching scientific values does not establish byte identity with the historical artifacts.

The training launcher and its source freeze are retained unchanged and use Python assertions for some admission checks. Execute normally as above, without `python -O` or `PYTHONOPTIMIZE`; the independent scorer uses explicit exceptions for its admission checks.

## Rescore the original checkpoints

The three original NPZ files are publicly retained under `run/models/`, first published at commit `53a308e7b77ea84581386e368d7fc5e5c1cbf24d`. Each Git blob matches the original bytes, so a current checkout can rescore without private Library access. The three original NPZ identities are checked before scoring. The user's Library also retains the archive named `Hepta_NDU_Conditional_Bridge_Checkpoints_20261219_cbdf.zip`; its archive and member identities are in `../CHECKPOINT_ARCHIVE.json` (relative to this reproduction directory), with archive SHA-256 `7eb4bb220b3bf22098d131e890fa6607e60436dcddbe6ed38b98940be173de97`. No checkpoint was reserialized or retrained for publication.

```bash
python3 -B score_bridge.py \
  --run run \
  --selection-manifest ../generative_controller/new_cohort/runtime_v2/selection/SELECTION_MANIFEST.json \
  --target-dir reproduction/scoring_only \
  --out reproduction/original_checkpoint_rescore
```

## Repeat the independent mathematical and score checks

The standalone synthetic scorer check needs no dataset or checkpoint. The final command below verifies the historical outputs and scores using original checkpoints, reads the now-local reproduction labels, and writes a new verification receipt. It does not overwrite the original verification receipt. The portable verifier differs from the originally executed verifier only in configurable data/output paths, as recorded by `REPRODUCTION_MANIFEST.json`.

```bash
python3 -B -m unittest test_bridge
mkdir reproduction/repeated_theory
cp verify_theory.py reproduction/repeated_theory/verify_theory.py
python3 -B reproduction/repeated_theory/verify_theory.py
python3 -B score_bridge.py --self-test --out reproduction/repeated_synthetic
python3 -B reproduction/verify_frozen_results.py \
  --out reproduction/repeated_independent_verification.json
```

The historical `scores_20261219/EXECUTION_RECEIPT.json` retains the exact original command, including its former scratch path, as provenance. Reproduction commands above replace that path explicitly. The historical `scores_20261219/verify_results.py` also remains unchanged; use the portable verifier for execution on a new machine.

## Identity wording clarification

The generated score report's phrase “固定输出身份” denotes the complete `run/FIXED_BEFORE_SCORING.json` manifest identity, not the `OUTPUTS.json` digest alone. [ERRATA.md](../scores_20261219/ERRATA.md) gives both identities without rewriting the original scoring source or report.
