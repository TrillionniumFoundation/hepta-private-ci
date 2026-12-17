# Initial-gap NumPy reference and independent engineering gate

This directory adds a small reference for the instantaneous-reset model whose
initial state is stored as the positive gap g itself. The candidate kernel is
Git blob 607ec103d97a4abb6fa4805a658b5abbfb5fc996, exactly 7,663 bytes, with SHA-256
09195505f4d9d40155e1a52a5fff8b3ab5002c0b17ba14411269dbd9df4228ac.
The kernel was unchanged across both recorded engineering attempts.

The complete second attempt passed all 40 predeclared case groups. This is
evidence for the reference implementation on these deterministic fixtures.
It is not a model-training result, Monte Carlo distribution test, density
normalization proof, HIA/native implementation, or GPU performance result.
The original reset kernel and frozen scientific cohorts were not changed.

## Coordinates and model

The independent parameters are (g, mu, sigma, b, t), with g, sigma, b, t positive.
Observations are the integer reset count N and final positive gap U. In
particular, this implementation does not first calculate a rounded v = b - g
and then reconstruct g = b - v.

Let q = sigma squared times t, m = mu times t, and let phi_q denote the centered
normal density of variance q. Define the reflection term

    R(a, x) = exp(2 m a / q) phi_q(a + x + m).

Writing A = n b + g and H = (n - 1)b + g, the independent Decimal oracle uses

    p_n(u) = phi_q(A - u - m) - R(A, u),       n = 0 or u <= b;
    p_n(u) = R(H, u - b) - R(H + b, u),       n >= 1 and u > b.

This subtraction of reflected Gaussian terms is computationally different
from the kernel's stable logarithmic image-correction formula. The oracle
differentiates its Decimal log density by centered finite differences, at
both h and h/2, rather than copying the kernel's five score expressions.
At fixed g the zero-count barrier score is exactly zero. For positive counts
the derivative kink at u = b is rejected by the kernel; both neighboring
representable terminal-gap values are separately covered.

## Exact represented-input count decisions

For an already computed F64 endpoint increment delta, variance q, and supplied
positive exponential draw E, the bridge maximum above the initial state is

    D = (delta + sqrt(delta squared + 2 q E)) / 2.

For n >= 1 the threshold is h_n = g + (n - 1)b > 0. Crossing is equivalent to

    delta >= h_n, or q E >= 2 h_n (h_n - delta).

When delta < h_n, both sides of the unsquared comparison have the sign needed
to square without changing the inequality. Equality counts as crossing.
The kernel evaluates these comparisons using exact Fractions of the represented
F64 inputs, including the product q E. It does not use a rounded maximum.

The count cap 2^52 is inclusive. Crossing cap + 1 is an explicit error, not
truncation. Two boundary decisions and at most 52 binary-search decisions
suffice. After the count is fixed, U = N b + g - delta is formed as an exact
rational sum and converted to F64 once. A nonpositive or nonrepresentable
result is rejected. The returned voltage b - U is only a payoff/diagnostic
quantity; it must not replace the stored gap in a shared-barrier trajectory.

The independent count oracle computes the radical and floor at 4,096 Decimal
digits, then checks the candidate count and its successor using exact rational
boundary witnesses. Its fixtures include separately predeclared expected
counts. This verifies the represented-input comparison, not the error in the
preceding F64 calculation of q or delta, the normal/Exponential RNG, or an
exact-real guarantee for arbitrary continuous inputs.

## Coverage and observed accuracy

| Group | Count | Checks |
| --- | ---: | --- |
| Reflection density and five-coordinate score | 12 | 120/180 Decimal digits; h = 1e-24 times the coordinate magnitude (unit scale at zero); h/2 convergence; zero-count and both voltage branches; tiny initial gap; both sides of the derivative kink |
| Scalar count and gap boundaries | 15 | Exact equality and nextafter; endpoint equality; represented q E underflow/overflow; initial gap larger than barrier; count cap and cap + 1; one final gap rounding |
| Broadcasting | 1 | Six 2-by-3 sampling cells, and a 2-by-3-by-5 score tensor compared with scalar calls |
| Domain and numerical rejection | 12 | Invalid counts/gaps/draws, variance overflow/underflow, derivative kink, image underflow, and final gap overflow |

