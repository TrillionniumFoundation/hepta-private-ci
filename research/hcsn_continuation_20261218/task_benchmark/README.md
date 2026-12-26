# UCI HAR label-only analytic-operator benchmark

This package contains prepared sources and draft protocols, not completed
experimental results. Numerical qualification and training have not run during
implementation. Both protocols refuse execution until separately frozen.

Inputs are the [UCI authors' preprocessed inertial windows](dataset/README.md),
128 samples by nine channels. The 561 engineered features are not treated as
time. The official subject test is fixed; train/validation/test sizes are
5962/1390/2947. Validation subjects are 7, 16, 23 and 29. Input normalization
statistics come only from the 17 training subjects.

The HCSN candidate flattens 1152 inputs and learns 22 populations with four
parameters each. Four analytic channels per population feed LayerNorm(88) and
a six-class readout. Training supervision contains activity labels only.
This is a restricted analytic feature encoder, not the coupled moving-boundary
density-state network or a multimodal large-model experiment.

| Method | Parameters | Structure |
|---|---:|---|
| HCSN analytic encoder | 102174 | 22 populations, four channels each |
| GELU MLP | 102174 | 88 exact-GELU features |
| Static LIF baseline | 102174 | Eight repeated-current steps, hard spikes and triangular surrogate |
| Transformer | 107142 | Actual sequence, width 96, three heads, FF 288, learned positions |
| Frozen HCSN + ridge | 101640 fixed + 534 fitted | Initial encoder, five fixed ridge strengths |

The three flat models share LayerNorm and identical initial projection/readout
tensors per seed. Transformer has 4.86% more parameters and explicitly uses
SDPA MATH attention. Timing concerns these implementations, not optimized lower
bounds. Ridge updates only the readout; it is not BP-free representation learning.

## Analytic block and qualification

Sigmoid transforms constrain \(x\in[.05,1]\), \(\sigma\in[.15,.8]\),
\(r\in[.1,.35]\), \(\kappa\in[.1,2]\). Fix \(T=.5\), reset margin \(x_r=.17\)
and zero relative drift. For \(z=x/(\sigma\sqrt T)\), use

\[
C=\kappa x^2,\qquad
P_0=(1-z^2)\operatorname{erfc}(z/\sqrt2)+2z\varphi(z).
\]

\(P_0\) is the existing
[C1 neural risk observable](../../hcsn_moving_boundary_20261218/moment_risk/THEORY_ZH.md),
not first-hit probability. The quadratic call does not claim to reproduce the
finance paper's equity price. The other channels are expected renewal count
\(M(T)\) and dimensionless terminal rate \(TJ(T)\), not sampled spikes.

For \(d_k=x+kx_r\), \(\tau_k=T-kr\), the zero-drift first-hit transform
\(e^{-d\sqrt{2s}/\sigma}\) makes convolution add distances and deterministic
refractory intervals add time shifts. The resulting finite sums are

\[
M(T)=\sum_{k=0}^{5}\mathbf1_{\tau_k>0}
\operatorname{erfc}\!\left(\frac{d_k}{\sigma\sqrt{2\tau_k}}\right),\quad
J(T)=\sum_{k=0}^{5}\mathbf1_{\tau_k>0}
\frac{d_k e^{-d_k^2/(2\sigma^2\tau_k)}}{\sigma\sqrt{2\pi}\tau_k^{3/2}}.
\]

This restricts the separately qualified
[affine renewal operator](../affine_renewal/THEORY_ZH.md). The sixth term is always
inactive. Positive distances make each term and every derivative vanish as
duration tends to zero. Refractory time stays continuous. Inactive Torch
branches use a finite placeholder before exact zero masking; positive durations
are not clamped. No integer refractory parameter is introduced.

For an active term, with \(z_k=d_k/(\sigma\sqrt{\tau_k})\), CDF \(F_k\) and
density \(f_k\), the independent Jacobian uses

\[
\begin{aligned}
\partial_xF_k&=-2\varphi(z_k)/(\sigma\sqrt{\tau_k}),&
\partial_\sigma F_k&=2z_k\varphi(z_k)/\sigma,&\partial_rF_k&=-kf_k,\\
\partial_xf_k&=f_k(1/d_k-d_k/(\sigma^2\tau_k)),&
\partial_\sigma f_k&=f_k(z_k^2-1)/\sigma,&\partial_rf_k&=-kf_k(z_k^2-3)/(2\tau_k).
\end{aligned}
\]

The other derivatives follow from
\(\partial_zP_0=-2z\operatorname{erfc}(z/\sqrt2)\) and \(C=\kappa x^2\).
FP64/FP32 gates compare full four-by-four analytic/autograd Jacobians, including
corners, fixed random points, support transitions and saturated transforms.
FP32 references use actual rounded parameters. Absolute tolerances permit
relative precision loss in tiny tails; values are not clipped to pass the gate.
All raw arrays and per-case exceptions are retained atomically. All four full
classifiers additionally receive data-independent finite-gradient smoke checks.

The bounds are \(0\le C\le2\), \(0\le P_0\le1\), \(0\le M\le5\). Rate is not a
probability. Put \(c=3\sqrt3e^{-3/2}/\sqrt{2\pi}\). Maximization gives
\(f_d(t)\le c\sigma^2/d^2\), and \(Tf_x(T)\le1/\sqrt{2\pi e}\), hence

\[
TJ(T)\le1/\sqrt{2\pi e}+.5c(.8)^2\sum_{k=1}^{4}(.05+.17k)^{-2}<5.1.
\]

These analytic bounds justify the range gate. Multiplication by \(T\) removes
rate's inverse-time unit. Common LayerNorm handles remaining feature scales;
ridge additionally fits feature mean/std using training windows only.

## Budget, selection and retained evidence

The schedule is three seeds, 40 epochs, Adam 0.001 and batch size 128, without
scheduler, clipping, early stopping or automatic retry. A complete neural model
per seed has 1880 updates, 238480 training examples and 55600 validation examples.
Each seed shares 480 science seconds across four neural models plus ridge,
inside a 600-second provider limit. Model order rotates by seed. No measured
timing guarantee is assumed. Restore/import/download/preparation time before
`runner.run` is recorded and deducted from the same science budget.

Validation macro-F1, then validation cross entropy, then earliest epoch select
the checkpoint. The test is evaluated once only after all 40 training and
validation epochs. All five fixed ridge strengths are evaluated before its
single test. Incomplete training/search receives no test metric. No test
feedback may change this round's hyperparameters.

For validation F1 .70/.80/.85/.90/.95, records contain the first actually observed
epoch, cumulative training plus validation time, and science elapsed time.
Selecting an early checkpoint does not erase later work: the entire 40-epoch
cost remains. The training loss in each row is an online sample-weighted mean
of losses before each batch update, not a final-weight training-set evaluation.
Setup, preprocessing, training, validation, checkpoint I/O, selection, test,
feature extraction and every ridge solve are separately counted. Ridge solves
\((1/n)\|XW-Y\|_F^2+\lambda\|W_{\rm nonintercept}\|_F^2\); it does not divide
the residual norm by \(6n\).

Checkpoint storage is rolling: every epoch atomically replaces current
model/optimizer/RNG state, while a separate validation-best model is kept.
All epoch metrics, permutation hashes, steps and selection decisions remain.
This is not a full weight history. In-flight operations and final evidence
serialization can overrun a budget boundary; the actual overrun is reported.
The wrapper must verify the actual archive against its 10 MiB collection limit.

## Subject-paired analysis

Selected test artifacts contain logits, predictions, labels, subject IDs and
official window indices. Once all three seeds and all five methods finish,
`analyze.py` performs 2000 predeclared subject-cluster resamples with seed
20261218. Every method and training seed uses the same nine-subject resample,
retaining all windows of each selected subject. HCSN-minus-comparator mean
macro-F1 differences receive 2.5/97.5 percentile descriptive intervals,
conditional on these three training seeds. Overlapping windows are not treated
as independent samples. Incomplete panels produce no overall comparison.

The analysis verifies common protocol/source/qualification identities and
recomputes metrics from saved test scores. It retains each seed's shared costs
separately instead of arbitrarily allocating preprocessing time among methods.

## Reviewable source stages

1. `model.py`, `analytic.py`, `qualification.py` and its protocol: no-data gate.
2. `runtime_common.py`, `train_model.py`, `ridge.py`, `runner.py` and the task
   protocol: label-only experiment and complete cost ledger.
3. `analyze.py`: arithmetic on saved predictions, without further model calls.

The runner rejects an unsuccessful qualification, changed source, or different
Torch/CUDA software or GPU capability. Dataset bytes are supplied separately
and checked by fixed SHA256. Frozen manifests and actual result receipts are
required before reporting experimental findings.
