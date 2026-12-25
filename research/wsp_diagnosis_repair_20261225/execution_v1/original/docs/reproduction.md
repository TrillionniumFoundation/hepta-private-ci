# Reproducing the study

## Artifact boundaries

The analysis unit is an editor session. Join on `session_id`; join repeated executions on the same weights using `source_sha256`. Every session in the public inventory has a published opening, a target checkpoint, an editor configuration, and validation, submission and deployment fields. Public data include the 47 small target checkpoints used across the historical sessions and the healthy references needed to verify structural corruptions. The classifier weights together occupy about 9.4 MB. Full language-model weights, raw images, inference conversations, private operational logs, development prototypes and later unpublished work are excluded. Results tables retain all published negative outcomes.

The two datasets use the official 10,000-image test partitions. From the official training files, MNIST contributes 53,821 training, 5,979 validation and 200 repair images; Fashion-MNIST contributes 53,820, 5,980 and 200. Repair has 20 per class. The split index manifests are included. The directory names `harness_private` and `fashion_panel/private` are historical names for controller-owned splits. Their released manifests contain experiment metadata and integer indices. Image arrays are reconstructed locally.

## Paper to artifact map

| Paper content | Configuration or records | Reproduction |
|---|---|---|
| Protocol, architectures, faults and evidence | [Inventory](../submission_analysis/inventory.csv), [session settings](../configs/sessions.json), [openings](../prompts/openings.json), [paired training](../confirmatory/config.json) | `python -m scripts.reproduce` verifies 629 unique sessions, source hashes and prompt joins. |
| Capabilities, disclosures and editor comparisons | [Matched comparison](../submission_analysis/matched_comparison.csv), [historical three-seed table](../submission_analysis/historical_three_seed.csv), [US1 reference comparison](../submission_analysis/original_comparison.csv) | `python -m scripts.tables` rebuilds editor, disclosure, evidence and endpoint summaries. The matched 216 sessions represent 18 sources. |
| Diagnosis, construction and failures | [Recorded diagnosis statements](../submission_analysis/diagnoses.csv), [annotation rules](../submission_analysis/retrospective.py), [adjudicated labels](../submission_analysis/adjudicated_texts.csv), [failure annotations](../submission_analysis/failure_modes.csv) | `python -m scripts.tables` aggregates the released labels. No-diagnosis, insufficient evidence and inapplicable localization remain distinct. |
| Which parameters changed | [Candidate differences](../submission_analysis/candidate_parameters.csv), [session differences](../submission_analysis/session_parameters.csv), [hidden interventions](../submission_analysis/hidden_candidates.csv), [SWAP verification](../submission_analysis/swap_verification.csv) | `python -m submission_analysis.figures`. Of 581 changed evaluated candidates, 571 changed only output parameters. The corresponding number among accepted final submissions is 146/147. |
| Validation selection and sensitivity | [Controller counterfactual](../submission_analysis/controller_counterfactual.csv), [gain sensitivity](../submission_analysis/gain_sensitivity.csv), [retention sensitivity](../submission_analysis/retention_sensitivity.csv) | `python -m scripts.tables` recalculates both threshold tables from final submission records and checks numerical agreement. No test outcome is assigned to an unevaluated historical alternative. |
| Numerical methods and ablations | [Original methods](../review_followup/methods.py), [additional baselines](../submission_analysis/additional_baselines.csv), [random controls](../submission_analysis/random_trials.csv), [US10](../submission_analysis/US10.csv) | `python -m review_followup.figures` reproduces the four original comparison figures from archived scores. The final figures and tables use the same reported units. |
| Uncertainty and transfer | [Joint bootstrap intervals](../submission_analysis/paired_bootstrap.csv), [fresh checkpoints by seed](../submission_analysis/transfer.csv), [per-target summary](../submission_analysis/three_seed_outcomes.csv) | `python -m submission_analysis.uncertainty` reproduces the published estimates from paired correctness patterns and class labels. `python -m submission_analysis.figures` renders the fresh-target comparison. |
| Supplementary bias, replication and rotation checks | [Bias-offset data](../manuscript_checks/bias_restoration/validation_sweep.csv), [rotation provenance](../submission_analysis/rotation_provenance.csv), [replication endpoints](../confirmatory/results.csv) | `python -m manuscript_checks.plot_bias` and `python -m confirmatory.figures` regenerate the supplementary plots in their respective result directories. |