The predeclared F64 scaled error tolerance was 5e-11 times max(1, absolute
reference). The largest observed scaled error over the 12 log densities and
60 score coordinates was 1.0178658961866253e-15. Maximum h versus h/2 scaled
residual was 4.5438311688311696e-48, below the declared 1e-42 threshold.
The maximum 120/180-digit score difference was 5.826517796269712e-78, below
the declared 1e-70 threshold. These are high-precision numerical comparisons,
not interval-arithmetic or symbolic global error proofs.

Two explicit cancellation witnesses are preserved in the full result:

- With b = 1 and g = 2^-60, reconstructing g through rounded b - v yields zero.
  The new reference retains the positive input gap.
- At N = 2^52, b = 1, g = 1/2 and delta = 2^52 - 1/2, the exact rational
  final gap rounded once is 1; the naive sequential F64 expression gives 1/2.

## Execution and preserved incomplete attempt

The complete attempt ran on 2026-12-17 at 06:37:42 UTC using Python 3.12.16 and
NumPy 2.3.5. It returned exit 0 with complete=true, passed=true, no failures,
and unchanged kernel/oracle/runner identities. Wall time was 0.720433203 s,
child CPU time 0.706090 s, and peak resident memory 26,767,360 bytes.
The recorded limits were one CPU, nice +10, 512 MiB address space, a 15-second
soft CPU limit (16-second hard), a 30-second wall limit, and one numerical
library thread.

The first attempt is retained under attempts/initial_timeout. Its 15-second
wall limit expired after 38 of 40 groups had been written: all 12 density,
all 16 sampling/broadcast, and the first 10 rejection groups passed. Its
complete and passed flags correctly remain false. No assertion failure was
recorded. Wall time was 15.111994916 s, child CPU time 0.742987 s, and peak RSS
26,738,688 bytes. This is a failed execution gate, not a completed pass.

The second attempt reduced progress writes from every case to each suite
(and on failures), added case timings, and used the explicitly recorded new
resource limits. The 19 relevant function/constant/case-definition ASTs were
compared and found identical; the actual comparison is saved in
oracle_change_identity.json. The kernel, all 40 cases, expected values and
numeric tolerances were unchanged. No result-based case selection occurred.

The previously unfinished image-underflow and final-gap-overflow cases both
returned the expected ArithmeticError in the complete run, taking respectively
0.000313846 s and 0.000155880 s of observed wall time. Neither was intrinsically
blocking in that run. The cause of the first attempt's wall delay was not
isolated; a change in logging is not proof of its historical cause.

## Artifacts and scope limits

verification.json contains complete Decimal references, all five score
comparisons, exact rational count witnesses, binary64 input hex strings,
broadcast cells, domain errors, timings, and cancellation examples.
execution_receipt.json binds the actual source bytes before and after execution
and hashes the output files. stdout.log and stderr.log are the raw logs.
bounded_runner.py is the exact supervisor used for the recorded local paths.
The timeout source, runner, partial JSON, receipt and empty logs remain separate.

For another deliberate engineering run, use a fresh output location:

    python verify_initial_gap.py --kernel initial_gap_kernel.py --output /tmp/new-gap-verification.json

The verifier checks the frozen kernel identity before importing it.
A later kernel change needs a new declared gate and source identity.
The reference may reject extreme positive mathematical inputs whose intermediate
F64 quantities cannot be represented; these rejections are part of its contract.
It has no second-order autograd contract and does not differentiate through count
decisions. The full trajectory still needs payoff/decoder derivatives, a suitable
common history and mask, integrability assumptions, and an explicit integration
with the training/inference stack. Passing this local gate closes none of the
pending cloud artifact collection or real-model quality questions.
