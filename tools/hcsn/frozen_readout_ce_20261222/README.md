# Frozen-head cross-entropy Newton follow-up

Date: 2026-12-22. **Four Newton updates meet the fixed stationarity threshold.
Fit CE and accuracy improve; development CE improves, but development accuracy
decreases.** This follows the [ridge/RLS negative result](../frozen_readout_rls_20261222/README.md),
which remains unchanged. Exact readout derivatives are used; there are zero
body forward/backward calls. This is not fully gradient-free training.

## Protocol and fixed data

[PROTOCOL.json](PROTOCOL.json) was written before execution, SHA256
`f9e12505a92ed4e6896b0296d0ca3ad98fafad7d5da38f6dd135fe90f3036d49`.
It binds the preceding result and unchanged decoder. This adaptive follow-up
was motivated by an observed loss mismatch, not an original preregistered arm.
Fit uses the same 256 INITIAL rows in `(37*i+17)%1000` order, all eight features
plus an intercept, and labels checked against pinned binary inputs.
Initialization is the original `W0`, not the ridge result. All 76 body
coordinates stay fixed; only 90 readout coordinates can change. There is no
feature transformation, hyperparameter search or recalibration.
The 1,495 exposed development rows are decoded after fitting and fit-only
derivative validation, then used for final reporting. They are not an
untouched independent test set.

## Objective, derivatives and exact-arithmetic implications

Let feature column \(z_i\in\mathbb R^9\) form row \(z_i^\top\) of \(Z\).
For logits \(z_i^\top W\), minimize

\[
F(W)=\sum_i\left[\log\sum_a\exp((z_i^\top W)_a)-(z_i^\top W)_{y_i}\right]
+\frac\lambda2\|W-W_0\|_F^2,\qquad\lambda=1.
\]

The intercept is regularized. For softmax \(P\) and one-hot \(Y\),

\[
g=\nabla F=Z^\top(P-Y)+\lambda(W-W_0),\qquad
\nabla^2F=\sum_i(z_i z_i^\top)\otimes
[\operatorname{diag}(p_i)-p_ip_i^\top]+\lambda I_{90}.
\]

Coordinates are feature-major, matching the raw head. Categorical covariance
is positive semidefinite, so \(\nabla^2F\succeq\lambda I\). Strong convexity
and coercivity give a unique finite minimizer \(W_*\). In real arithmetic,

\[
\|W-W_*\|_F\le\frac{\|g\|_F}{\lambda},\qquad
0\le F(W)-F(W_*)\le\frac{\|g\|_F^2}{2\lambda}.
\]

The first bound follows from strong monotonicity and Cauchy–Schwarz; minimizing
the strong-convexity lower model gives the second. A computed gradient makes
these diagnostic estimates unless its rounding error is bounded. They are not
interval-certified optimality bounds for this floating-point execution.
Also, the prior penalty is zero at `W0` and nonnegative elsewhere. Any sequence
with `F(W_final)<=F(W0)` therefore has final **fit sum CE** no greater than
initial fit sum CE. This says nothing about development CE or accuracy.

## Solver and measured endpoint

Newton uses SPD Cholesky and solves with both factors, without an inverse.
Armijo uses `c=1e-4`, starts at one and halves at most 20 times, allowing at
most 21 trial objectives per direction. It accepts the first sufficient
decrease. There are at most 30 updates, with threshold fixed at
`1e-10*(1+initial_gradient_inf)`. No fallback or endpoint selection is allowed.
Full state weights/gradients, directions and all trials are saved before
post-fit checks; a later validation failure preserves the accepted state and
produces an explicit failed receipt.

| Method | Fit CE | Fit correct / 256 | Development CE | Development correct / 1,495 | Fit regularized CE objective |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original head | 0.8309671709835367 | 195 | 0.8831609065662779 | 1,135 | 212.7275957717854 |
| Fixed Newton endpoint | 0.7716253176616372 | 200 | 0.8665090093457194 | 1,127 | 202.5128890837164 |