Accuracy fields ending in `_pct` are percentages. Changes ending in `_pp` are percentage points. Missing measurements are distinct from zero deployed gain when the source was retained. Some archived path and digest fields refer to private original records and snapshots. They are provenance identifiers. All public outcome tables can be read independently of those files. Reconstructing the textual diagnosis rubric from scratch, reviewing every original action, or recomputing every original candidate tensor difference requires the private traces or missing candidate snapshots. The released per-session excerpts, labels, recorded tensor differences, evidence types and controller receipts support the tabulated analyses. The manuscript source and representative SWAP panel files were unavailable for matching individual displayed panels to seeds.

## Source and numerical reconstruction

The original MLP has hidden widths 256 and 128, the small MLP has one 32-unit ReLU layer, and the CNN uses 8 and 16 channels. The following entry points preserve their original recipes.

- `train.py` and `train_small_models.py` contain the original and smaller MNIST training pipelines. Use `python train.py --config config.json --output outputs/large.pt` after creating `outputs/`. Use the archived per-source configurations to select the original MNIST seed 42, learning rates, epochs and class fractions.
- `scripts.study train` implements replicated small-MLP BASE, US1 and US10 using the published training code and index lists. Use `--target 7` for MNIST or `--target 9` or `2` for Fashion-MNIST. The replicated seeds are 1001, 2002 and 3003. BIAS and SWAP derive from the paired BASE using `scripts.study corrupt`. SWAP exchanges weight rows 7 and 9 and both biases.
- Fashion-MNIST large-MLP and CNN recipes reside in [the historical source generator](../fashion_panel/legacy/sources.py). Its existing-output checks protect archived files. For retraining these sources use the scratch-output wrapper below. It selects the historical trainer and partition for the specified model and fault.
- For ROTATE, both architectures use 50% uniform rotations up to ±60° and optionally omit Seven or Ankle boot. Use `python -m scripts.sources --dataset MNIST --architecture mlp32 --variant omit --out outputs/rotation`, or substitute Fashion-MNIST and cnn. Per-split angle seeds and original checkpoint digests are recorded in the rotation provenance table.

```bash
python -m scripts.sources --dataset Fashion-MNIST --architecture cnn --variant US10 --out outputs/fashion-cnn-us10
```

For the full frozen numerical follow-up, prepare both datasets first. Each public run writes fresh checkpoints, candidate menus, selection receipts and scores under `outputs/numerical/`. These operations train source networks and generate numerical candidates, and can take substantially longer than reproducing the tables. The release includes the previously measured results.

```bash
python -m submission_analysis.numerics freeze
python -m submission_analysis.numerics select
python -m submission_analysis.numerics score
python -m submission_analysis.verify_choices
```

Freeze checks the released configuration and source/data dependencies. Select generates candidates, evaluates validation or repair-only choices and seals the selections. Score evaluates the sealed choices on official test images. The 15 fresh small MLPs use seeds 4004, 5005 and 6006 across MNIST Seven/Three and Fashion-MNIST Ankle boot/Pullover/Shirt. Six paired BASE networks share initialization. The historical seal and original manifest preserve the original implementation fingerprints. The public manifest records the portable file layout and public implementation hashes. Timing, serialized byte hashes on retraining, and tiny floating-point differences can depend on the environment. The original follow-up used PyTorch 2.6.0 and SciPy 1.13.1. The transfer campaign used PyTorch 2.8.0, SciPy 1.15.3 and NumPy 1.26.4 on CPU.

## Software checks

From the repository root in the numerical environment, prepare MNIST and run:

```bash
python -m unittest discover -s tests -v
python -m scripts.worker_check
```

These checks use fixed fixtures and verify candidate shape and hash handling, NO BIAS permissions, source retention, hidden evaluation, a training step, deterministic repair and the isolated worker. None require a language model. For the release verification, counts, source hashes, settings-to-prompt joins, both split/repair hashes and the published table/figure generation were checked separately.
