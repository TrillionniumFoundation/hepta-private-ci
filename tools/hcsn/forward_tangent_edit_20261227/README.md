# Fixed-dimensional forward-tangent training baseline

This module optimizes the six shared affine drive/logit parameters of the
frozen `MovingImplicit` cell over a 64-step sequence. Input dimension is two,
independent of sequence length. A fixed retained action row preserves the
two intercept controls, leaving four free parameter directions for 128 scalar
task residuals. There are no per-time one-hot features or hidden teacher weights.

The method uses analytical forward sensitivities and damped Gauss-Newton
least squares. It is gradient-based optimization without a reverse sweep;
it is neither gradient-free editing nor a new differentiation principle.
The fixed head, initial state and physical coefficients are not trained.
Candidate updates require actual free-rollout Armijo and resolved squared-loss
decrease. The qualified task is synthetic, with explicit numerical goal
formulas fixed in [PROTOCOL.json](PROTOCOL.json).

## Prior-source check

Before implementation, the 580-entry
[HCSN source index](../../../research/hcsn_audit_20261227/inventory/HCSN_SOURCE_INDEX.json)
and the following existing sources were inspected, including Git objects
outside the sparse working tree:

- [QVI tangent](../qvi_sensitivity_20261221/tangent.rs) and
  [native body-training pilot](../qvi_sensitivity_20261221/TRAINING_REPORT.md):
  already implement forward JVPs and four-direction fixed-head SGD on the
  original discrete probability-state model. That prior pilot does not
  establish a forward-mode speed or quality advantage.
- [R19 tangent solver](../continuous_task_r19_20261101/tangent_solver.py):
  thirteen derivatives of a fixed-grid QVI branch, including jump terms.
- [Fixed-readout Newton](../frozen_readout_ce_20261222/README.md):
  Newton updates of a readout over fixed stored body features.
- [Temporal target editing](../temporal_target_edit_20261227/README.md):
  trajectory inversion subject to exact shared-control compatibility; its
  qualified one-hot design has a feature count that grows with the horizon.

The specific new integration is the moving-implicit phase cell's independent
state/control Jacobians, a fixed six-coordinate shared control law, and a
whole-sequence nonlinear least-squares update with actual replay. It addresses
the current one-hot example's dimension growth, not general deep-network
training or arbitrary exact trajectory realization.

## Use and reproduce

With this directory on `sys.path`, construct a `problem(...)`, allocate
`Work()`, then call `train(task, theta, work)`. The affine weight shape is
`(3,2)`, and raw control equals `[input_0,input_1,1] @ theta`. Task arrays and
linearizations are bound to source, operator and data identities. Reusing a
tangent after weights or task data change is rejected. Task and full Trace
content digests are recomputed, including baseline predictions and loss;
these checks are not authentication against forged Python objects. Retained rows act on
the fixed input-plus-intercept design; state-dependent features are unsupported.
`update` returns a stateless suggestion after task replay and a retained-action
constraint check. It does not replay all retained trajectories per candidate,
mutate a shared store, or provide persistent atomic admission. Qualification
measures a complete retained trajectory separately before and after training.

From the repository root:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 tools/hcsn/forward_tangent_edit_20261227/qualify.py \
  --out tools/hcsn/forward_tangent_edit_20261227/results/new_run
```

Choose a new output directory. Dependencies are NumPy, SciPy and mpmath used
by the frozen cell. `QUALIFICATION.json` records all trial losses, update
parameters, numerical ranks/conditions, fixed-action leakage, root residuals,
directional finite differences and negative controls. `TRAJECTORIES.npz`
retains the explicit inputs/goals, initial/final states and predictions,
parameter and initial-state sensitivities, and retained replays.

All implicit-step calls and successful-step scalar root evaluations are
independently metered, including candidate backtracking and validation.
If a step fails internally its call is counted, but its unreturned root count
is unknown; `root_accounting()` then marks the total incomplete and reports
that unknown contribution as null. Every propagated tangent column is counted;
model setup's cost inversions are counted separately. A raising pullback wrapper
checks that the derivative route never calls the cell's reverse method.
Timings are scoped observations, not a reverse-mode training comparison.
See [THEORY.md](THEORY.md) for numerical and complexity limits. No real-dataset
quality or multimodal result is claimed.
