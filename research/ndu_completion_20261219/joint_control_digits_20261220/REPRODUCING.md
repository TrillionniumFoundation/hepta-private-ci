# Reproducing the fixed joint-control digits experiment

This document describes the frozen experiment and how to rebuild omitted enumeration caches. It describes methods and does not replace actual execution reports. Preserve PROTOCOL.md, the source snapshot, raw logs, failed runs and all predeclared arms with the eventual results.

## 1. Fixed protocol

This is a handwritten-digit mechanism experiment with a shared encoder, a text digit, a real 8x8 generated image and content-dependent refinement/STOP. It does not establish language, speech, video or foundation-model performance.

| Setting | Fixed value |
| --- | --- |
| Data | sklearn load_digits, 1,797 real images |
| Split | Label-stratified image split, random_state=20261220; train 1,078 / validation 359 / test 360 |
| Training seeds | 1103, 2207, 3301 |
| Arms | controller_only, supervised_controller, joint, joint_frozen_encoder |
| Warmup | 240 supervised updates per seed, batch 64, Adam lr 0.003 |
| Continuation | 240 updates per arm, batch 64, fresh Adam lr 0.001 |
| Batch schedule | Sampling with replacement; warmup seed, continuation seed+10000; identical continuation indices across arms |
| Training execution | CPU, float32, two Torch threads, one interop thread, deterministic Torch operations |
| Objective | E[correct-text × (1 − weighted MSE) − 0.05 × linear MACs / 10000] |
| Budget | 18,000 registered linear-layer MACs per executed path |
| Routes | STOP, T, TI, I, IT; each modality refined at most once |
| Enumeration | 320 terminal leaves per input at the full budget |
| Joint success | Correct text, correct external image class, and weighted MSE ≤ 0.08 |

Each final checkpoint experiences 240 warmup updates followed by its arm's 240 updates. The warmup is performed once per seed and shared by the four arms. There is no early stopping, checkpoint selection or test-dependent adjustment.

controller_only updates the actor and freezes encoder/generator. supervised_controller updates encoder/generator using the supervised surrogate and sends utility gradients only to the actor. joint updates all groups through utility. joint_frozen_encoder updates generator/actor while freezing the encoder. Supervision is terminal text CE + 5 × weighted MSE, with detached token visitation weights and uniform legal control.

This is the fixed-preference, delta=0 affine expected-utility specialization, without preference-formation actions. It is not entropic NDU or general BSDE training. Preserve the full protocol even if refinement or joint training fails to improve the declared metrics.

## 2. Source and archive layout

In a repository checkout, enter this experiment directory:

~~~bash
cd research/ndu_completion_20261219/joint_control_digits_20261220
~~~

For the results bundle, enter its src directory instead. In either case the current directory itself contains model.py, data.py, train.py, test_joint.py, evaluate.py, summarize.py and run_evaluation.py. Do not append an extra src component to the repository experiment directory.

The preserved archive adds a top-level hepta-ndu-joint-20261220 directory. Its relevant paths are:

| Path within the unpacked bundle | Contents |
| --- | --- |
| src/ | Frozen experiment scripts, protocol and documentation |
| data/ | Prepared training archive, held-out input/target archives and preparation manifest |
| run/training/seed_1103/joint.npz | Example final checkpoint; analogous paths for every seed/arm |
| run/external_evaluator.npz | The shared, fitted training-only evaluator |
| run/exports/{split}/{seed}/{arm}/ | Export manifests, samples, images and traces |
| run/scores/{split}/{seed}/{arm}/ | Independent scores and per-input metrics |
| run/static_selection.json | Validation-only static choices |
| run/summary/ | Paired summaries and descriptive seed aggregates |
| kernel/native_image.elf.bin | Retained native HIA selector |
| OMITTED_FILES.json | Identities and reconstruction commands for omitted large caches |

terminal_law.npz caches are omitted from the ZIP, with their size and hash retained. Section 8 reconstructs them without retraining. Keep the original ZIP and source snapshot unchanged; perform reproduction in fresh directories or a working copy.

