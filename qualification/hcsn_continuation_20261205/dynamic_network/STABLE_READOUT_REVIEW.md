# Stable readouts: independent algebra, conditioning, and evidence review

This review does not fit a new head, generate a new dataset, inspect the fresh
ID/OOD evaluation, or change a sealed source. It reviews the supplementary
readout and query-interaction code and their already observed evidence, plus
the training-only spectral diagnostics in
`deployment_precision/precision_run_v2/PREPARATION.json`.

Reviewed source SHA-256:

- `readout_controls/run.py`:
  `96d18f5995cba9ef86856806164bb997b0d12756612a40e78328d473629a4db8`.
- `query_interaction/run_query.py`:
  `c7923b8f80876290b5a281016842094f6ddc821ee7a3f96f20d3e33e92486ba2`.

## 1. The least-squares construction is correct

Write X=[F,1] for an affine head and P=diag(1,...,1,0). The stacked problem

\[
\min_w\left\|\begin{bmatrix}X\\\sqrt\lambda P\end{bmatrix}w
-\begin{bmatrix}y\\0\end{bmatrix}\right\|^2
\]

is exactly ||Xw-y||^2+lambda||Pw||^2. Since P is a zero/one diagonal projector,
P^T P=P. The recorded normal residual X^T(Xw-y)+lambda P w therefore has
the correct coefficient. The query implementation leaves its constant and
query-dependent intercepts unpenalized and penalizes both feature blocks.
The lambda grid is selected on validation, with the first strict minimum kept.

At lambda=0, appending zero rows leaves the mathematical least-squares problem
unchanged. NumPy's default rcond depends on max(number of rows, number of
columns), so appending those rows modestly changes the numerical rank cutoff.
This is not a failure for these recorded full-rank designs: their smallest
singular values remain well above the FP64 cutoffs. Future exact-comparison
tests should nevertheless specify a common cutoff when testing transformed
formulations near a rank boundary. The official NumPy 2.3 contract is at
<https://numpy.org/doc/2.3/reference/generated/numpy.linalg.lstsq.html>.

The objective is sum squared error, not mean squared error, plus lambda times
the penalty. Moving to N-normalized loss changes the corresponding penalty to
lambda/N. An absolute lambda cannot be compared across changed data counts or
feature units without stating that convention.

The initial primary ridge uses a fixed lambda=0.01 and normal equations;
the supplementary grid uses augmented least squares. The improved supplementary
result changes both the permitted penalty and the solver. On these observations
all selected penalties are zero. It is therefore unjustified to infer that
the primary frozen representation lacks task information from its poor
fixed-penalty prediction.

## 2. What the observed spectra establish

The following are recorded training-design diagnostics, not new fits.
Coefficient maxima include the intercept coefficients as stored in the head.

| Frozen model / head | Seed | Rank | Design condition | Largest coefficient |
|---|---:|---:|---:|---:|
| HCSN affine | 65201 | 25 | 3.8355e8 | 401367.6 |
| HCSN affine | 65203 | 25 | 1.1584e8 | 274277.5 |
| HCSN affine | 65209 | 25 | 1.2625e8 | 67760.1 |
| HCSN query interaction | 65201 | 50 | 1.9588e10 | 8162.9 |
| HCSN query interaction | 65203 | 50 | 2.4853e9 | 6749.5 |
| HCSN query interaction | 65209 | 50 | 4.0300e9 | 10038.1 |
| Tanh query interaction | 65201 | 50 | 2.2359e8 | 1471.0 |
| Tanh query interaction | 65203 | 50 | 5.2411e8 | 6411.3 |
| Tanh query interaction | 65209 | 50 | 5.0667e7 | 762.6 |

The HCSN interaction design is more ill-conditioned than its affine design,
yet its fitted coefficients are smaller. Condition number describes worst-case
perturbations across all target directions, and changes with column units;
the actual target alignment and feature-error directions also matter. Neither
condition number nor coefficient size alone predicts the actual deployment
error. They are reasons to run the already defined precision experiment.

For an affine prediction, decompose the exact perturbation as

\[
(f+\delta f)^T(w+\delta w)+(b+\delta b)-(f^Tw+b)
=w^T\delta f+f^T\delta w+\delta f^T\delta w+\delta b.
\]

