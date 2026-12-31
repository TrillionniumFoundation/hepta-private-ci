# Frozen historical HCSN features: ridge and sequential RLS

Date: 2026-12-22. **The two solvers agree on the unique squared-loss optimum,
but classification gets worse.** This is a new local readout-only experiment,
not a rerun of the HCSN body or of the unknown normalized-BP remote request.

## Fixed protocol and data

[PROTOCOL.json](PROTOCOL.json) was written before the retained INITIAL feature
CSVs were read or the new solver outputs were computed. Historical baseline
metrics were already known; this follow-up is not an original preregistered arm.
Its sealed SHA256 is
`d518346d6e335761bb87b5b7ba698856eaba731d202540745743b71e49bfc034`.

The input is the preserved [original archive manifest](../../../qualification/hcsn-reflected-comparison/EVIDENCE.json),
SHA256 `68004d36837b091dd4c0f6cf22163d8ba66438f7d8488cb4d6b1048f90b0725f`.
Only `initial/INITIAL_FIT.csv` is used for fitting: its 256 sample IDs are
`(37*i+17)%1000` in retained order. All eight historical features are used,
followed by an intercept. Ten-class targets are one-hot labels. There is no
feature transformation, selection, hyperparameter search or temperature tuning.

The 1,495 INITIAL development rows are decoded after both fitting methods
finish and used only for final reporting. They were exposed in earlier research
and are not an independent test set. Every retained label is checked against
the corresponding original binary input, whose SHA256 is also pinned.
Actual ordered IDs are retained in [ROW_IDS.json](ROW_IDS.json).

Raw coordinates 0–75 remain frozen. Coordinates 76–155 form the original 8×10
head, and 156–165 are its biases. Together they form the 9×10 prior `W0`.
This differs from the old upper32 comparison, which froze all 90 head weights.

## Objective, solution and equivalence

With fixed features \(X\in\mathbb R^{256\times9}\), one-hot \(Y\), and
\(\lambda=1\), the complete objective is

\[
J(W)=\|XW-Y\|_F^2+\lambda\|W-W_0\|_F^2.
\]

The intercept is regularized too; there is no additional anchor term
(\(\mu=0\)). This is a sum, not a mean, and is not softmax cross entropy.
Define \(S=X^\top X+\lambda I\) and
\(T=X^\top Y+\lambda W_0\). Then
\(\nabla J=2(SW-T)\) and \(S\succeq\lambda I\succ0\), so there is a unique
minimum. Batch fitting solves the augmented least-squares problem
\([X;\sqrt\lambda I]W\approx[Y;\sqrt\lambda W_0]\) using `numpy.linalg.lstsq`.
It does not explicitly invert \(S\).

Sequential RLS starts at \(P_0=I/\lambda,W=W_0\). For each row \(x\) and
target \(y\), it applies

\[
v=Px,\quad g=\frac{v}{1+x^\top v},\quad
W^+=W+g(y-x^\top W),\quad P^+=P-gv^\top.
\]

Sherman–Morrison gives \(P^+=(P^{-1}+xx^\top)^{-1}\); substitution into the
normal equations gives the displayed weight update. Induction proves equality
with cumulative batch ridge in exact arithmetic. Finite-precision agreement
is checked independently against the augmented solve and normal-equation
stationarity on the actual retained data, rather than assumed from this proof.

## Observed result: classification degrades

The following are this experiment's measured readout predictions. Complete
precision, both methods and all diagnostic objectives are in [RESULTS.json](RESULTS.json).

| Method | Fit CE | Fit correct / 256 | Development CE | Development correct / 1,495 | Fit regularized squared objective |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original head | 0.8309671709835367 | 195 | 0.8831609065662779 | 1,135 | 34,976.63817905991 |
| Augmented batch ridge | 1.8241077713258154 | 181 | 1.8462851004751264 | 1,019 | 741.8556895744196 |
| Sequential RLS | 1.8241077713258151 | 181 | 1.8462851004751264 | 1,019 | 741.8556895744198 |

Development accuracy falls from 75.9197% to 68.1605%, a loss of 116 correct
predictions. The new head satisfies the declared squared objective, which does
not imply improvement in CE or accuracy. No unsuccessful result was removed,
and this run's objective or regularization was not changed after evaluation.

| Numerical or identity check | Observed value |
| --- | ---: |
| Maximum baseline-logit reproduction error, either split | 3.55e-15 |
| Maximum baseline per-row CE reproduction error | 1.78e-15 |
| Batch normal-equation scaled residual | 3.88e-15 |
| RLS normal-equation scaled residual | 5.59e-15 |
| Maximum batch–RLS weight difference | 3.55e-15 |
| Relative batch–RLS objective difference | 3.06e-16 |
| Minimum eigenvalue of \(S\) | 1.040969350816859 |
| Residual of \(J(W_0)-J(W_*)=\mathrm{tr}((W_0-W_*)^\top S(W_0-W_*))\) | −7.28e-12 |
| Original body prefix | 608 bytes unchanged |

The stationarity residual is divided by \(1+\max|T|\). The quadratic identity
residual is absolute; its objective difference is about 34,234.78. These are
floating-point checks of this finite problem, not interval-certified bounds.

## Timing and retained artifacts

One batch solve took **0.002307599 s wall / 0.002308828 s process CPU**. One
256-row RLS pass took **0.006399056 s wall / 0.006401589 s process CPU**.
Batch timing includes augmented-system allocation; RLS timing includes its
initialization and per-iterate finite-value guards. First-call library overhead
may be included. No repetitions or timing selection were performed.

These windows exclude historical feature extraction, body forward/backward,
archive IO, parsing, validation, evaluation and writing artifacts. Work counters
are zero body forwards, zero body VJPs, one batch solve and 256 RLS updates.
The millisecond values do not establish end-to-end savings or a fair timing
victory over the old upper32 algorithms, whose tasks and cost windows differ.

[READOUTS.npz](READOUTS.npz) contains the original, batch and RLS heads and final
RLS covariance. [CANDIDATE.f64le](CANDIDATE.f64le) is the 166-value batch research
initializer with the first 608 bytes preserved, SHA256
`772d826047843aa4f7f8cd065f1b5df6c7664eb1536d24600207a0db5efe6717`.
It is not a production model artifact and was not run through the body.
The result binds script/protocol hashes, archive members, pinned inputs,
original source identities and output artifacts.

Reproduce once into a fresh directory:

```sh
python qualification/hcsn-reflected-comparison/restore_evidence.py --output /tmp/hcsn-reflected-evidence
python tools/hcsn/frozen_readout_rls_20261222/run.py --archive /tmp/hcsn-reflected-evidence/RAW_RESULTS.zip --out /tmp/hcsn-readout-rls-reproduction
```

The runner refuses to overwrite retained outputs. Readout fitting avoids body
BP because its features are frozen; the result does not show that representation
learning or multimodal pretraining can be replaced by editing.
