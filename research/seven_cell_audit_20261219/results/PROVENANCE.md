# Provenance and reproduction of the two recorded runs

This directory contains a compact, inspectable derivative of two completed frozen-source experiments. It contains no provider account, routing receipt, remote host path, or private job identifier. Raw evidence and source archives are retained separately; the original file sizes and SHA-256 values are indexed in [RESULTS.json](RESULTS.json). The two source manifests below are byte-for-byte copies of the original manifests.

## Source identity

| Recorded run | Actual coverage | Unchanged manifest `base_commit` | Published package-source commit | Manifest |
|---|---|---|---|---|
| v1 | Full suite: owner, differentiation, finite improvement | `b98332e42a15986c576b7adbdaf6bd53a10c4d65` | [`69201f6c53a6d7dd4940a613779fee4079c590a1`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/69201f6c53a6d7dd4940a613779fee4079c590a1) | [v1-source-manifest.json](v1-source-manifest.json), 58 files |
| v2 | Owner suite: owner and differentiation; no second improvement run | `69201f6c53a6d7dd4940a613779fee4079c590a1` | [`54c089bdb1d7e2bc3307b1321e80c587386e6584`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/54c089bdb1d7e2bc3307b1321e80c587386e6584) | [v2-source-manifest.json](v2-source-manifest.json), 61 files |

The manifest's `base_commit` is historical freeze metadata. It is **not** a claim that the unmodified base commit contains the patched code that ran. The file-to-SHA-256 map identifies the frozen package and plan bytes. The 57 package files in v1 and 60 package files in v2 map to their respective package-source commits above. The remaining file in each manifest, `research/seven_cell_audit_20261219/improvement_plan.json`, maps to audit-tooling commit [`a553cfa0b26df47ea7c45a5ca402dec0ac77497a`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a553cfa0b26df47ea7c45a5ca402dec0ac77497a). These assembled files were checked against the original manifests. Neither package-source commit alone contains the complete frozen manifest. This correspondence does not claim that the entire repository tree was executed.

The [audit README at a553cfa0b26df47ea7c45a5ca402dec0ac77497a](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a553cfa0b26df47ea7c45a5ca402dec0ac77497a/research/seven_cell_audit_20261219/README.md), builder, historical v1 runner, v2 runner, and plan are pinned to that tooling commit. When following its instructions, use `AUDIT_REV=a553cfa0b26df47ea7c45a5ca402dec0ac77497a` rather than a moving branch head. Both original generated job files were independently reconstructed byte-for-byte using the pinned package sources and tooling. Tooling identity is separate from each run's package-source identity.

Both manifests intentionally retain their original `base_commit` value. Changing it to the publication commit would falsify the original manifest and change the frozen payload identity.

## Artifact identities and verification

| Artifact | Bytes | SHA-256 | Evidence for the identity |
|---|---:|---|---|
| v1 original `evidence.tar.gz` | 8,252,793 | `7060b7cfa7d36d10c9d810f40a6457543997a12cc9efd064ba755d35a6777146` | Completed runner's artifact receipt |
| Preserved `Hepta_Seven_Cell_Colab_20261219_v1.tar.xz` | 6,459,756 | `ca78503d50799116a67f263d4808c76f7bb21872e8eaa685016abe3f05d3ee72` | Locally reconstructed from 99 individually checked chunks and verified as a complete file |
| v1 uncompressed tar stream | 32,030,720 | `3506b32a1d8872880366f6f4ab6fd4f75753b14a47d8032dc41938232734095a` | Locally decompressed stream hash |
| `Hepta_Seven_Cell_Colab_20261219_v2.tar.gz` | 400,592 | `2dd51d1fbe3d16fb5039eb670447163b4c6036f8cb7becc0eddbfd16bb87a125` | Locally verified complete gzip file |

The v1 gzip and xz hashes identify different compressed containers. They must not be substituted for one another. For v1, all 2,962 evidence-file entries and all 58 frozen source entries passed their retained manifest checks. The only unlisted files were the manifests themselves. The v2 archive and its manifests were verified before the summary was requested. No raw evidence or frozen source was edited while creating this directory.

The raw-file index uses paths relative to each run's extracted archive. It includes the run record, source manifest, environment and unit-test logs, population report, differentiation result, and the v1 protocol, sealed programs, sealed models, outer search, and improvement result. Full archives are not copied into this repository directory.

## What the observations support

The v1 confirmation contains eight seed groups, three distribution families per seed, and four arms: 96 arm/case observations. [CONFIRMATION_ROWS.csv](CONFIRMATION_ROWS.csv) preserves those observations, with one row for each original `RESULT.models` entry. The 24 paired family cases are not treated as 24 independent seeds. Different seed numbers alone do not establish an IID sampling mechanism.

The generation2-versus-parent comparison was frozen before confirmation data creation, using meta-validation. Every paired case has the same selected-model digest and exactly the same observed MSE in those two arms. Mean adaptation dense MAC falls from 17,915 to 5,991. The ordinary-search control selects the same program and matches the recorded candidate models, losses, and costs. This records lower adaptation dense MAC for these finite tasks, with search cost accounted for separately. It does not establish improved predictive quality or a special recursive-self-improvement mechanism.

The 66.56% reduction uses **adaptation dense MAC** as its denominator. Initialization and outer evaluation remain separate CSV fields. They are shared/common accounting fields in the original records, not proof that initialization was physically repeated for every arm. Dense MAC excludes scalar arithmetic and I/O. Parent-process CPU excludes cold-child CPU, and energy was not measured. The reported 522-task break-even is an illustrative calculation using 6,223,436 search dense MAC and 11,924 mean saved dense MAC per task; it is not a measured 522-task deployment.

