# Native local credit for a Bernoulli linear head

This package implements the raw local score `(action - probability) * features`
in HIA Q24 arithmetic. It separates that score from a bounded eligibility trace.
The native kernel consumes the probability recorded before the action; it does
not compute a sigmoid, establish probability provenance, train parameters or
accept a candidate model.

## Exact reference and scope

For fixed pre-action features x, let z = theta^T x + beta and p = sigmoid(z).
Conditionally on those features, action a is Bernoulli(p). Let r0 and r1 be the
conditional rewards, independent of theta once the action/features are fixed.
The derivatives are different for probability, logit and head parameters:

\[
\partial_p J=r_1-r_0,\qquad
\partial_z J=p(1-p)(r_1-r_0),\qquad
\nabla_\theta J=p(1-p)(r_1-r_0)x.
\]

The logit score satisfies `d log pi(a)/dz = a-p`. Consequently, for any baseline
b fixed before the action (conditional on the same state),

\[
\mathbb E[(r_a-b)(a-p)x]=p(1-p)(r_1-r_0)x,
\qquad\mathbb E[(a-p)x]=0.
\]

This follows by summing the two supported actions; no sampling approximation is
needed. An uncorrected action-dependent baseline does not generally cancel.
For reward `r_a=a` and baseline `b_a=a`, the estimated update is always zero while
the true logit gradient is nonzero for interior p and nonzero x.

The result concerns parameters of this linear head with fixed features. Recurrent
state, shared encoder parameters, cross-Cell dependencies and delayed NDU outcomes
need their actual derivatives or a separately valid estimator. The score formula
alone does not replace BPTT, prove useful credit, or establish RSI.

## HIA representation and ABI

Let `Q = 2**24`. The kernel receives p_q in `[0,Q]`, a in `{0,1}` and signed
feature integers x_q in `[-8Q,8Q]`. It returns

\[
s_{q,i}=\operatorname{RNE}((aQ-p_q)x_{q,i}/Q).
\]

There is no clipping or normalization in this kernel. Its raw score can have
L1 norm larger than the state kernel's radius `4Q`. Each individual score remains
within `[-8Q,8Q]`, so it can be passed as that state kernel's drive with activation
Q. Such a transition still needs independent eligibility/credit justification.

The ABI is one synchronously borrowed mutable byte buffer, at most 4,160 bytes.
The header consists of eight little-endian uint64 words: tag `HBSQ24V1`, version
1, width, p_q, action, reserved zero, output raw-score L1 norm, output sampled-action
probability in Q24. Each row contains signed int64 feature and output score.
Widths 1–256 are an isolated arithmetic domain; the persistent state adapter's
production-width restriction remains 5–256.

At p_q=0 only action 0 is admitted; at p_q=Q only action 1 is admitted. Their score
is zero. The impossible observed action is refused without any output writes.
These endpoints are degenerate represented policies and limiting score values;
they are not finite logits with a defined off-support log probability.

All rows are validated before writes. The product magnitude is at most `8Q**2`
and the accumulated raw-score L1 norm at most `2048Q`; both fit signed int64.
The second pass writes distinct output words, preserving features and headers.
The host must still supply a live, exclusive, correctly sized allocation. Finite
validation does not certify arbitrary-pointer safety or whole-language soundness.

## Represented probability, true probability and rounding

The exact enumeration's actual sampling law is p_hat = p_q/Q. One possible sampler
draws an integer uniformly from `[0,Q-1]` and selects action 1 iff it is below p_q.
The qualification sums its exact two action masses. It does not report a Monte
Carlo estimate or differentiate through a piecewise-constant probability quantizer.

Write x_hat = x_q/Q. The native score differs from `(a-p_hat)x_hat` by at most
`1/(2Q)` in each coordinate. Therefore its reward-weighted expectation differs
from the smooth-reference logit-head gradient at p_hat by at most

\[
\frac{\mathbb E_{\hat p}|r_a-b|}{2Q}.
\]

Baseline cancellation in fixed precision can retain this rounding residual. The
runner checks the bound as an exact rational inequality, including half-way ties,
signed features, constant rewards and two action-independent baselines.
Recorded rational numbers use decimal numerator/denominator strings to preserve
integers larger than the exact range of a JavaScript Number.

If a true sigmoid probability p is rounded to p_hat and the actual sampler uses
p_hat, comparison with the smooth gradient at p adds at most
`abs(x_hat*(r1-r0))*abs(p-p_hat)`, because `p*(1-p)` is 1-Lipschitz on `[0,1]`.

If the sampler instead uses p while the recorded score uses p_hat, the unrounded
estimator has the additional mismatch term

\[
(p-\hat p)\,\mathbb E_p[r_a-b]x_{\rm hat}.
\]

The qualification checks this decomposition and its rounding residual separately.
When rounding removes an action that the true sampler can still emit, the input
contract is incompatible: that case is recorded as a support mismatch, never as
a valid unbiased update. A caller must bind the correct pre-action sampler law,
feature identity and parameter version to the actual outcome.

## Projection counterexample and control

For p_hat=1/4, x=(8,0,0,0,0), zero previous trace and zero decay, the two raw scores
are -2 and 6 in the first coordinate. Their expectation is zero. The retained
radius-4 state kernel changes the second to 4, giving expected trace -1/2 even
for a constant reward whose policy gradient is zero. For reward r_a=a, the raw
gradient is 3/2 and the bounded estimator is 1. This bias is exact, not rounding.

The native experiment also uses x=(1,-1,0,0,0), where neither action saturates the
radius and the raw and bounded expectations agree. This control verifies the
source of the discrepancy without claiming that every bounded trace is invalid
for every objective. Decay and projection remain separate algorithmic choices.

## Reproduction and qualification boundary

```sh
python qualification/cell-hia-local-credit/qualify_score.py \
  --hepta-root /path/to/clean/Hepta-at-1f42d962 \
  --output /path/to/new/score-run
```

The compiler checkout must be clean at `1f42d962952a9ab76ac9d09be453d074e587b7fb`.
The runner builds a fresh object and shared library with the direct native backend,
executes all widths and numerical boundaries, and retains exact input/output bytes.
It then enumerates the supported actions for fixed rational probabilities,
rewards and signed features, and connects actual raw native scores to the retained
native trace kernel. Results distinguish fresh score compilation from trace-artifact
reuse. These are finite arithmetic and estimator checks, with no task-performance,
production-adoption, unbiased projected-trace, global-credit or RSI claim.