## 3. Create a fresh pinned environment

Use an installed Python 3.12.3 interpreter. The native HIA checks additionally require an environment compatible with the retained ELF; the Python training and eight numerical tests do not load it.

~~~bash
set -euo pipefail
DIGITS_SOURCE="$(pwd -P)"
DIGITS_REPRODUCED="$DIGITS_SOURCE/reproduced"
mkdir "$DIGITS_REPRODUCED"
python3.12 -m venv "$DIGITS_REPRODUCED/.venv"
DIGITS_PYTHON="$DIGITS_REPRODUCED/.venv/bin/python"
DIGITS_DATA="$DIGITS_REPRODUCED/data"
DIGITS_RUN="$DIGITS_REPRODUCED/run"
DIGITS_TRAINING="$DIGITS_RUN/training"

"$DIGITS_PYTHON" -m pip install \
  --index-url https://download.pytorch.org/whl/cpu \
  'torch==2.5.1+cpu'
"$DIGITS_PYTHON" -m pip install \
  'numpy==1.26.4' 'scikit-learn==1.5.2' \
  'scipy==1.14.1' 'Pillow==11.3.0' 'joblib==1.4.2' 'threadpoolctl==3.5.0'
"$DIGITS_PYTHON" -m pip freeze > "$DIGITS_REPRODUCED/pip-freeze.txt"
"$DIGITS_PYTHON" - <<'PY' > "$DIGITS_REPRODUCED/environment.json"
import json
import platform
import numpy
import PIL
import scipy
import sklearn
import torch

versions = {
    "python": platform.python_version(), "torch": torch.__version__,
    "numpy": numpy.__version__, "scikit_learn": sklearn.__version__,
    "scipy": scipy.__version__, "Pillow": PIL.__version__,
}
expected = {
    "python": "3.12.3", "torch": "2.5.1+cpu", "numpy": "1.26.4",
    "scikit_learn": "1.5.2", "scipy": "1.14.1", "Pillow": "11.3.0",
}
assert versions == expected, (versions, expected)
print(json.dumps({"versions": versions, "platform": platform.platform(),
                  "machine": platform.machine()}, indent=2, sort_keys=True))
PY
~~~

mkdir deliberately fails if reproduced already exists. Do not overwrite a prior attempt. Preserve the full package/environment record; fixed seeds and these versions do not alone guarantee bitwise identity across different CPUs or native math libraries.

## 4. Prepare data, run the eight tests, then train

~~~bash
"$DIGITS_PYTHON" "$DIGITS_SOURCE/data.py" \
  --output-dir "$DIGITS_DATA"

"$DIGITS_PYTHON" "$DIGITS_SOURCE/test_joint.py" \
  --report "$DIGITS_RUN/checks.json"

"$DIGITS_PYTHON" "$DIGITS_SOURCE/train.py" \
  --data-dir "$DIGITS_DATA" \
  --output-dir "$DIGITS_TRAINING"
~~~

Before training, require successful test exit and an actual report with passed=true and tests_run=8. The checks use synthetic fixtures: closed-form route law, probability/budget constraints, encoder gradient decomposition, double-precision finite differences, executed MAC counts, STOP payload preservation, all 320 leaves versus the executor, and target isolation. They are not held-out digit-performance observations.

Data preparation records raw-array identities, split IDs, label counts, corruption identities and exact-image duplicate groups, including cross-split duplicates. Each input has 64 noisy/masked pixels plus 64 visibility bits. Corruption is fixed per original ID: sigma from 0.05/0.20/0.40, Gaussian noise, clipping, then 30% masking. Writer IDs are unavailable, so this is image-level holdout, not writer-independent evaluation.

Preparation explicitly reads labels for stratification and creates clean targets. The access boundaries are:

- train.py opens only train.npz.
- Validation/test input archives contain x and id; their targets/labels are separate.
- Export and generation do not open evaluation target archives. Model features exclude IDs, labels, clean targets, corruption sigma, scores and future outputs.
- The external LogisticRegression classifier is fitted on clean training images and training labels only; it is never part of the actor, training objective or gradient.
- Independent score commands read the corresponding held-out target archive.

