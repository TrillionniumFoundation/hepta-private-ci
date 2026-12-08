# Reproducing evidence without replacing retained observations

This guide names the actual entry points and separates source verification, mathematical checks, retrospective replay and new fitting. It does not claim that merely running a command reproduces hardware timing, creates an unseen test set or completes the original HCSN objective.

## Choose the source and an external output directory

The audit's main commit is `494689d10dde0883f9140b9ed6c42f1c97833fac`. This scientific research tree began at `e94e29626db3bf8acedb68d4da7fcfeb9053bb7b`; it is not a proposed wholesale replacement of the current default branch. The isolated branch is `research/hcsn-tangent-renewal-20261208`.

Relevant immutable publications are:

| Commit | Role |
|---|---|
| `c952a8f8ffd5209977e9d4e1f6b56a1fa2ef9782` | Original full-population audio sources and protocol before fitting |
| `39df4017dc3dfbf1ce61fbb15d322748dbbaf514` | All original audio outcomes, zero-delay obstruction and first equivalent C helpers |
| `c967b29e665ef5f1a31994957a3e727b67442f6c` | Compiled-only follow-up protocol and sources before its fitting |
| `af2c20585fc2cb973a23521aaa3a5f67c5b914d6` | All three compiled outcomes, delayed operator and continuum derivative, conditional moments, full-step C candidate |

In the shell examples, set the first path to the scientific directory in a checkout of the chosen commit. Use a fresh directory outside that checkout for all new results and native builds.

```bash
hcsn_science_dir=/absolute/path/to/checkout/qualification/hcsn_tangent_renewal_20261208
hcsn_replay_dir=/absolute/path/outside/checkout/hcsn_reproduction
mkdir -p "$hcsn_replay_dir"
```

Python entry points use NumPy and SciPy; rigorous spectral witnesses also use mpmath. Exact executed environment versions are retained in the corresponding receipts. The completed Colab runs recorded Python 3.13.18, NumPy 2.4.6 and SciPy 1.16.3. The compiled candidates require the documented POSIX/Linux C compiler path and flags. Do not assume that a different compiler, BLAS implementation, CPU or thread setting reproduces the same timing or CPU-budget-admitted update count.

The original audio launcher sets the thread environment before importing numerical packages. Read the frozen driver and transport protocol before launching a new fit. Set thread counts explicitly when reproducing directly from a shell:

```bash
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1
```

## Verify identities first

Each experiment's `MANIFEST.json`, `SOURCE_MANIFEST.json`, protocol or result file identifies its own producer bytes. Current convenience code and an original producer are not interchangeable. In particular:

- `analytic_readout_moments/RESULTS.json` refers to the four producer files now retained under `initial_source/`. Current code adds arithmetic-domain rejection; its separate evidence is `DOMAIN_CHECKS.json`.
- `population_step_compiled/RESULTS.json` refers to its retained `validation_v1_sources/`. The later compiler-receipt revision did not rerun the model or replace the first timing samples.
- `nonlinear_force_channels` retains its first implementation and the subsequent domain repair separately.
- Stage2's source manifest binds the original audio mother bundle and the compiled overlay. Result analysis performed after sealing is identified separately from the training source set.

For the original audio producer, this read-only check verifies every bound source file:

```bash
python3 - "$hcsn_science_dir" <<'PY'
from pathlib import Path
import hashlib
import json
import sys

root = Path(sys.argv[1])
manifest = json.loads((root / 'audio_population/SOURCE_MANIFEST.json').read_text())
for relative, expected in manifest['source_sha256'].items():
    actual = hashlib.sha256((root / relative).read_bytes()).hexdigest()
    if actual != expected:
        raise RuntimeError(f'Source identity mismatch: {relative}')
print(f"Verified {len(manifest['source_sha256'])} original source identities")
PY
```

The retained receiver's semantic package can be checked without executing a model:

```bash
python3 "$hcsn_science_dir/receiver/reconstruct_receiver_artifacts.py" --verify-only
```

Its historical receiver collection contains test artifacts because that experiment was a retrospective replay. Their presence does not make them eligible for a new training or development protocol. The newer full-population audio experiments package only the four explicitly named calibration/development files.

## Mathematical and numerical entry points

Run only the checks needed for the claim being assessed; these are not an instruction to rerun every experiment. Always supply a separate `--output`, because several historical scripts default to their retained result filenames.

| Claim | Script under the scientific directory | Output option |
|---|---|---|
| Nonlinear optimal-reset BVP and boundary derivative | `theory/nonlinear_reset.py` | `--output NEW.json` |
| Affine moving-boundary renewal and its derivatives | `theory/affine_boundary_renewal.py` | `--output NEW.json` |
| Elementary same-generator dual channels | `theory/dual_channel_closed_form/verify_channels.py` | `--output NEW.json` |
| No finite ordinary-moment flux closure | `theory/no_finite_closure/verify_no_finite_closure.py` | `--output NEW.json` |
| Full transient regenerative response | `theory/regenerative/verify_transient.py` | `--output NEW.json` |
| Guarded feedback certificate | `theory/guarded_feedback/verify_guarded.py` | `--output NEW.json` |
| Reflected moving-boundary construction | `theory/transmission_delayed_guard/verify_linear_construction.py` | `--output NEW.json` |
| Delayed full-state JVP/VJP and causal delay | `theory/delayed_population_operator/verify_delayed.py` | `--output NEW.json` |
| Fixed delayed synthetic training experiment | `theory/delayed_population_operator/train_synthetic.py` | `--output NEW.json` |
| Delayed density/time refinement | `theory/delayed_population_operator/verify_refinement.py` | `--output NEW.json` |
| Prescribed-boundary continuum directional check | `theory/continuous_frechet/verify_directional.py` | `--output NEW.json` |
| Conditional analytic moments and independent density comparison | `theory/analytic_readout_moments/verify_moments.py` | `--output NEW.json` |
| Later moment arithmetic-domain repair | `theory/analytic_readout_moments/verify_domain.py` | `--output NEW.json` |