Fit accuracy rises from 76.1719% to 78.1250%. Development accuracy falls from
75.9197% to 75.3846%, eight fewer correct predictions. Lower CE does not imply
higher top-1 accuracy. Endpoint prior penalty is `4.976807762337267`;
development's regularized objective is only a diagnostic, never a fitted
target. No result was discarded or used to change the declared algorithm.

| Accepted updates | Fit regularized objective | Gradient infinity norm |
| ---: | ---: | ---: |
| 0 | 212.7275957717854 | 4.2338497675946725 |
| 1 | 202.62483996502056 | 0.5028965115041968 |
| 2 | 202.51295313650496 | 0.018472769012046752 |
| 3 | 202.51288908377336 | 2.1706627230555497e-5 |
| 4 | 202.5128890837164 | 2.5966118144538086e-11 |

The threshold was `5.233849767594673e-10`; the endpoint passed. All four
candidates used `alpha=1`, with zero rejected trials or backtracks. Maximum
scaled Newton solve residual was `4.24e-16`. At initial and final weights,
the predeclared sinusoidal direction and two finite-difference steps gave
maximum scaled gradient/Hessian-vector errors `3.64e-10` / `2.63e-10`.
Both saved baseline logit tables reproduce within `3.55e-15`. These are
actual-data floating checks, not exhaustive derivative verification.

## Actual cost and scope

| Optimization operation | Calls | Wall seconds | Process CPU seconds |
| --- | ---: | ---: | ---: |
| Head objective, initial plus line-search trials | 5 | 0.001412790 | 0.001418221 |
| Exact head gradient | 5 | 0.000177103 | 0.000179951 |
| Exact head Hessian | 4 | 0.050058112 | 0.182953518 |
| Cholesky-based Newton solve | 4 | 0.001916038 | 0.001938839 |
| Enclosing optimization window | — | 0.054201575 | 0.191210358 |

Operation times are nested inside the envelope and must not be added to it.
Process CPU can include numerical-library worker threads; this is not a
single-core scaling benchmark. The implementation uses NumPy solves on both
Cholesky factors, without claiming an optimized triangular-solve kernel.
Validation separately used 11 objectives, 11 gradients and two Hessians.
Final reporting used two fit and two development objective evaluations.
All separate costs and counters are in [RESULTS.json](RESULTS.json).

Clocks exclude historical body features, archive IO, parsing, imports and
artifact writes. There is no same-objective GD timing baseline. This task and
its clocks differ from upper32 BP/Direct; no speed victory is claimed. This
closes a defined fixed-readout CE solve, not representation learning,
independent generalization or a general BP replacement.

## Artifacts and reproduction

[TRACE.json](TRACE.json) retains complete accepted states, gradients,
directions and trial decisions; [HEAD.npz](HEAD.npz) retains the original and
endpoint head. [ROW_IDS.json](ROW_IDS.json) records actual sample IDs.
[CANDIDATE.f64le](CANDIDATE.f64le) is a 166-value research initializer with all
608 body bytes unchanged, SHA256
`600a01920c3db53ce59031712fe0a1a6e1561841b42d41321ce890a80902f9c4`.
It was not run through the body and is not a production artifact.

```sh
python qualification/hcsn-reflected-comparison/restore_evidence.py --output /tmp/hcsn-reflected-evidence
python tools/hcsn/frozen_readout_ce_20261222/run.py --archive /tmp/hcsn-reflected-evidence/RAW_RESULTS.zip --out /tmp/hcsn-readout-ce-reproduction
```

The runner pins its protocol, decoder, parent result and original archive,
refuses to overwrite outputs, and returns nonzero on qualification failure
after preserving evidence. There was one scientific execution.

[INDEPENDENT_REVIEW.json](INDEPENDENT_REVIEW.json) separately audits the saved
inputs, five accepted states, four directions and four trials without fitting
again or running the body. Its reconstructed gradients differ by at most
`4.44e-16`; the independently checked direction residual is at most `6.79e-16`.
That audit's work is separate from the original optimization clocks.