These are program-phase boundaries, not a double-blind study or a claim of human blindness.

Training saves no-pickle initial/warmup/final NPZ checkpoints, every-step logs, actual wall times, batch hashes and parameter-group changes. A completed run has run/training/summary.json with status=completed and evaluation_data_read=false. Evaluation checks the saved training-source and training-data hashes.

## 5. Export/validation, explicitly fix the selection SHA, then test

~~~bash
"$DIGITS_PYTHON" "$DIGITS_SOURCE/run_evaluation.py" \
  --phase export-validation \
  --source-dir "$DIGITS_SOURCE" \
  --data-dir "$DIGITS_DATA" \
  --training-dir "$DIGITS_TRAINING" \
  --run-root "$DIGITS_RUN"
~~~

This phase first exports all 24 combinations of two input splits, three seeds and four arms. Only after those exports exist does it score validation and select a static route per seed/arm. Test inputs are generated here; test targets are not scored here.

The first serial export fits LogisticRegression(C=10, max_iter=1000, random_state=20261220) and saves run/external_evaluator.npz. Later exports reuse those exact saved evaluator bytes. Preserve its training hash, iterations and warnings.

Validation maximizes static utility with stable tie order STOP, T, TI, I, IT. It writes run/static_selection.json with test_scores_read=false. Print and retain the actual file SHA-256:

~~~bash
"$DIGITS_PYTHON" - "$DIGITS_RUN/static_selection.json" <<'PY'
import hashlib
import pathlib
import sys
print(hashlib.sha256(pathlib.Path(sys.argv[1]).read_bytes()).hexdigest())
PY
~~~

Record that value before invoking test. Replace the following placeholder with the already-fixed SHA; do not derive another choice from test scores:

~~~bash
DIGITS_SELECTION_SHA='PASTE_THE_ALREADY_FIXED_SELECTION_SHA256'
"$DIGITS_PYTHON" "$DIGITS_SOURCE/run_evaluation.py" \
  --phase test \
  --source-dir "$DIGITS_SOURCE" \
  --data-dir "$DIGITS_DATA" \
  --training-dir "$DIGITS_TRAINING" \
  --run-root "$DIGITS_RUN" \
  --selection-sha "$DIGITS_SELECTION_SHA"
~~~

Test verifies that SHA, scores already-exported outputs, rechecks unchanged validation summaries and paired IDs, and writes run/summary/. Preserve started/finished records, command exit codes, stdout/stderr, selection, per-input metrics and all policies. Existing logs/score directories are not retry destinations.

Do not change checkpoints, update counts, learning rates, fees, thresholds, evaluator, route selection or other protocol choices after seeing test results. Keep all four arms and all static/stochastic/greedy results, including negative findings.

## 6. Probability-only adaptivity diagnostics

After all 24 exports exist:

~~~bash
"$DIGITS_PYTHON" "$DIGITS_SOURCE/adaptivity_bound.py" \
  --exports "$DIGITS_RUN/exports" \
  --output "$DIGITS_RUN/adaptivity_bound.json"
~~~

This reads only export manifests and terminal-law probability/cost fields, not targets or scores. It records route probabilities, D_pi, actor MAC/fee cross-checks, B_pi=D_pi-actor_fee, the frequency bound and original normalization errors without renormalizing probabilities.

These are float64 diagnostics, not rigorous interval enclosures. The exact-arithmetic upper bound compares a frozen policy with the same generator's best fixed route; it is not a bound against the validation-selected route without a separate selection-error argument. A positive upper bound does not establish a beneficial control opportunity.

## 7. Native HIA execution and the separate Q16 replay

Use the retained kernel/native_image.elf.bin from the preserved bundle or the fixed research source, not an arbitrary same-named image. Its SHA-256 is:

    31229fdb90d170d9e0cd7089d5d2d3287dd2530f4c1732bfcf297692ca6c9206