Actual floating accumulation adds another rounding term. Consequently
feature error times coefficient norm can dominate even when each recurrence
state is accurate and normalized. Cancellation in large positive and negative
head terms is a separate risk. The full-FP32 experiment correctly measures
these effects together; head-only serialization isolates only part of them.

The observed affine design smallest singular values are approximately
3.37e-8, 1.11e-7, and 1.02e-7. The initial fixed lambda=0.01 suppresses many
directions whose squared singular values are far below that penalty. A grid
whose smallest positive lambda is 1e-5 still leaves a large interval between
that value and the squared small singular values. The current grid shows that
zero wins among its five choices; it does not establish that every strictly
positive stabilizing penalty loses.

## 3. Preconditioning that preserves the objective

Let mu be the training feature mean and S a positive diagonal scale matrix.
Define Z=(F-1 mu^T)S^-1 and fit a,b' so predictions are Za+b'. The same
original affine function is obtained with

\[
w=S^{-1}a,\qquad b=b'-\mu^TS^{-1}a.
\]

Centering and scaling can improve the conditioning of fitting and remove a
large intercept-related scale imbalance. To preserve the original ridge
objective, however, its penalty must become

\[
\lambda a^TS^{-2}a.
\]

Using lambda||a||^2 instead chooses a different prior. Such a prior may be
useful, but it must be identified as a new candidate and selected with training
and validation data. A transformed minimum-norm solution can also differ from
the original minimum-norm solution in a rank-deficient problem.

QR/SVD avoids forming X^T X, whose condition is the square of X's full-rank
2-norm condition. This improves numerical fitting. It does not recover feature
information already lost when a low-precision encoder forms its output.

For a thin SVD X=U Sigma V^T, the whitened design X V Sigma^-1=U is well
conditioned. At inference a new row still becomes x V Sigma^-1, so a
perturbation becomes delta x V Sigma^-1. The inverse singular values have
moved into the feature transform; they have not disappeared. Mapping the
head back gives the same large coefficients. An untruncated algebraic
whitening is therefore not by itself a proof of FP32 deployment stability.

## 4. Exact simplification of the binary-query head

The interaction predictor is

\[
\widehat y=w^Tf+v^T(qf)+cq+b,\qquad q\in\{-1,+1\}.
\]

Define w_+=w+v, w_-=w-v, b_+=b+c, b_-=b-c. It is exactly two affine
heads selected by the already supplied query:

\[
\widehat y=w_q^Tf+b_q.
\]

This replacement uses the same 50 stored coefficients and only one 25-term
affine prediction per example. Precomputing the two heads in high precision
then serializing them changes rounding behavior, not the exact mathematical
function. That numerical representation can be evaluated separately, with
its own immutable artifact; no benefit is assumed here.

The penalty transforms as

\[
\|w\|^2+\|v\|^2
=\tfrac12(\|w_+\|^2+\|w_-\|^2).
\]

Thus separate fitting by query group is equivalent to ridge lambda/2 per
group when each group uses unnormalized sum squared error and unpenalized
intercept. Using the old lambda in both group solves changes the estimator.

After ordering rows by query, the interaction design is a block-diagonal
matrix of the two affine group designs multiplied by a square transform T
with T T^T=2 I, up to column ordering. All singular values are scaled by
sqrt(2), so its condition number equals the block-design condition. Splitting
the head does not intrinsically cure the least-squares conditioning; its
benefit is a simpler arithmetic path and an explicit audit of each query group.

## 5. Changes that can control feature-noise amplification

### Noise-aware regularization or truncation

For centered features, ordinary ridge has singular filter

\[
w_\lambda=\sum_j\frac{s_j}{s_j^2+\lambda}(u_j^Ty)v_j,
\qquad \max_{s\ge0}\frac{s}{s^2+\lambda}=\frac1{2\sqrt\lambda}.
\]

Hence ||w_lambda|| <= ||y||/(2 sqrt(lambda)), which bounds amplification
of norm-bounded feature perturbations. This may sacrifice a small FP64 fitting
advantage to gain precision robustness. The intercept is removed by centering
for this bound; an unpenalized constant cannot be included in the same filter.

Paired FP64/FP32 feature differences on **training or reserved calibration**
inputs can supply a numerical error covariance Omega. If perturbations have
conditional mean zero and covariance Omega, expected squared prediction error
adds w^T Omega w to the nominal error. Without that mean-zero condition, bias
and cross terms must also be included. For a deterministic ellipsoid
delta f=Omega^(1/2)z, ||z||<=epsilon, the worst absolute prediction perturbation
is epsilon sqrt(w^T Omega w), without requiring a stochastic model.

