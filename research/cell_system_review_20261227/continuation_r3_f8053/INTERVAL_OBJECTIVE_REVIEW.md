# Exact-data continuous-objective review after a native update

## Mathematical object and relation to the native kernel

This checker encloses the **complete continuous network objective at the actual Q40 parameter vectors** produced by the native updater. Q40 inputs, initial state, targets and parameters are exact dyadic numbers. The source's binary64 literal constants are converted exactly with Decimal.from_float, then treated as real constants. In particular the 1e-6 RMS epsilon, 0.825 threshold, the three call coefficients and residual scale are the frozen source constants. This is the real-arithmetic extension of those literal constants; it is distinct from an F32 source parameter vector and from each rounded operation of a Float64 reference.

Both 64-wide layers, all input/drive/time/gate/output matrices, all temporal states, all resets and all 28 outputs are evaluated. The checker reads no native tape and imports neither the gradient generator nor the integer reference. Its inputs and source hashes must accompany every result.

The mean objective is

\[
J(\theta)=\frac1{2T}\sum_{t=1}^T\sum_{h=1}^{28}
(y_{t,h}(\theta)-z_{t,h})^2 .
\]

An old and new parameter vector are compared only with identical input events, targets and initial state. A strict finite-objective improvement is established when

\[
J_{\mathrm{new}}^{+}<J_{\mathrm{old}}^{-}.
\]

The positive number \(J_{\mathrm{old}}^{-}-J_{\mathrm{new}}^{+}\) is a lower bound on this particular improvement. If the intervals overlap, the checker reports that fact. It does not substitute a smaller empirical tolerance.

## Why the enclosure is outward

Addition, multiplication and division use separate 80-digit decimal contexts with ROUND_FLOOR and ROUND_CEILING. Interval multiplication takes all four endpoint products. Square uses a zero lower bound when its input crosses zero. Reciprocal refuses intervals containing zero. Negation uses copy_negate rather than a unary operation affected by a caller's default context.

The Decimal contract provides correctly rounded elementary arithmetic and an exponential rounded with ROUND_HALF_EVEN. For monotone exp and sqrt, the checker extends each rounded endpoint by one representable value in the outward direction. This also handles a correctly rounded exact endpoint conservatively. Integer and binary64 conversions are exact. These properties are the arithmetic assumptions of the computational enclosure, rather than an independent proof of the interpreter or processor.

Reference: [Python Decimal arithmetic documentation](https://docs.python.org/3/library/decimal.html), especially exp, sqrt, next_minus, next_plus, copy_negate and Context rounding.

The removable singularity in

\[
\phi(g)=\int_0^1e^{-gu}\,du
       =\sum_{k=0}^{\infty}\frac{(-g)^k}{(k+1)!}
\]

is handled uniformly with degree 64. The admitted hit probability is clipped into [0,1], and the source's time-step constants give \(0<\delta\le1\). Therefore \(g=(1/2+h-3/4)\delta\) lies in [-1/4,3/4]. The absolute remaining series is bounded by

\[
R_{64}\le
\frac{(3/4)^{65}}{66!}\,
\frac1{1-(3/4)/67}.
\]

Every later term-to-term ratio is no greater than \((3/4)/67\). The checker forms this bound from an exact Fraction and adds its upward decimal bound symmetrically. It refuses a gap interval outside the proved \(|g|\le3/4\) domain. The bound is approximately \(1.40604\times10^{-101}\); coefficient and operation roundoff are separately enclosed throughout Horner evaluation.

All other nonlinearities are monotone interval operations or the hull of the two continuous hit branches at their boundary. State updates use the complete affine flow. No state projection is inserted into the real model. Per-event objectives are summed and divided by exactly 2T.

## What a native decrease alone establishes

For a frozen target, let \(\widehat y\) be a native output, \(y\) the continuous output, \(q=2^{-40}\), and assume \(|\widehat y-y|\le\epsilon\) and \(|\widehat y-z|\le R\). Then

\[
\left|\tfrac12(\widehat y-z)^2-\tfrac12(y-z)^2\right|
\le R\epsilon+\tfrac12\epsilon^2.
\]

The native nonnegative squared-error and division-by-two operations compose into a floor to the Q40 grid, contributing less than q per head/event. The final average contributes less than q. Thus

\[
|\widehat J-J|
<28(R\epsilon+\tfrac12\epsilon^2)+29q.
\]

The previously proved global forward bound is too loose to infer every small continuous loss decrease merely from a 32-Q40-unit native improvement. The interval checker evaluates each frozen endpoint directly instead. It does not reuse the finite-sample 1e-6 engineering target as a global theorem.

For completeness, if a smooth-region gradient bound and a Hessian bound were independently available, a quantized step d would also obey

\[
J(\theta+d)-J(\theta)
\le \widehat g^\top d+\epsilon_g\|d\|_1+
\tfrac L2\|d\|_2^2.
\]

No such global gradient/Hessian claim is inferred from the present finite-difference sample. Direct endpoint enclosure is sufficient for the reported finite-objective comparison.

## Verification and scope

The initial independent preflight passed 7,594 assertions. Exact Fraction arithmetic checks both signs, cancellation, magnitudes beyond binary64's integer range, products, quotients and squares. Square-root endpoints are checked by exact rational squaring. Exp and phi are cross-checked at 260 digits, including zero and near-zero phi. Two complete seven-head networks have independent closed-form losses: 7/2 for constant heads and 2413/3072 for nonconstant identity input/readout paths. The latter exercise three events and a reset. Their 80-digit enclosures contain the exact rational values.

This is a method for verifying a frozen training-objective change. It does not measure unseen tasks, preservation of old skills, causal circuit advantage, improved proposal generation, or recursive self-improvement. Those require the separately tracked task and system experiments.
