# Prespecified feasible-target follow-up

This independent synthetic experiment follows the diagnosis that the earlier
fixed-dimensional task's output goals were outside the cell's static geometry
image. It preserves that task and all its results, including any channel
worsening. No frozen optimizer or cost-comparison source is changed here.

`PROTOCOL.json` fixes a smooth external margin and a legal held-boundary
sequence before target generation or fitting. `THEORY.md` derives the causal
inverse dynamics and separates per-time physical feasibility from the retained
shared affine control range. `run.py` constructs the numeric goals, freely
replays their explicit per-time controls, evaluates the shared-control residual,
and trains from the unchanged initial six parameters with the frozen eight-step
forward-mode/Gauss-Newton routine. Two intercepts are retained, leaving four
free parameters for 64 two-channel observations. The inputs remain two-dimensional.

The mathematical range condition is necessary and sufficient for exact zero
output SSE in this particular identity-head, injective-geometry, fixed-initial
model. Its numerical least-squares residual is only a diagnostic: it is not an
output-error lower bound or a global-optimality result. The diagnostic solution
is not used to initialize the learner. There are no hidden shared teacher weights.

## Execute the fixed trial

From the repository root, once the prespecified files have been reviewed:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 tools/hcsn/feasible_target_control_20261227/run.py --out tools/hcsn/feasible_target_control_20261227/results/prespecified
```

The output directory must not already exist. This invocation is the one intended
scientific execution. It writes `QUALIFICATION.json` and `TRAJECTORIES.npz`,
retaining all targets, controls, actual states/predictions and training decisions.
An execution failure is recorded as `FAILURE.json`; a failure inside the metered
computation also preserves `ABORTED_WORK.json`. Neither is silently replaced.
Dependencies are the frozen parent Python modules, NumPy and SciPy. No GPU,
autodiff framework, dataset download or pullback/VJP is used.

## Read the result with its limits

The JSON reports physical free-replay state/output error, strict endpoint
reachability, static geometry feasibility, the numerical shared-control range
residual/rank/condition, both channel SSEs and total SSE before/after, all accepted
and rejected candidates, and independently measured 16-step retained trajectory
drift. Work includes model setup, target evaluation, the shared-range solve,
physical replay, all training/candidate passes and retained replays. Missing
internal root work from a failed step is marked unknown.

`passed` means the stated procedural and numerical checks succeeded. It does not
mean either output channel improved. Worsened channels and early optimizer
rejection remain visible, and do not trigger a new target, a larger budget or a
parameter sweep. Inspect `channel_losses` for actual performance and
`training_history` for each decision. Source identities include the unchanged
parent evidence and the reviewed new files.

This is analytic derivative-based optimization with a synthetic feasible target,
not gradient-free training. It makes no claim about runtime superiority,
generalization, real datasets, multimodal models or global shared-control optima.
