# Fixed-anchor repair of the SG classifier's optimization coordinates

## Status and scope

The source-bound qualification passes. It establishes the coordinate-change
identity, its full hidden/readout/input/reference VJP, and the boundary-only
input route for this implementation. It does **not** establish that the
five-epoch training pilot succeeds. That validation-only pilot is prepared
in `train_validation.py` and has not been executed by the audit agent.

This is a repair of the reproduced old SG classifier failure. It leaves the
neuron law, reset, stored-control pricing schedule, topology and trainable
parameter count unchanged. The newer same-generator Brownian QVI temporal
network is a separate research line. Both training arms here still use full
hidden-parameter BP; the construction is not an analytic replacement for BP.

The directory is self-contained. `sealed_classifier.py` is a byte-identical
copy of the original classifier, SHA-256
`568b7388f4bae3d5141db8d61df0df8cf7a622d5adfd2f25ba83337f2d63be7d`.
Its two pinned upstream files are copied unchanged. The production/source
classifier and its original training driver were not edited.

## 1. The diagnosed defect and the change

The original readout is

\[
 f_{\theta,W,d}(x)=\left[\frac{\phi_\theta(x)-c}{s}\right]W+d,
 \qquad s_j>0.
\]

Here `phi` is the eight-dimensional upper-layer value observation and
`c,s` are fixed fit-only initialization statistics. The preceding independent
forensics found that hidden updates cause a nearly sample-common feature
translation. Its amplification by tiny fixed `s` creates a large
class-dependent logit offset. Gradient clipping before the Adam update did
not prevent that effect. These measurements are in
`../classifier_v1_partial/MEAN_DRIFT.json` and the parent report.

Fix an input `a` independent of examples and labels. Its xy and dxy channels
are zero, and its position channel is `linspace(-1,1,8)` repeated twice.
The anchored readout is

\[
 \widetilde f_{\theta,W,\zeta}(x)
 =\left[\frac{\phi_\theta(x)-\phi_\theta(a)}{s}\right]W+\zeta.
 \tag{A1}
\]

Both feature evaluations use the same current hidden parameters. The
reference features are recomputed after parameter changes and differentiated;
they are not a stale cache or a detached subtraction. The anchor itself is
fixed and has no learned coordinates. The scale `s` is unchanged and remains
fixed. Stored `center` is retained solely for mapping back to original
coordinates and for provenance.

For any sample-independent component `m(theta)` in the feature map,
`phi_theta(x)=m(theta)+epsilon_theta(x)`, equation (A1) cancels `m(theta)`
and its derivative exactly in real arithmetic. This explains the intended
mechanism. It is not a guarantee of a descent step, good conditioning in
every direction, or successful task learning.

## 2. Exact parameter bijection and initialization equivalence

For any fixed hidden parameters `theta`, readout `W`, and original offset
`d`, define

\[
 \zeta=d+\left[\frac{\phi_\theta(a)-c}{s}\right]W.
 \tag{A2}
\]

Substitution into (A1) gives
`tilde_f(theta,W,zeta)(x)=f(theta,W,d)(x)` for every admissible input `x`.
The inverse is

\[
 d=\zeta-\left[\frac{\phi_\theta(a)-c}{s}\right]W.
 \tag{A3}
\]

Thus keeping `theta,W` fixed and translating the free offset gives an
explicit bijection of the parameter coordinates and exactly the same
function class. This statement does not remove the usual non-identifiability
of neural parameters or the common-logit invariance of softmax. Applying
(A2) to the initialized original model makes the paired initial functions
identical, including their initial CE on any labelled batch.

The domain is the **fixed sixteen-step input horizon** used by this pilot.
A single length-independent offset translation would generally not give
the same identity simultaneously for multiple different sequence lengths,
since `phi_theta(a)` changes with the horizon. The public model interface
rejects other lengths. No variable-length equivalence is claimed.

Adam operates on the independent coordinates `(theta,W,zeta)` after
initialization. Holding `zeta` fixed while changing `theta` differs from
holding the original `d` fixed. The changed optimization geometry is the
purpose of this bijection; identical initial functions do not imply
identical subsequent optimizer trajectories.

## 3. Genuine cotangent interface and full adjoint

Let `G_i = dL/dlogit_i` be arbitrary finite row cotangents. For mean CE these
are `(probability_i-target_i)/batch_size`. Define

\[
 B_i=(G_iW^T)\oslash s,\qquad B_a=-\sum_i B_i.
\]

The exact hidden gradient is

\[
 \nabla_\theta L
 =\sum_i J_\theta\phi_\theta(x_i)^TB_i
       +J_\theta\phi_\theta(a)^TB_a.
 \tag{A4}
\]

The other parameter gradients are

\[
 \nabla_W L=\sum_i
       \left[\frac{\phi_\theta(x_i)-\phi_\theta(a)}s\right]^TG_i,
 \qquad \nabla_\zeta L=\sum_iG_i.
 \tag{A5}
\]

The sample and virtual-reference input VJPs are respectively
`J_x phi_theta(x_i)^T B_i` and `J_a phi_theta(a)^T B_a`. The latter is
exposed for derivative qualification, but the optimizer never updates the
anchor. Parameter arrays `center` and `scale` are also never optimized.

