# Complete the frozen observation-invariance followup

This continuation executes the previously published, unmodified followup at
`3467bd04764b03b64e6d7519b4f444cd2850c0ce` in this repository. It addresses the
retained PRED switching/delay and hidden-mode calibration failures. The source
also remains unchanged in the separately audited research continuation
`f63b4febf734fef99fd8b29e337b3e0ca1fe74a0`.

The [original protocol](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3467bd04764b03b64e6d7519b4f444cd2850c0ce/qualification/cell-complementarity/mask_followup/PROTOCOL.md)
and its source manifest predate this continuation. `SOURCE_PREFLIGHT.json`
compares all 18 declared source/protocol/evidence files with that exact Git
commit and checks the 51 upstream Python source hashes. No original source,
seed, optimizer, threshold or negative result is changed.

## Question

The original simulator makes missing-feedback actions causally irrelevant to
mode transitions and has no idle-time drift. Under those declared assumptions,
masking nuisance actions preserves the visible-data posterior. Masking alone
does not force a GRU's zero-input transition to preserve state. Event
canonicalization additionally removes idle duration and flip-position variation.
These are supplied task-specific representation priors; actions without feedback
can matter in other environments, where the transformations would be invalid.

The three profiles retain identical 410-parameter GRUs, training examples,
initial parameters, factual targets, optimizer and training recurrent steps.
Independent flat controls repeat masked/event fitting with separate parameter
arrays. They must be kept even if their outputs are exactly equal to the Cell
versions. The supplied-physics filter has extra prior information and is labeled
accordingly. No general Cell-over-flat advantage or autonomous discovery follows.

## Execution discipline

The frozen `prepare` stage trains all 48 conditions, saves every model and creates
`MODELS_FROZEN.json` before any new phase-302 confirmation generation. That full
model manifest will be published before invoking the separate `confirm` stage.
All 96 confirmation panels, including hidden-goal/mode and failed seeds, remain
in the result. The 480 one-sided bounds and all finite-panel criteria stay as
specified by the old protocol. New confirmation data are not used to repair
sources or tune models within this study.

Each run uses a new output directory. A failed prefix is preserved and inspected;
an uncertain process is reconciled before any continuation. Source validation,
training, confirmation, failure and evidence-publication costs are distinguished.
The data fields and evaluator share a trusted process; this is not isolated
evaluator authority or a production-adoption test.

The user's preferred Colab/Kaggle path was probed through hepta-runtime. All six
candidates were not ready: three Colab `AUTH_KEYRING_LOCKED`, two Kaggle
`AUTH_INVALID`, and one Kaggle `HTTP_ERROR`. The bounded NumPy study therefore
uses the actual local Linux CPU with one BLAS thread. It is a methodological
experiment, not a timed occupancy job. No cloud allocation or 20-hour duration
is claimed. See the [runtime record](../cell-system-audit/RUNTIME_ATTEMPTS.json).

## Original commands

From the exact research checkout, use the pinned upstream `scripts` directory:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -B \
  qualification/cell-complementarity/mask_followup/run_mask.py prepare \
  --source-root /absolute/upstream-b983/scripts \
  --protocol-commit 3467bd04764b03b64e6d7519b4f444cd2850c0ce \
  --output /absolute/new-followup-directory
```

After validating and publishing the resulting model freeze:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -B \
  qualification/cell-complementarity/mask_followup/run_mask.py confirm \
  --source-root /absolute/upstream-b983/scripts \
  --output /absolute/the-same-followup-directory
```

Results and all raw evidence will be added separately. This initial document
records a planned execution, not a completed training or confirmation result.
