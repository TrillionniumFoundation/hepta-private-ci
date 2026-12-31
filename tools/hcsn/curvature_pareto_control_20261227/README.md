# Common-curvature two-channel descent

This final independent trial reuses the exact saved feasible goals, original
parameters, two-dimensional inputs, 64 times, six stored controls and four
retained free coordinates. The two earlier aggregate-GN runs and Euclidean
Pareto run remain unchanged. The numeric settings were fixed before execution.

The method is the known minimum-norm two-gradient projection in one common SPD
inner product. The underlying segment construction is documented by
[Sener and Koltun, NeurIPS 2018, Sections 3.1–3.2, equation (4)](https://proceedings.neurips.cc/paper/2018/file/432aca3a1e345e339f35a30c8f65edce-Paper.pdf).
This implementation adds the prescribed regularized output-Jacobian Gram
preconditioner; it does not claim that particular metric is specified in that
paper or that the combination is a new algorithm. It uses analytic gradients.

`THEORY.md` gives the SPD projection inequality, correct Cholesky whitening,
smooth-branch premise, first-order stationarity limits and finite-search caveats.
`curvature.py` contains the metric construction and stateless actual-gated update.
`qualify.py` implements the single prespecified experiment and complete counters.

## Fixed execution

After independent static review, from the repository root:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 tools/hcsn/curvature_pareto_control_20261227/qualify.py --out tools/hcsn/curvature_pareto_control_20261227/results/prespecified
```

The output directory must be new. Use at most eight updates, lambda `.001`,
alpha starting at one and sixteen possible halvings, Armijo `.0001`, and minimum
per-channel decrease `1e-12`. Both actual full-trajectory channel losses must
pass both tests; failed metric construction or search leaves parameters unchanged.
There is no added clipping, normalization, retuning or alternate initialization.

One metric construction uses one Cholesky and two explicit triangular solves,
each with two RHS columns. It stores their inputs, outputs and scaled residuals.
It does not form an inverse or add condition-number SVD/eigen diagnostics. An
independent wrapper counts actual factorization and solve APIs, including failed
attempts; nullspace SVDs, candidates, roots, fields and forward sensitivities have
separate counts. The frozen Euclidean helper's source is explicitly hash-bound.

Declared controls include opposite gradients, an indefinite metric, a nonfinite
metric and a factory-created incorrect derivative checked by actual free replays.
The 16-step retained zero-input trajectory is independently measured. Partial
work and failures are preserved without overwriting a prior output directory.

`QUALIFICATION.json` keeps every mixing coefficient, metric, direction, candidate,
gate, rejection, source identity and work category. `TRAJECTORIES.npz` keeps
original inputs/goals, initial/final states and predictions, accepted parameter
and loss paths, and retained trajectories. `passed` reports the fixed procedural
and numerical checks; it does not promise substantial progress or global
optimality. Early rejection and small improvement are retained as results.

Dependencies are the frozen Python modules, NumPy and SciPy. This single
synthetic trial provides no claim of algorithm novelty, gradient-free training,
speed, training-quality superiority, global NDU/Pareto optimality, generalization,
real-data performance or multimodal competitiveness. After this round, further
work is limited to saved-evidence verification and final publication.
