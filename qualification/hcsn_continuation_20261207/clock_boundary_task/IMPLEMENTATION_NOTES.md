# Implementation handoff — no task fit executed by the theory agent

The immutable design is `THEORY.md`, `PROTOCOL.md` and `DESIGN_SEAL.json`.
The implementation is `model.py`, `data.py`, `analytic_head.py`, `qualify.py`,
`run_task.py` and `archive_verify.py`. The dependency is the separately frozen
`renewal_accelerator/torch_renewal.py` with its original protocol. The source seal
does not depend on absolute installation paths, so the parent can copy this
directory into the audited repository before qualification or execution.

## Qualifications retained

- `qualification_cpu_v1` failed the predeclared FP32 open-loop clock mesh gate:
  2.2649765e-6 versus 2e-6. Other coordinate finite differences, graph checks,
  domains and FP32/FP64 comparisons passed. This failed result is retained.
- `qualification_cpu_v2` passed after replacing repeated positive clock sums
  by the algebraically equivalent centered coordinate
  `r=A-A_initial-c_mid*t`, `r_next=r+dt*(c-c_mid)`. This preserves the same two
  independent state coordinates and ODE. It introduces neither a Kahan
  compensation state nor FP64 model arithmetic. The physical clock is decoded
  using the already known global time. The sealed tolerance was unchanged.
- `qualification_cpu_v3` requalified the same model after the runner gained
  failure-state retention, complete update histories, input-view archiving and
  independent head/data/selection verification. FP32 matrix operations are now
  explicitly set to highest precision with TF32 disabled.
- `qualification_cpu_v4` is the final source qualification after extracting the
  pure NumPy verifier to keep modules below 500 lines, checking every completed
  update's exact serialized raw-head norm, and closing archive manifests.

The model-level numerical results are unchanged from v2: maximum scaled error
over all 363 coordinate finite differences 8.103e-12; full-horizon direction
7.269e-13; native FP32 versus FP64 value/gradient 4.831e-7; open-loop mesh error
at most 4.769e-7 in FP32 and 1.499e-15 in FP64. Gauge changes gave exactly equal
task features, predictions and parameter gradients. These are qualification
results, not learned-task results or a CUDA execution claim.

## Root-coordinated execution

Run qualification on the intended runtime/device before the task. `RUN` must
not already exist; the qualification creates it. Example relative paths after
copying both source directories into the same repository directory:

```bash
python clock_boundary_proposal/qualify.py --renewal-root renewal_accelerator --output RUN --device cuda
python clock_boundary_proposal/run_task.py --phase fit --renewal-root renewal_accelerator --output RUN --device cuda
python clock_boundary_proposal/run_task.py --phase evaluate --renewal-root renewal_accelerator --output RUN --device cuda
python clock_boundary_proposal/run_task.py --phase verify --renewal-root renewal_accelerator --output RUN --device cuda
```

Use `--device cpu` consistently if CUDA is unavailable. A qualification from a
different device or Torch version is rejected. CPU v4 can itself serve as the
CPU run directory while its source and primitive hashes are unchanged. Fitting
and evaluation have separate attempt markers; a failed attempt is not silently
rerun. All nine declared trial outcomes remain in the final fit manifest.

`fit` generates only the declared training/validation populations, fits all
three arms and preserves the frozen-head alternatives, all 80 pre/post update
parameter vectors, all checkpoint parameters/predictions/features, training
objectives, channel gradient norms and mechanism diagnostics. A caught failure
stores the available partial arrays, last parameters and Adam state, or records
the exact secondary snapshot failure if the device cannot be read. This cannot
guarantee preservation after an uncatchable process kill or hardware failure.

`evaluate` generates the two new held-out populations only after the candidate
seal. Actual transformed inputs, labels and time steps are archived alongside
predictions/features/states. The verifier never fits, generates random data or
imports the encoder. It independently checks observable data semantics, exact
Cartesian coverage, training-only normalization, selection, parameter history,
raw-head budgets using rational arithmetic, and head arithmetic using an FP32
roundoff envelope. It does not independently certify the hidden-state solver.

## Interpretation gates

Each arm has 121 trainable parameters and eight logical dynamic scalars. Saved
autograd tensors and runtime buffers are additional memory. The orbit arm is a
deterministic law-based model on a restricted semigroup orbit. It is not an
exact interacting finite spiking-particle simulator. Its boundary coordinate
is gauge-equivalent to a fixed wall with the same auxiliary controller. The
linear-clock ablation and training-only channel interventions are necessary to
assess whether renewal observations help beyond auxiliary recurrent memory.

No Call/Put task contribution, speed advantage, large-model advantage or novel
moving-boundary optimality follows from the qualification. The finite kernel
admission forbids extrapolation beyond the sealed operational horizon.