`kernel.py` extracts the feature primal and reverse recurrence from the
sealed source. Its `pullback` takes a real feature cotangent with no CE or
probability interpretation. `model.py` appends one reference row to the
sample batch, supplies the negative sum to that row, and performs one
complete reverse recurrence. It never constructs fake or negative labels.
Actual CE targets still must be finite, nonnegative, and sum to one.

The parameter counts remain 206 for live pricing and 198 for frozen
pricing. The latter excludes the eight inactive `initial_control`
coordinates, as in the original protocol. No direct input-to-head or
lower-value-to-head route is added. If all lower-to-upper boundary links
are cut, every upper feature equals the reference upper feature; the
logits reduce to `zeta` and both sample and reference input derivatives
are zero. A derivative with respect to a currently zero cross-link need
not be zero, since changing that parameter would reconnect the route.

## 4. Qualification and independent finite differences

`QUALIFICATION_PROTOCOL.json` was written before the first execution.
`qualification/RESULT.json` binds every source file, the declared pilot,
and the train-only data package by hash. The qualification uses synthetic
sequences and does not load any task examples; it only hashes the data file.

The first run passed all declared gates:

| Check | Live | Frozen |
|---|---:|---:|
| Maximum initial logit difference | `1.11e-16` | `1.11e-16` |
| Maximum initial feature difference | `0` | `0` |
| Offset-map inverse difference | `0` | `0` |
| Maximum coordinate-chain-rule scaled error | `5.39e-15` | `2.31e-15` |
| Maximum input-VJP agreement error | `6.94e-18` | `5.55e-17` |
| Maximum extended-oracle directional scaled error | `2.46e-9` | `1.08e-7` |
| Cut logit spread / sample VJP / reference VJP | `0 / 0 / 0` | `0 / 0 / 0` |

The 25 directions cover every active trainable group, the input tensor,
and the reference-input tensor, each at three central-difference step
sizes. In the result schema, the parameter group named `input` and the
later input-tensor direction are distinct entries. Frozen initial-control
gradient is separately checked to be exactly zero. All three malformed
target fixtures are rejected.

The finite-difference forward is `extended_oracle.py`, a separate
rates/Thomas/renewal implementation derived from the previously qualified
precision port, extended to NumPy `longdouble`. On the qualification host
its mantissa has 64 bits, versus 53 for FP64. It contains no adjoint and is
not used in training. This reduces subtractive finite-difference noise
caused by the tiny scales. It shares the specified finite model and is not
an independent continuum-law oracle. Its direct anchored logit difference
from the FP64 implementation is `5.19e-11` live and `1.82e-8` frozen;
the difference is recorded rather than silently equated to zero.

These tests are evidence about this implementation at the declared
fixtures. The all-input parameter identity and the VJP equations follow
algebraically from (A1)–(A5), rather than from testing finitely many inputs.

## 5. Prepared cloud pilot

The predeclared experiment is `TRAINING_PROTOCOL.json`:

- Pricing: live and frozen; within each, original and anchored coordinates.
- Seed 85101, paired original initial functions, 206/198 trainable weights.
- Fit 5999 / validation 1495 from the original public training split only.
- Same minibatch order, batch 256, Adam learning rate `.01`, clipping norm
  five, beta `.9/.999`, epsilon `1e-8`, five epochs and exactly 120 steps.
- CE selection at epochs 0 through 5; every epoch, final and selected
  checkpoint is retained. No extension or validation hyperparameter tuning.
- Original baseline calls the unchanged sealed classifier implementation.
  Earlier 40-epoch timings are not reused as this pilot's baseline.

The driver first checks the exact qualification hashes. It performs a
paired validation-function equality gate before any optimizer step.
Shared fit-only calibration, offset conversion, initial equality preflight,
per-arm fitting/validation, and final fit-set evaluation are timed
separately. Each optimizer step in the anchored arm includes the reference
row and its reverse pass; its work is not excluded from timing. The first
actual batch's before/after CE and gradient groups are recorded for every
arm to verify whether the intended defect is repaired.

Only `data/pendigits_train_only.npz` is packaged; its sole array is `train`.
There is no official-test loading or evaluation branch. The original FP64
mass and positivity gates remain unchanged. All checkpoint writes go to
the fresh `validation_pilot/` directory.

With the current qualification receipt present and source hashes unchanged,
the cloud entry point is:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python train_validation.py
```

To repeat synthetic qualification in another environment, preserve the
existing `qualification/` directory first and run `qualify.py` in a fresh
copy. It deliberately refuses to overwrite prior evidence.

## 6. Limits that the repair does not close

The tiny physical feature differences and their singular-value condition
numbers remain. Computing two large nearly equal FP32 features and
subtracting them does not restore information that was already rounded
away. This implementation is FP64 and makes no new FP32 deployment claim.

The short single-seed validation pilot can establish a concrete local
optimization repair if it succeeds. It cannot establish official-test
generalization, multimodal scale, a stable advantage over other architectures,
or superiority to ordinary BP. A failure is also useful evidence and must
be retained without changing the declaration or selecting a longer run.