For example:

```bash
python3 "$hcsn_science_dir/theory/delayed_population_operator/verify_delayed.py" \
  --output "$hcsn_replay_dir/delayed_validation.json"
```

The continuum proof and its numerical directional check have different roles. The check supplies a nonmonotone boundary and manufactures its forcing; it is not an independent fixed-forcing nonlinear closed-loop solve. Likewise, the conditional-moment moving-boundary comparison ends before the first refractory period. Consult each protocol and independent review before interpreting the output.

To execute the *original* moment producer, first create a separate copy of the theory directory, replace its four current moment producer files with the corresponding `initial_source/` bytes, and verify the hashes recorded in the original result. The producer files must occupy their original sibling layout for relative imports. A new execution of the guarded current implementation should instead be labeled with its current source hashes.

## New audio fits use exactly four existing inputs

The required NPZ files are already stored as complete semantic files in `receiver/input_bundle/data`. Copy only the four admitted names to a fresh data directory; do not copy the historical test files.

```bash
python3 - "$hcsn_science_dir" "$hcsn_replay_dir" <<'PY'
from pathlib import Path
import shutil
import sys

root = Path(sys.argv[1])
destination = Path(sys.argv[2]) / 'audio_data'
destination.mkdir(exist_ok=False)
for name in ('old_cal.npz', 'new_cal.npz', 'old_dev.npz', 'new_dev.npz'):
    shutil.copyfile(root / 'receiver/input_bundle/data' / name, destination / name)
PY
```

`prepare_cloud_bundle.py` verifies the frozen original source and data identities and constructs the deterministic mother bundle outside Git:

```bash
python3 "$hcsn_science_dir/audio_population/prepare_cloud_bundle.py" \
  --data "$hcsn_replay_dir/audio_data" \
  --output "$hcsn_replay_dir/original_audio_bundle.zip"
```

The compiled follow-up overlay is constructed separately:

```bash
python3 "$hcsn_science_dir/audio_population/stage2_compiled/build_overlay.py" \
  --output "$hcsn_replay_dir/compiled_overlay.zip"
```

The original driver runs all four frozen arms for one seed. The compiled driver runs the population arm only. Use the protocol's three seeds `271`, `577`, `911`, each with a fresh result directory. Examples for the first fixed seed are:

```bash
python3 "$hcsn_science_dir/audio_population/run_audio_comparison.py" \
  --data "$hcsn_replay_dir/audio_data" \
  --output "$hcsn_replay_dir/original_seed_271" --seed 271

python3 "$hcsn_science_dir/audio_population/stage2_compiled/run_compiled_population.py" \
  --data "$hcsn_replay_dir/audio_data" \
  --output "$hcsn_replay_dir/compiled_seed_271" \
  --build "$hcsn_replay_dir/compiled_build_271" --seed 271
```

A budgeted run's update count is machine-dependent by design. Preserve all admitted updates, final checkpoints, gate results, compile costs and scoring costs. Never choose the best intermediate checkpoint after observing development labels. The development results in this repository are already exposed; a repeat is a reproduction or posthoc diagnostic, not a fresh blind test.

The matching independent recount entry points are `audio_population/recount_audio_results.py` and `audio_population/stage2_compiled/recount_results.py`. Both require `--data`, the three actual run directories through `--runs`, and a new `--output`. Recounting saved predictions and loss records is different from rerunning training. Their retained checks do not assert independence of the three-seed population or generalize confidence intervals to unseen speakers beyond the declared protocol.

## Compiled implementation checks are separate experiments

The stage2 equivalence entry point is `audio_population/stage2_compiled/verify_stage2.py --work NEW_DIRECTORY --output NEW.json`. It verifies a fixed synthetic optimizer prefix; it is not an audio quality comparison.

The full-step fusion candidate uses `theory/population_step_compiled/verify_fused.py --work NEW_DIRECTORY --output NEW.json`. Its original timing and later compiler-receipt repair are retained separately. A new timing run must not replace the first samples. C flags deliberately exclude fast-math, and the current Python bridge rejects the tested shape, alignment and arithmetic failures before the corresponding unsafe native operation can occur. The raw C ABI is not an untrusted-pointer interface.

The reference implementations retain the complete training tape. Neither the first C helpers nor the full-step fusion proves a memory reduction. A local synthetic ratio, actual update throughput, scoring throughput and complete quality-matched training cost are four distinct measurements.

## Compute and publication scope

Real fitting in this work used the requested HeptaRuntime-managed Colab path. Service account, allocation, job and transport identifiers are intentionally kept out of this public scientific tree. Public execution reports retain scientific identities, all outcomes, failures, costs and verification summaries. New jobs should follow the current authorized HeptaRuntime interface and preserve one identity through reconciliation of any uncertain dispatch outcome.

For changes to this repository, follow its `AGENTS.md`, including `just fmt` and the required scoped Rust test route. The mathematical Python evidence does not imply that the full Rust workspace suite passed. The new native population integration has its own source audit and isolated implementation; the existing PenPhase wire format must not be used to conceal a different numerical model.
