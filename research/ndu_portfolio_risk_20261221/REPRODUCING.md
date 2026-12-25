# Frozen inputs, original execution bytes and clean-directory verification

These artifacts reproduce a **small finite text-token/image-output training experiment**, not a
four-modality foundation model. All 24 fits use the same 512 training examples and initial weights.
There is no held-out performance claim, sparse-training claim, BP replacement, or speedup claim.

## Retained evidence

`repro/MANIFEST.json` binds the original frozen runners and original archives by byte length and
SHA-256. The Git commit fixes that manifest; a checksum alone is not an independent scientific review.
The failed v1 runner is retained as a failed pre-training qualification, not counted as a fit.

| Cohort | Model updates | Critic-only updates | Original archive SHA-256 |
|---|---:|---:|---|
| v2, affine / exact entropic / learned OCE | 540 | 0 | `8844364347d439cc04493a4ccfd9365c9f4be5a97d36256743388117df454eeb` |
| oracle OCE / MSE critic warm-up | 360 | 600 | `412ac2f9a8766735664b46129088bf9edbc59e4ade7451e0db1cf2fe77d1ea7b` |
| risk-gap critic warm-up | 180 | 600 | `1f258155b13302377cbd3006b69cf1f5fd1951b528ba6290bd049f6d52e3e3c0` |
| iid5 / family5 matched sampling | 360 | 0 | `c0741e9e9c19c9ad0e6ec4799cee763c44ce65314ba6f96d695631e7dc500d73` |
| Total | **1,440** | **1,200** | 24 model fits; no count borrowed from another research line |

The v2 runner embeds all eight original input/source members plus their manifest. This includes
the training subset, generator and actor initial weights, the pinned model implementation, and
the objective/test/training code. Follow-up runners embed their additional frozen source and
bind the original v2 inputs/results. Archives retain every fit, not only the best seed.

The v2 archive retains final parameters but not Adam/RNG states. The three later cohorts also
retain Adam first/second moments, parameter ordering, step counters and sampling RNG. Retention
does not establish interrupted/resumed trajectory equivalence. No pickled model is required.

## Verify and materialize without executing archived Python

From this directory, using Python 3:

```sh
python -m unittest discover -s . -p test_materialize_reproduction.py -v
python materialize_reproduction.py --directory repro --output /tmp/ndu-risk-original-evidence
```

The output path must not exist. The materializer verifies every declared file, parses only the
static bundle constant from each runner's AST, checks bundled manifests, rejects path escapes,
links and duplicate archive entries, and writes an isolated directory. It never executes the
archived runner. This is integrity/materialization, not a re-run of training.

Output layout:

- `v2/pilot_source/`: exact data, initial weights, model, original source and input manifest.
- `v2/training/`: original nine fit endpoints and 540-row update journal.
- `followup_v1/`, `calibration_v1/`, `stratified_v1/`: original outputs plus reconstructed frozen source.

Private remote-job nonces, SSH destinations and credentials are not part of the reproduction
manifest. Public terminal summaries describe observed completion rather than authorizing replay.

## Fresh training runs

The original execution used CPU PyTorch `2.14.0+cpu`, float64 model arithmetic, one thread and
deterministic algorithms. NumPy is also required. The exact input/source byte identities are
retained; this does not freeze an operating-system image, CPU instruction implementation or all
transitive wheel binaries. Obtain the dependencies through the normal trusted installation path.

Use an existing appropriate Python environment and a **new output directory** for each run.
Do not run the failure-preservation `cloud_pilot_v1_failed.py` as the successful protocol.

```sh
ROOT="$PWD"
mkdir /tmp/ndu-risk-v2-fresh
cd /tmp/ndu-risk-v2-fresh
PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 CUDA_VISIBLE_DEVICES='' \
  OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 \
  python -B "$ROOT/repro/cloud_pilot_v2.py"
```

For follow-ups, use the materialized **original v2 evidence** as the pinned parent:

```sh
python -B repro/followup_source_v1.py \
  --prior-root /tmp/ndu-risk-original-evidence/v2 --output-root /tmp/ndu-risk-followup-fresh
python -B repro/calibration_source_v1.py \
  --prior-root /tmp/ndu-risk-original-evidence/v2 --output-root /tmp/ndu-risk-calibration-fresh
python -B repro/stratified_source_v1.py \
  --prior-root /tmp/ndu-risk-original-evidence/v2 --output-root /tmp/ndu-risk-stratified-fresh
```

Run those commands from this source directory with the same thread/environment controls.
They start new runs, rather than attach to or replay old remote jobs. The parent `RESULT.json`
hash includes original timing fields: a freshly trained v2 run is **not byte-identical** to that
parent even if its scientific values agree. Do not replace the parent identity, alter its hash
guard, or claim that elapsed times or tar metadata should reproduce exactly. Compare inputs,
seeds, parameters, journals, conditional metrics and tolerances separately from timings.

The original Colab readiness check had no available eligible account; Kaggle checks failed
readiness/authentication. The executed runs therefore used an existing ROG CPU environment.
They were not Colab/Kaggle executions, and their short timings are not comparisons against
large-model training. A prior standalone dependency installation timed out before this fallback.

## Scientific acceptance

The independent forward backend can check all 24 retained endpoints without importing Torch:

```sh
python -B -m unittest -v test_risk test_control_bounds test_materialize_reproduction test_verify_numpy
python -B verify_numpy.py --source /tmp/ndu-risk-original-evidence/v2/pilot_source \
  --training v2=/tmp/ndu-risk-original-evidence/v2/training \
  --training followup_v1=/tmp/ndu-risk-original-evidence/followup_v1/training \
  --training calibration_v1=/tmp/ndu-risk-original-evidence/calibration_v1/training \
  --training stratified_v1=/tmp/ndu-risk-original-evidence/stratified_v1/training \
  --output /tmp/ndu-risk-numpy-forward.json
```

The output file must be absent. `results/NUMPY_FORWARD_VERIFY.json` is the recorded successful
clean-directory run: 24 fits, maximum recorded-metric absolute error `2.220446049250313e-16`,
and flat/nested or probability-mass error at most `7.771561172376096e-16`. The tolerance was
`5e-12`. The encoder, generator heads, refiners, actor and critic forward were reimplemented
in NumPy; probability-mass assembly, certainty equivalent and backward-recursion helpers are
shared with the earlier NumPy audit. Thus this is a separate forward backend, not wholly
independent code for every mathematical component. It does not reproduce optimization,
gradients, RNG trajectories, intermediate calibration checkpoints or variance diagnostics.
The 25 local tests comprise 12 objective/bound tests, four materialization tests and nine
forward-verifier tests. Together with 14 distinct previously executed Torch objective tests,
the qualification set contains 39 distinct tests, not the sum of repeated suite executions.

See `STRATIFIED_RESULTS_ZH.md` and `CALIBRATION_RESULTS_ZH.md` for negative as well as positive
results, and `GRADIENT_AND_ALLOCATION_ZH.md` for the finite-law assumptions and counterexamples.
No training endpoint or checkpoint re-read is a new independent test set. A useful next study
must freeze the higher-capacity backbone, test split, admissible actions, cost measurements and
matched tuning budget before inspecting the evaluation results.
