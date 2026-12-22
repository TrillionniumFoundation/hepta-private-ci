# Frozen training-matrix edit gate

This protocol is fixed before inspecting the training-matrix singular spectra.
Only `fit_arrays.npz`, `candidates.npz` and `CANDIDATES_SEAL.json` from the
parent's sealed attribution fit are consumed. Fresh evaluation results and
labels are not read, and no candidate or hidden parameter is changed.

## Inputs and coordinates

Use all 54 frozen candidates. For each, take the stored FP32 normalized training
features (128 rows, 24 columns) and append an intercept column of ones. The
readout key matrix K0 is the transpose, 25 by 128. Also report singular spectra
for the corresponding raw-feature design to expose scale dependence. Readout
weights are the frozen stored FP32 weights, evaluated as stored.

Report every singular value, condition number, and effective rank at three
explicit thresholds: max(shape) times FP64 epsilon, max(shape) times FP32
epsilon, and relative threshold 1e-10 used by the reference strict solver.
These are numerical ranks with stated tolerances, not proofs of exact rank.

For exact rank, interpret each stored FP32 number as its exact dyadic rational.
Reduce that rational modulo the primes 1,000,003 and 1,000,033 and perform exact
finite-field Gaussian elimination. A nonzero 25 by 25 minor modulo either odd
prime certifies full column rank over the rationals, hence over the reals.
A deficient modular rank is only a lower bound; it does not certify exact
deficiency. Save pivot row indices so the certificate is inspectable.

## Strict gate

If full rank is certified, D K0=0 implies D=0. Reject every requested nonzero
linear readout change under exact preservation, even if a loose numerical SVD
threshold exposes an apparent nullspace. Zero updates remain admissible.
Numerical nullspaces may support explicitly approximate preservation only.
This is a fixed-feature statement, not a claim about closed-loop dynamics after
upstream changes.

## Predeclared soft probes

Probe 1 is the normalized mean feature point, with 24 zeros and intercept one.
Probe 2 adds twice the unit right-singular vector of the weakest direction of
the 128 by 24 normalized training-feature matrix, with its sign fixed by making
its largest-magnitude component positive. The intercept remains one. This is
a synthetic linear-algebra probe; reachability by a real episode is not assumed.
Both probes request an output increase of 0.01 from the mathematical FP64
evaluation of the stored weights. They do not use task labels.

For each probe evaluate ridge values 0, 1e-6, 1e-3 and 1. The ridge-zero result
uses the SVD to solve the full-rank minimum-disturbance problem; positive-ridge
results use the existing equality-constrained solver. Record target residual,
protected training RMSE/max change and update norm both before and after storing
the candidate in FP32. Do not choose among these settings using fresh data.

An illustrative local acceptance budget is fixed as target error <=1e-6,
protected RMSE <=1e-4, protected maximum error <=5e-4, and stored update norm
<=0.1 times max(1, original readout norm). Report every setting; a local pass is
not a recommendation to adopt it. Actual task benefit, reachable target keys,
retention on new episodes and all hidden-state invariants require a separate
sealed evaluation. No model is edited by this audit.

## Semantic inverse boundary

The theory module's `program_drift_diffusion` is an anchored-margin compiler
for two compatible discounted first-hit transforms of a constant drift and
diffusion. It proposes parameters and checks reconstruction. Its shared-
generator and identifiability constraints must remain attached to the proposal.

The current reservoir has spatially varying drift
`REFERENCE - DIFFUSION/TOP * u - force(x)`. The constant-drift inverse cannot be
written into this network's bias with the same exactness claim. A compiler for
this discrete birth-death generator would need its own resolvent, reachable
range, monotonicity and retention checks. Two target risks in that one-control
family lie on a curve; they cannot be specified independently.
