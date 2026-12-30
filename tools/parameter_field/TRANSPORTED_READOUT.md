# Readout repair after a representation change

`transported_readout.py` extends the existing observable readout solver to paired
old/new hidden states. It constructs a minimum-change candidate in the **new**
feature coordinates. The new backbone must remain fixed during the solve and
replay. The output head must be untied from the input embedding.

## Contract and solution

Let old and new anchor matrices be `H0` and `H1`, old output weights be `W0`, and
the proposed new-coordinate prior be `P`. A row in `H0` and the corresponding row
in `H1` must describe the same raw observation and context. This module checks
dimensions and numerical consistency; the caller supplies that semantic binding.

Let `C` remove vocabulary-wide common logit shifts. The repair equation is

\[
H_1\Delta W^\top C=R,
\qquad R=H_0W_0^\top C-H_1P^\top C.
\]

It has an exact solution iff `H1 @ pinv(H1) @ R == R`. When feasible, the unique
minimum-Frobenius correction is

\[
\Delta W_*=R^\top(H_1^\dagger)^\top.
\]

The output is `P + delta`. Optional new targets supply complete finite normalized
log probabilities and hidden states in the new coordinates; their equations are
stacked with the protection equations. A token label alone is not that full
probability observation. The prior's common-logit gauge and unconstrained
directions are retained. Different old/new widths require an explicit new-width
prior rather than assuming the old coordinates can be copied.

This differs from enforcing `H0 @ delta.T == 0`: after the backbone changes,
that old nullspace can preserve none of the required new outputs. If two anchors
with different old probabilities collapse to the same new hidden state, exact
repair is impossible. The default raises `ObservationMismatchError`. Setting
`require_consistent=False` explicitly returns the least-squares projection and
records its nonzero residual; it does not convert it into an exact solution.

## Numerical and behavioral scope

The solver is an SVD-based float64 research implementation. It can store the
candidate as float32 or float64, then **lifts stored values to float64** to replay
the constraints. `replay_compute_dtype` and `native_storage_dtype_replay` make
this distinction explicit. Original-model native float32 execution is separate.
Singular cutoffs, declared tolerances, and rounding affect numerical feasibility.

Finite-anchor equality does not imply population retention. Even feasible
systems can be ill-conditioned and yield large updates. Diagnostics include
rank/conditioning inherited from the observable solver, stored update norm,
anchor/target residuals and pre-repair drift. The caller must evaluate the actual
model and fresh task outcomes; this function never activates a candidate.

Tests cover exact coordinate changes including unseen rows, failed old-nullspace
protection, joint target/protection minimum change, collapsed representations,
different widths, and separate storage-rounding failure.

```bash
python -m unittest tools.parameter_field.test_transported_readout -v
```
