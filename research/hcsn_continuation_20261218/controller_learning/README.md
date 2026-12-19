# Boundary-only identification of the current causal controller

This experiment applies the reviewed replay-and-regress theorem to the
existing causal_network forward model, without editing that model or its
adjoint. Two populations and two input channels have 14 unknown controller
parameters; all physical parameters and the complete cold state are known.

The single frozen run is complete. The clean direct solve recovers all 14
parameters with maximum error 7.73548e-14; scaled design condition is 33.2400.
Both 32-step new-input boundary predictions are within 1.67e-17 of the
same-model teacher. At boundary-noise SD 1e-6, maximum parameter error rises
to 0.00686508 and held-out boundary RMSE is about 1.6e-6.

All nine fixed 32-update Adam runs completed and reduced training loss, but
their final boundary RMSE remains about 1e-3. The fit times are 0.218-0.291
seconds for replay plus direct solving and 20.021-34.642 seconds for this
fixed-budget Adam implementation. These are not matched-accuracy timings or
an optimal-BP lower bound. Both methods use the same observed records, with
different fitting objectives under noise.

- [Full results and all negative outcomes](RESULTS_ZH.md)
- [Machine-readable summary](run_v1/summary.json)
- [Raw observations, fits and every Adam trace](run_v1/raw_data.json.gz)
- [Independent source and raw-data review](INDEPENDENT_REVIEW_ZH.md)
- [Actual BLAS thread configuration](run_environment_v1.json)
- [Publication file list, bytes and hashes](ARTIFACT_MANIFEST.json)

[THEORY_ZH.md](THEORY_ZH.md) explains the direct solve and the boundary-history
BPTT wrapper. [protocol.json](protocol.json) fixes four 16-step training
records, three boundary-noise amplitudes, two independent 32-step predictions,
three Adam initial seeds and exactly 32 full-batch updates.

The direct fitting interface receives no teacher controller or teacher
intensity. It replays each StreamModel from observed boundaries, then solves
the shared 64-by-7 design against two inverse-increment targets. The Adam
baseline uses the same observations but minimizes boundary-history error;
these are different objectives under noise.

All scientific source files and imported local dependencies must match
frozen_sources.json before the runner accepts a new output directory.
The source-commit argument records the published frozen-source checkpoint.

Run with single-thread numeric libraries and a new destination:

    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python -B research/hcsn_continuation_20261218/controller_learning/experiment.py --source-commit PUBLISHED_SOURCE_COMMIT --output /absolute/new-result-directory

The retained formal run used source commit
ac41e7ea9cb94bc080834d2b5845b933c78f31bd. The runner preserves gradient stencils,
all observations, all Adam traces,
rank/guard/self-recovery controls, method counts, timings and failures.
No clipping, smoothing, gate relaxation, seed selection or rerun is allowed.

The self-recovery control returns its own generating controller (maximum
error 4.46032e-14), while distance to an independent teacher remains unchanged.
External internal-trajectory supervision or a separate task-learning signal
is therefore still necessary; this is not unsupervised semantic learning.

![All retained method comparisons](controller_comparison.png)