This yields a justified generalized penalty or constrained head norm. Solve
the corresponding stacked least-squares system using a factor of Omega;
do not explicitly invert a normal matrix. Noise calibration and penalty
selection cannot use the current fresh evaluation as if it remained blind.

Truncated SVD is another explicit new candidate. A training-design perturbation
of operator norm epsilon can move a singular value by up to epsilon; a mode
at that scale cannot be treated as robustly separated from numerical noise.
Any truncation threshold and validation grid should be frozen before a new
evaluation. Retaining only well-resolved modes controls amplification but can
discard precisely the task information that the high-precision head used.

### Stable representation before the readout

If a useful signal is below the resolution of the stored features, centering
after quantization cannot reconstruct it. Options include computing a physical
deviation channel directly before a large mean is added, improving the density
state or reward evaluation precision, and retaining higher precision only in
the sensitive final features and accumulation. Each option has a cost and a
new implementation contract. Only the feature/accumulation remedy should be
called mixed precision; it is not the existing full-FP32 candidate.

For this probability-law model one can precompose the affine output with the
fixed feature matrix: g_i=C_i w_i and prediction=sum_i x_i^T g_i+b. On the
unit-mass simplex, subtracting any constant a_i from g_i and adding sum_i a_i
to b leaves the exact function unchanged. This exposes the relevant
oscillation of g_i rather than just a coordinate-dependent head norm.
It may reduce cancellation, but it has not been measured here. If a floating
state has mass 1+epsilon_i, that gauge change alters its computed prediction
by -sum_i a_i epsilon_i. An implementation must account for that term or
declare its invariant-preserving numerical convention; it cannot silently
renormalize a sealed experiment.

## 6. Combining exact head fits with hidden learning

There is a direct route to a better optimization comparison without claiming
that all network weights are analytically identifiable. Define

\[
J(\theta)=\min_{w,b}\|F_\theta w+b\mathbf1-y\|^2+\lambda\|w\|^2.
\]

For lambda>0 with an identifiable intercept, the head minimizer is unique.
At its optimum, the envelope derivative is

\[
dJ=2r^T(dF_\theta)w,
\]

because terms through the optimal w,b vanish by their first-order conditions.
The hidden Jacobian still needs the full temporal adjoint. This is a
variable-projection or separable least-squares strategy: exact local head
construction removes poor head optimization as a confound while hidden
learning is evaluated on what it adds. With lambda=0, changing numerical rank
can make the derivative ill-conditioned or nonsmooth and requires an explicit
rank contract.

This separation is established methodology, not a new HCSN theorem; see
Golub and Pereyra, *SIAM Journal on Numerical Analysis* 10(2), 413–432 (1973),
<https://doi.org/10.1137/0710036>. The formula above is its direct regularized
application to the current architecture.

## 7. Evidence boundaries and the next valid comparison

The supplementary head and query protocols were written after primary test
behavior was visible. Their fit phases correctly restrict fitting and lambda
selection to train/validation and seal candidates before their own test
forwards. Their evaluated populations were nevertheless previously exposed.
The reports identify that fact. A separate-process seal does not retroactively
make an adaptively proposed architecture an original blind primary arm.

The all-candidate fresh ID/OOD precision evaluation is an appropriate next
check of the frozen candidates. It preserves all methods and all precision
outcomes, rather than selecting the most favorable fresh score. Those data
must not then be reused as a new blind cohort for a stabilizing penalty,
feature redesign, or revised hidden optimizer inspired by their results.

A minimal future stability comparison would predeclare: the unchanged FP64
candidate; its already-defined full-FP32 version; an exactly equivalent
precomposed/group-head numerical representation; one noise-aware regularized
or truncated candidate selected on training/calibration plus validation; and
an explicitly costed mixed-precision candidate. Freeze each artifact before
a separate evaluation. Compare accuracy and measured end-to-end cost for
these exact functions and numerical implementations.

The present evidence supports analytic construction of a useful local head
and exposes an optimization/conditioning confound. It does not establish that
backpropagation is unnecessary for general representation learning, that
random features solve arbitrary multimodal tasks, or that the current
financial drift improves all equal-budget generic alternatives.
