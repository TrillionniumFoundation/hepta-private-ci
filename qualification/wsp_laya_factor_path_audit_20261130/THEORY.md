# Factor paths, merged matrices, and represented parameter edits

This is an arithmetic statement about the original Laya adapter form, not a measured model-quality result.

The pinned HeptaTrader implementation computes an adapter as `B(Ax)` with two linear operations, and adds its result to a frozen base branch. Its profile check builds an effective matrix `base + B@A`. That distinction matters even when every factor is finite F32 and the two-entry reduction order is fixed.

## A zero effective matrix can have a nonzero scalar forward

Let

\[
A=\begin{pmatrix}2^{24}&1\\3\cdot2^{24}&3\end{pmatrix},\quad
B=\begin{pmatrix}3&-1\end{pmatrix},\quad x=(1,1)^T.
\]

The exact real matrix BA is zero. Its two scalar F32 dot products also return the all-zero matrix, for either two-term order and either rounded multiplication plus addition or fused multiplication-addition.

However, the first inner sum rounds from `2**24 + 1` to `2**24`. The second rounds from `3*2**24 + 3` to `3*2**24 + 4`. The outer factor operation therefore returns -4, while applying the merged zero matrix returns 0. All represented inputs and intermediate outputs in these cases are finite. The control computes every case with the previously pinned exact-rational RN-even implementation.

This supplies a stronger obstruction than a different rounding result for a nonzero effective row: a norm measured solely on the merged adapter can be zero while its scalar factor branch is nonzero. Scaling B by admissible powers of two increases the finite discrepancy while preserving BA=0. We do not claim an unbounded output within the finite F32 format, nor that the current moderate Laya factors implement this manufactured example.

The two-column construction can be zero-padded to a wider matrix algebraically. That does not establish that a specific original frozen encoder emits the witness input, or that a GPU kernel uses this exact scalar operation trace.

## An exact path diagnostic

For real values represented by the original F32 words, define

\[
M=BA,\qquad P=|B||A|.
\]

Entrywise, P is nonnegative and P >= |M|. The diagnostic records exact rational values of the squared Frobenius norms, the ratio ||P||_F^2 / ||M||_F^2 when the denominator is nonzero, and the number of cancelled coordinates. A zero denominator is explicitly reported and never divided through.

For rank one, P=|M|, so the ratio is exactly one whenever M is nonzero. This identity does not imply equal floating factor and merged forwards: even without cancellation, the two computation graphs contain different rounding points. Rank-two cancellations can make the ratio large. The diagnostic is independent of input activations and makes no causal statement about the observed prediction gap.

## A scalar error envelope including gradual underflow

Assume every elementary rounded operation is F32 round-to-nearest, ties-to-even; gradual underflow is enabled; each dot-product term requires at most one multiplication and one addition; and no intermediate operation overflows. Fused operations use no more rounds, so the same conservative count covers them. These are declared arithmetic assumptions, not an inferred CUDA/ROCm contract.

Set u=2^-24 and eta=2^-150. For any finite exact result with no rounding overflow,

\[
|\operatorname{RN}(y)-y|\le u|y|+\eta.
\]

For a scalar dot product containing d terms, unrolling at most 2d rounded operations gives

\[
|\operatorname{fl}(a^T x)-a^T x|
\le\gamma_{2d}|a|^T|x|+\tau_{2d},
\qquad
\gamma_n=\frac{nu}{1-nu},\quad
\tau_n=\frac{n\eta}{1-nu}.
\]

One can see this directly by propagating the absolute local errors through additions: each contribution is multiplied by at most (1+u)^n, and (1+u)^n <= 1/(1-nu) for nu<1. The additive term covers subnormal rounding; exact zeros and signed-zero distinctions do not invalidate the magnitude inequality.

If A has d columns and r rows, applying the inner bound componentwise and then the outer bound yields

\[
|\operatorname{fl}(B\operatorname{fl}(Ax))-BAx|
\le \alpha P|x|+\beta,
\]
\[
\alpha=(1+\gamma_{2r})(1+\gamma_{2d})-1,\qquad
\beta_i=(1+\gamma_{2r})\tau_{2d}\sum_k|B_{ik}|+\tau_{2r}.
\]

Taking Euclidean norms and bounding the operator norm by the Frobenius norm gives

\[
\|\operatorname{fl}(B\operatorname{fl}(Ax))-BAx\|_2
\le\alpha\|P\|_F\|x\|_2+\|\beta\|_2.
\]

The implementation records alpha, ||beta||_2^2 and alpha^2||P||_F^2 as reduced exact rational pairs. It does not round a square root and call that a certified bound. Decimal approximations, if displayed separately, are descriptive only.

This envelope concerns the adapter branch. A complete base-plus-adapter computation has additional base-branch and final-addition arithmetic. Reduced-precision tensor-core inputs, alternate rounding modes, flush-to-zero, overflow and unobserved backend traces are outside this theorem.

## Consequences for a weight editor

A proposed factor edit needs an explicit representation policy. Keeping a declared nonzero B fixed while solving for a final-row A avoids silently replacing the computation by a merged linear layer. Arbitrary gauge changes require separate factor-forward verification and numerical budgets. A merged norm check remains useful as a parameter constraint, but alone cannot certify the implemented function.

The actual audit reads all five present factor pairs from the two fixed original adapters. The parent has no stored ACT adapter, so no fabricated parent ACT factor is added. The study performs exact parameter arithmetic only; real feature extraction, forward parity, direct-edit quality, matched training, future data and production adoption remain separate gates.
