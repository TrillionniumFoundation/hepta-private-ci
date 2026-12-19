# Fixed-feature CE parameter editing: frozen comparison v1

This experiment measures a bounded empirical critic subproblem. It does not
train an encoder, decoder, natural-media model or recursive NDU continuation.
The gradient baseline is the analytic full-batch gradient of this same head
objective, without an autograd framework. It is not a complete-backbone BP run.

## Objective and data

For each action separately, minimize
`J(theta) = mean((expm1(eta*r)-eta*r)/eta^2) + lambda*||theta-p||^2/2`,
with `r = X theta - y`, fixed prior `p`, `lambda=1/4`, `eta=1/2 or 1`.
Feature width is 64 plus a constant-one bias, so parameter dimension is 65.
All six cases are the Cartesian product of `N in [1,8,64]` and the two eta
values. Features, labels and prior use the deterministic rational construction
in the frozen program, with no random sampling or fitted data generator.
Inputs and coefficients are retained in full; these are numerical test cases,
not independent natural episodes or a coverage demonstration.

The zero-based construction is fixed before any fit:
`X[i,j]=(((i+1)*(j+3)+i*i+3*j*j) % 127 - 63)/128` for `j=0..63`,
`X[i,64]=1`, `y[i]=((7*i+2) % 19 - 9)/8`, and
`p[j]=((5*j+3) % 17 - 8)/256` for `j=0..64`.
These bounded dyadic rationals are exactly representable in binary64.
The cases are nested deterministic rows, without an iid or heldout claim.
The fixed case order is increasing N, then eta; repetitions are indexed 0..10.

## Compared methods

1. Analytic full-batch gradient descent with Armijo line search.
2. Primal Newton with a dense 65 by 65 Hessian solve.
3. Primal Newton with the exact Woodbury identity and an N by N solve.
4. Sample-space dual Newton with its N by N Hessian solve and explicit domain
   `v > -1/eta`; recover `theta=p-X.T v/(lambda*N)`.

The Woodbury comparison is mandatory: reducing matrix dimension alone must not
be presented as a new advantage over already available linear algebra.
All methods start from the same prior in primal coordinates; dual starts at
zero, which maps to that prior. Stop on the same computed primal gradient
Euclidean norm <= 1e-8. Maximum iterations are 500 for gradient descent and 80
for the Newton methods. Line search has at most 60 halvings and Armijo constant
1e-4, with no acceptance slack. Every failure remains a result. There is no
data-dependent change of parameters or repeat of a failed scientific dispatch.

Each line search starts at one and tests `2**(-h)` for `h=0..60`, hence at
most 60 halvings and 61 trials. Nonfinite trial objectives and infeasible dual
trials are rejected by halving, without clipping an exponent or objective.
Primal methods retain `v=expm1(eta*(X theta-y))/eta` at their final evaluated
iterate as the dual comparison vector. The dual method retains its actual
optimized v. An interrupted fit may lack that final evaluation; it is kept as
incomplete with its last vectors/trace, rather than reconstructing a success.

Each case has 11 measured repetitions of all four methods. Rotate the method
order by repetition index modulo four. There are 264 attempted fits, no hidden
warm-up fits, and the first repetition remains in all reported summaries.
Method-specific Gram preparation occurs inside each measured fit. Shared input
construction, file writing and independent reference evaluation are outside fit
timings and included in whole-study wall and CPU time. Report wall and process
CPU separately; process peak RSS is whole-process, not exclusive fit memory.

## Validation and interpretation

Retain every iteration, accepted step, original final coefficient vector,
dual vector, objective, gradient norm, status and measured duration. A separate
80-digit mpmath evaluation checks each distinct returned vector, exact binary64
inputs, primal gradient and primal-minus-dual gap. Reference residual <=2e-7,
finite values, dual feasibility, and a nonnegative reported high-precision gap
are validation criteria. A negative gap is retained as a validation failure,
never clipped. This is an independent high-precision numerical check, not an
outward-rounded interval bound. Repetitions with different bit patterns are
retained and each distinct result is checked.

Reference inputs use exact integer ratios of the original binary64 words,
and candidates retain decimal values, hexadecimal floats and full IEEE bytes.
The mathematical conjugate permits the closed boundary `v=-1/eta` with value
`1/eta^2`; the dual Newton search itself requires the open domain above.
An eligible timing attempt must both have solver status `converged` and pass
all reference criteria. High precision alone supplies no rigorous arithmetic
error bound; gradient/gap-derived distances are conditional diagnostics.

Summaries must include failed attempts, all repetitions, median/min/max times,
iteration and linear-solve counts, and pairwise ratios. Compare dual against
both gradient descent and the faster primal Newton variant only when all paired
attempts validate. No timing ratio is interpreted as full-backbone training
acceleration or a production HIA measurement. The strong-convexity and dual-gap
identities are analytical; any numerical bound needs its stated arithmetic
conditions. No synthetic result supplies source grants, iid episodes or policy
qualification to the production Cell path.

Every timing summary includes all completed attempts, including failures.
For a pairwise ratio, all 11 corresponding repetitions must validate. Ratios
are `dual time / baseline time`, with every paired ratio retained. The faster
primal variant is chosen by the median of all 11 times for that case and clock
(wall and process CPU are reported separately), only if dual and both primal
Newton variants validate throughout. No unsuccessful pairing is filtered into
an apparent successful speed comparison.

## Execution

Use ordinary hepta-runtime Colab CPU execution, with one CPU and all numerical
library thread counts set to one before NumPy import. Preserve the original
environment, frozen source hashes and dispatch identity. Retain a 60 CPU-second,
90 wall-second, 512 MiB address-space ceiling; do not lengthen work to meet a wall-time target.
Execute the frozen study once after independent source review. Collect original
outputs even on partial failure and do not silently refit during review.

The process pins the lowest available Linux CPU. A 59-second CPU soft signal
precedes the 60-second hard limit, and an 89-second alarm precedes the runtime's
90-second wall limit, reserving a short opportunity to preserve partial output.
Signals stop the remaining study; they do not schedule retries. A hard kill may
leave a `started` attempt without `finished`, which remains incomplete evidence.
`attempts.jsonl` preserves each start and completed trace before subsequent
fits; `references.jsonl` preserves completed independent evaluations. Both are
written and fsynced outside fit timers. Resource setup and NumPy import occur
before the fit loop; `environment.json` preserves versions, BLAS configuration,
thread settings and resource limits before the first fit, including partial
runs. No benchmark method is called as a warm-up.

`results.json` records all fits, checks and summaries. Its whole-study snapshot
is taken before final serialization; `resources_after_results_write.json`
records elapsed wall/CPU and process peak RSS after the full results write.
The external runtime receipt remains the record through process exit. Inputs,
source hashes, run-start metadata and all partial JSONL files are retained.
Run `python compare.py --output results_v1` into a new output directory. The
program checks `SOURCE_MANIFEST.json` before admitting any measured fit.

These implementation clarifications were made before scientific dispatch to
fix input identity, incomplete-result semantics, fair pairing, exact reference
inputs and resource-receipt preservation; no result or measured fit informed them.