Its Git blob is d4dcf184a79cd9f20b8196649e303529b47e6c70, from the fixed c02642f8 research revision under hia_portfolio_kernel_20261220/originals/native_image.elf.bin. No kernel rebuild is needed for this retained-artifact reproduction. A rebuilt kernel is a separate provenance case.

Set the absolute path to that retained image, then execute the native path for all 24 cases:

~~~bash
DIGITS_HIA_IMAGE='/absolute/path/to/kernel/native_image.elf.bin'
for split in validation test; do
  for seed in 1103 2207 3301; do
    for arm in controller_only supervised_controller joint joint_frozen_encoder; do
      "$DIGITS_PYTHON" "$DIGITS_SOURCE/hia_native_rollout.py" \
        --checkpoint "$DIGITS_TRAINING/seed_$seed/$arm.npz" \
        --inputs "$DIGITS_DATA/${split}_inputs.npz" \
        --seed "$seed" \
        --image "$DIGITS_HIA_IMAGE" \
        --export-dir "$DIGITS_RUN/exports/$split/$seed/$arm" \
        --output-dir "$DIGITS_RUN/native/$split/$seed/$arm"
    done
  done
done
~~~

The native choose return value actually determines each executed branch. It uses the unsigned IEEE binary32 rank of each finite nonnegative actor probability, retaining the floating-point order and legal tie-breaking without Q16 truncation. Text remains stochastic. The script verifies source/checkpoint/input/kernel identities, independently reconstructs legality, measures actual Linear calls and compares tokens, uint8 images, routes and MACs with the preserved greedy-actor exports.

Each fresh native output directory contains native_outputs.npz, native_greedy_actor.png, native_traces.jsonl and report.json. A successful execution must be established by its actual report and exit code; no success count is supplied here. Only selection is native HIA: neural encoder, actor and refiners still execute in Torch. The measured Linear MAC scope excludes the native selector's own work, RNG and IO, so this is not a speedup or all-model-HIA result.

Run Q16 trace replay separately:

~~~bash
"$DIGITS_PYTHON" "$DIGITS_SOURCE/hia_bridge.py" \
  --exports "$DIGITS_RUN/exports" \
  --image "$DIGITS_HIA_IMAGE" \
  --output "$DIGITS_RUN/hia_q16_replay.json"
~~~

hia_bridge.py reads already-saved greedy traces, quantizes probabilities with floor(p × 65536), and calls the retained selector on those observed states. It records integer/float ties, margins and mismatches. It does not drive new neural generation; Q16 rounding can collapse close ranks. Do not merge its outcome with the binary32-rank native rollout, or describe either as equivalence to the stochastic actor policy.

## 8. Rebuild omitted terminal laws from saved checkpoints

This workflow does not retrain the model and does not refit the saved evaluator. Use a working copy of the unpacked bundle and the exact source/environment. The saved train.npz is still required because export verifies the evaluator's training identity.

~~~bash
DIGITS_BUNDLE='/absolute/path/to/hepta-ndu-joint-20261220'
DIGITS_REBUILT="$DIGITS_BUNDLE/rebuilt_terminal_laws"
mkdir "$DIGITS_REBUILT"
for split in validation test; do
  for seed in 1103 2207 3301; do
    for arm in controller_only supervised_controller joint joint_frozen_encoder; do
      "$DIGITS_PYTHON" "$DIGITS_BUNDLE/src/evaluate.py" export \
        --checkpoint "$DIGITS_BUNDLE/run/training/seed_$seed/$arm.npz" \
        --inputs "$DIGITS_BUNDLE/data/${split}_inputs.npz" \
        --train "$DIGITS_BUNDLE/data/train.npz" \
        --evaluator "$DIGITS_BUNDLE/run/external_evaluator.npz" \
        --seed "$seed" \
        --output-dir "$DIGITS_REBUILT/$split/$seed/$arm"
    done
  done
done
~~~