The v2 joint gate evaluates the actual PERC/MEM/PRED/CTRL/VERIFY path on six held-out numeric cues. Mean joint logistic NLL changes from 0.763306085722319 to 0.00007566185991748826 nats, and action errors change from 5/6 to 0/6. Both sides report 2,454 owner work units. The retained group-adoption receipt binds the joint qualification and source population snapshot. This establishes the recorded synthetic joint-cue improvement and SQLite adoption path, not a new-task-family or global NDU result.

Both differentiation runs retain `REFERENCE_EQUIVALENT`, `NoUpdate`, and `HOLD`: the task-conditioned layout control does not establish a quality advantage from cell splitting. The reported test totals are 36 passing tests in v1 and 42 in v2; whole-run wall times are 74.46943894000015 and 20.873925592999967 seconds, respectively. These observations do not demonstrate continuous 20-hour optimization.

All confirmation interpretation remains **DESCRIPTIVE_ONLY**. Raw MSE is unbounded; no significance claim or confidence bound is supplied. Neither run establishes HIA/native-daemon adoption, generic RSI, superiority over existing agent systems, seven independently learned competencies, or complete physical-cost savings. The host and evaluator remain trusted under one principal. Atomic SQLite group adoption does not provide group rollback, atomic external effects, or serving calls pinned to a single population snapshot.

## Recorded environment and remaining gap

Both parent environments report Python 3.13.18, NumPy 2.3.5, and `Linux-6.6.159+-x86_64-with-glibc2.39`. The driver sets `OPENBLAS_NUM_THREADS=1`, `OMP_NUM_THREADS=1`, and `MKL_NUM_THREADS=1` for its stages.

v1 did not record Python/NumPy versions inside its evaluate/resume subprocesses. Those missing values are `null` in the summary; the parent's versions must not be silently attributed to those children. v2 separately records Python 3.13.18 and NumPy 2.3.5 in both children. Its owner/evaluator/resume PIDs are 3115/3120/3129. Distinct PIDs show separate processes, not independent authorization. v2 closes the logging gap for v2 only; it does not retroactively recover v1's missing child environment.

## Reproduce the declared source and workloads

Start from a repository checkout with access to the pinned commits. Create fresh worktrees for the package sources, then import the pinned research directory **before** checking the manifest. This supplies the exact plan missing from the package-only commits:

```bash
AUDIT_REV=a553cfa0b26df47ea7c45a5ca402dec0ac77497a
git worktree add --detach ../hepta-replay-v1 69201f6c53a6d7dd4940a613779fee4079c590a1
git -C ../hepta-replay-v1 checkout "$AUDIT_REV" -- research/seven_cell_audit_20261219
git worktree add --detach ../hepta-replay-v2 54c089bdb1d7e2bc3307b1321e80c587386e6584
git -C ../hepta-replay-v2 checkout "$AUDIT_REV" -- research/seven_cell_audit_20261219
```

Keep the corresponding manifest from this results directory outside those worktrees. Before running any workload, compare the assembled bytes to that manifest; this standard-library command takes the worktree directory and manifest filename as its two arguments:

```bash
python - CHECKOUT_DIRECTORY MANIFEST_FILENAME <<'PY'
import hashlib
import json
import sys
from pathlib import Path

source = Path(sys.argv[1])
manifest = json.loads(Path(sys.argv[2]).read_text())
for relative, expected in manifest["files"].items():
    actual = hashlib.sha256((source / relative).read_bytes()).hexdigest()
    if actual != expected:
        raise SystemExit("source differs: " + relative)
print("Verified", len(manifest["files"]), "frozen source files")
PY
```

Run the commands below from the verified checkout, in a fresh Python 3.13.18 environment with NumPy 2.3.5. Use empty output directories. This reconstructs the declared parent environment; the unrecorded v1 child environment cannot be fully reconstructed from the evidence.

```bash
python -c "import platform; assert platform.python_version() == '3.13.18'"
python -m pip install --no-deps --only-binary=:all: numpy==2.3.5
export PYTHONPATH="$PWD/scripts"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1

python -B -m unittest -v \
  hepta_pred1.test_models \
  hepta_cells.test_dependency_integration \
  hepta_cells.test_semantic_numerics \
  hepta_cells.test_temporal_numerics \
  hepta_cells.test_improvement_confirmation

python -B -m hepta_cells.population_closure --output replay/population
python -B -m hepta_cells.differentiation_reference --output replay/differentiation
```

For **v2**, append `hepta_cells.test_group_adoption` to the same `unittest` invocation. Its recorded suite stops after population and differentiation. For **v1 only**, also run:

```bash
python -B -m hepta_cells.improvement_study \
  --output replay/improvement \
  --plan research/seven_cell_audit_20261219/improvement_plan.json
```

The source manifests fix the actual plan bytes, including seeds, distribution families, row counts, budgets, and selection thresholds. The summary also retains the v1 plan and frozen primary-comparison identity. Do not change these and then describe the result as the same frozen experiment.

Reproduction should check source identities, declared contracts, and numerical results. Wall times, PIDs, and serialized archive bytes are not stable targets. NumPy/BLAS build and platform differences can affect floating-point bytes and derived model digests; retain and report deviations rather than claiming cross-platform bitwise identity. No task, deployment, router submission, or GitHub push is performed by this summary directory.
