# Boundary-only identification of the current causal controller

This experiment applies the reviewed replay-and-regress theorem to the
existing causal_network forward model, without editing that model or its
adjoint. Two populations and two input channels have 14 unknown controller
parameters; all physical parameters and the complete cold state are known.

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

Scientific results are not present until that frozen run completes.
The runner preserves gradient stencils, all observations, all Adam traces,
rank/guard/self-recovery controls, method counts, timings and failures.
No clipping, smoothing, gate relaxation, seed selection or rerun is allowed.