Every destination must be fresh. Re-export also writes samples, traces, grids and a new manifest. The new manifest contains new actual timings, so whole-manifest byte equality is not expected. Check terminal_law.npz independently against the preserved manifest's hash and size; source identity and matching dimensions alone are insufficient.

The following verifies all regenerated laws without replacing anything:

~~~bash
"$DIGITS_PYTHON" - "$DIGITS_BUNDLE" "$DIGITS_REBUILT" <<'PY'
import hashlib
import itertools
import json
from pathlib import Path
import sys

bundle, rebuilt = map(Path, sys.argv[1:])
arms = ("controller_only", "supervised_controller", "joint", "joint_frozen_encoder")
for split, seed, arm in itertools.product(("validation", "test"), (1103, 2207, 3301), arms):
    relative = Path(split) / str(seed) / arm
    original = bundle / "run" / "exports" / relative
    old_manifest = json.loads((original / "manifest.json").read_text())
    new_manifest = json.loads((rebuilt / relative / "manifest.json").read_text())
    for key in ("inputs_sha256", "checkpoint_sha256", "train_sha256",
                "evaluator_sha256", "source_sha256", "training_seed", "input_count"):
        if old_manifest[key] != new_manifest[key]:
            raise RuntimeError(f"Rebuild provenance differs: {relative}/{key}")
    entry = old_manifest["files"]["terminal_law.npz"]
    raw = (rebuilt / relative / "terminal_law.npz").read_bytes()
    observed = hashlib.sha256(raw).hexdigest()
    if len(raw) != entry["bytes"] or observed != entry["sha256"]:
        raise RuntimeError(f"Rebuilt law differs: {relative}")
    print(json.dumps({"case": str(relative), "bytes": len(raw), "sha256": observed}))
PY
~~~

If downstream tools need the original export layout, restore only each verified terminal_law.npz into its originally missing location in the working copy. Use exclusive creation, for example Path.open("xb"), and keep the original manifest, samples, traces and evaluator. Do not copy the new timing-bearing manifest over the preserved one. If a law hash differs, retain both artifacts and investigate source/environment/numeric differences instead of editing the old hash or treating the mismatch as a match.

The archive's OMITTED_FILES.json also records the omitted files and reconstruction commands. Training/checkpoint identity, original data, evaluator bytes and saved source are all needed. A newly fitted evaluator or newly trained checkpoint is a new execution, not reconstruction of the archived export.

## 9. Reading the results correctly

The primary learned_expected result sums all 320 terminal outcomes with their actual stochastic actor and token probabilities. It is an expectation over the finite model law for each held-out input, not 320 independent tasks and not a Monte Carlo estimate from the displayed grid.

sampled_stochastic and sampled_greedy_actor each contain one actual token/image per input. Greedy changes actor selection only; text is sampled in both. Images are serialized using round-to-nearest-even(255 × sigmoid_image), then independently scored from uint8/255. Those scores can differ from the float32-law expectation because of both sampling and serialization. Preserve all images in input-ID order; unused white grid cells are not additional examples.

The external classifier supplies generated-image accuracy, text/image consistency and the image component of joint success. Report its clean-target and corrupted-input accuracy separately. Those reference accuracies disclose evaluator limitations; they are not mathematical upper bounds on every generator metric.

The five static routes use base_mass and generation-only MACs; they do not pay for an actor they never execute. Static choice is made on validation before test scoring. Across-arm differences combine generator/encoder training changes with control changes; same-checkpoint learned-versus-static comparisons isolate a different question.

The three training seeds reuse the same 360 test images. Report matched-seed, paired per-image differences and descriptive three-seed mean/min/max. Do not call this 1,080 independent test tasks or turn those ranges into confidence intervals. The split is not writer-independent.

Finally, registered Linear MACs are distinct from actual elapsed time and from the full cost of enumerating all paths during training/export. Keep the real wall-time records. Numerical scores, comparison signs, native-match counts and execution outcomes belong in the separately produced results report after execution; none are fabricated or pre-filled by this reproduction document.
