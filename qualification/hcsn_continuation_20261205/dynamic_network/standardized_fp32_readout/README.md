# Reproduction and archived results

Read `REPORT.zh.md` for findings and limitations, `PROTOCOL.md` for the frozen
design, and `fp32_run/` for the original successful fit and evaluation. The
independent pre-fit and post-run reviews are retained alongside these files.

From the repository root, use a new, nonexistent output directory. These two
commands reproduce the declared experiment; they do not create a new blind
population, because the fixed seed results are now known.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 python -B qualification/hcsn_continuation_20261205/dynamic_network/standardized_fp32_readout/run.py fit --primary qualification/hcsn_continuation_20261205/dynamic_network/task_run --output /tmp/hepta-standardized-fp32-new-reproduction
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 python -B qualification/hcsn_continuation_20261205/dynamic_network/standardized_fp32_readout/run.py evaluate --primary qualification/hcsn_continuation_20261205/dynamic_network/task_run --output /tmp/hepta-standardized-fp32-new-reproduction
```

The fit phase saves all 96 solutions and seals all 12 selected candidates
before the evaluation phase can generate data. Existing output directories
or fresh-data access markers are not overwritten. The tested environment
versions and dependencies are pinned in `fp32_run/SOURCE_SEAL.json`.

`verify_artifacts.py` is the independent artifact-only checker. Its recorded
`POSTRUN_VERIFICATION.json` was obtained without refitting a head, generating
data, or rerunning the hidden encoders. It checks saved arithmetic and identities;
its stated scope is narrower than independent hidden-state replay.

`FEATURE_PRECISION_DIAGNOSTIC.json` is a separate post-hoc, label-free comparison
of already saved training features from the older FP64 generic control and
this actual FP32 experiment. It was proposed after these fresh scores were
observed, does not change a candidate, and is not an additional blind test.
