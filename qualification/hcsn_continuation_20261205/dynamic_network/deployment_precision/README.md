# Frozen-head precision and fresh ID/OOD results

The small FP64 errors transfer to new synthetic episodes, but FP32 changes
their numerical accuracy. The degradation is measurable; it is not a universal
failure of FP32 or a production-readiness result. All 27 previously selected
heads remained fixed throughout this evaluation.

## Fresh populations and principal results

Three new ID populations use seeds 65321/65323/65329 and three OOD populations
use 75321/75323/75329, each with 1024 episodes. OOD increases only the two
message amplitudes from [-1,1] to [-1.5,1.5]. Every comparator for a model seed
uses the same inputs and labels. In total there are **6144 unique episodes**,
not one new population per head or precision condition.

Mean MSE across the three model seeds:

| Frozen candidate family | ID FP64 | ID head-only FP32 | ID full FP32 | OOD FP64 | OOD full FP32 |
|---|---:|---:|---:|---:|---:|
| HCSN, frozen-head Adam | .276171 | .276171 | .276171 | .623438 | .623438 |
| HCSN initial hidden, selected linear ridge | 1.366e-5 | 1.667e-5 | 1.002e-4 | 2.891e-4 | 3.550e-4 |
| HCSN trained hidden, selected linear ridge | 4.403e-5 | 4.680e-5 | 8.403e-5 | 4.933e-4 | 5.218e-4 |
| HCSN initial hidden, linear query term | 7.445e-6 | 8.176e-6 | 8.460e-5 | 8.830e-5 | 1.665e-4 |
| HCSN initial hidden, query-feature interaction | 2.995e-10 | 8.152e-10 | 1.739e-7 | 7.616e-9 | 1.755e-7 |
| Tanh initial hidden, selected linear ridge | 9.782e-4 | 9.856e-4 | .001270 | .040249 | .041325 |
| Tanh initial hidden, linear query term | 7.865e-4 | 7.878e-4 | 9.010e-4 | .028388 | .028582 |
| Tanh initial hidden, query-feature interaction | 5.068e-8 | 5.061e-8 | 7.549e-8 | 1.337e-5 | 1.333e-5 |

The frozen HCSN linear ridge appears in both prior control packages with
identical coefficients and predictions; it is shown once here and is not an
independent replication. The complete 162 condition records and all predictions
remain in [precision_run_completed/EVALUATION.json](precision_run_completed/EVALUATION.json).

For explicit query interaction, tanh has lower ID FP32 error while HCSN has
lower OOD FP32 error. These are results for the declared task-specific readouts
and fixed parameterizations. They do not establish general architecture ranking
or that the original primary recurrence learned routing by itself.

## What the three precision conditions mean

`float64` uses the original FP64 hidden model and selected head. `head_float32`
keeps those FP64 features and changes only the head coefficients to their
stored FP32 values, with FP64 accumulation. `full_float32` uses FP32 input,
hidden weights, initial state, stored geometry, all recurrent arithmetic,
feature extraction and head accumulation. Runtime dtype assertions verify
actual FP32 arrays rather than casting an FP64 prediction at the end.

The numerical geometry/feature tables are constructed from the original model
offline and serialized to FP32. This does not claim a financial-contract root
solve in FP32. The original `model.py` is unchanged. The separate FP32 subclass
has an [independent review](PRECISION_REVIEW.md).

Across all fresh runs, FP32 mass drift is at most 9.537e-7, every probability
invariant passes the predeclared numerical bounds, and state/features/prediction
dtypes are float32. The earlier independent rounded-matrix solve checks have
maximum error 8.39e-8. Small state error can still be amplified by a head.

For the initial HCSN linear heads, coefficients reach 4.01e5 and training
design condition numbers reach 3.84e8. The explicit interaction heads have
smaller largest coefficients (6.75e3 to 1.00e4), although their larger design
has condition numbers from 2.49e9 to 1.96e10. The full spectra and numerical
rank cutoffs are recorded in `PREPARATION.json`. Neither condition number nor
coefficient norm alone predicts the exact task error.

These results quantify the existing FP64-trained candidates. A fair comparison
of deployment-oriented learning requires fitting and selecting on actual FP32
features and FP32-serialized heads for every architecture. That is a separately
declared experiment, not a reinterpretation of these frozen outcomes.

## Evidence, costs and operational history

All candidates and source identities were sealed before new inputs or labels
were generated. The six datasets were compared byte for byte with the
`generic_readout_controls` follow-up; all x and target arrays match. The
[cross-branch check](precision_run_completed/CROSS_BRANCH_DATA_CHECK.json)
therefore establishes paired populations, not an additional independent test.

The repaired preparation phase took 5.0237 seconds after imports. Fresh
evaluation took 154.4714 seconds after imports, including 36 encoder forwards,
162 readout evaluations, dataset/prediction serialization and evidence writes.
Encoder work is shared for identical hidden parameters. The per-record
`all_three_readout_seconds` field describes all three precision readouts for
one head/population and is repeated in their rows; it must be counted once,
not three times. No cloud/GPU or monetary-cost estimate is inferred.

The first preparation attempt failed before computation because a dtype-check
keyword collided with an input-weight key. Exact failed sources and the error
receipt remain in `precision_run/`; [REPAIR.md](REPAIR.md) documents the
diagnostic-label-only repair. The successful preparation remains in
`precision_run_v2/`.

Before fresh evaluation, workspace capacity was exhausted by a separate
process. The prepared files were copied byte-identically to a separate temporary
filesystem, and evaluation ran there once. `PATH_REVISION.json` records that
execution path. After capacity recovered, the entire execution evidence was
copied byte-identically to `precision_run_completed/`; `PUBLISHED_COPY.json`
binds the copy to the execution hashes. No candidate or scientific setting
changed, and failed attempts were preserved.

## Reproduction

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
python qualification/hcsn_continuation_20261205/dynamic_network/deployment_precision/run_precision.py prepare \
  --output /tmp/hepta_precision_reproduction
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
python qualification/hcsn_continuation_20261205/dynamic_network/deployment_precision/run_precision.py evaluate \
  --output /tmp/hepta_precision_reproduction
```

Output directories and fresh-access markers must not already exist. A replay
of the same fixed data seeds is a reproduction, not another independent cohort.
