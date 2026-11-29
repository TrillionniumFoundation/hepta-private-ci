# Exact optimal scaling of one original dual direction

## Question and historical boundary

The completed necessary-row diagnostic retains 55/60 original positive
multipliers for parent 37, 48/48 for 53 and 49/54 for 71. At its original
multiplier scale the filtered lower bounds for 37 and 71 are negative.
That diagnostic explicitly forbade rescaling and correctly returned
NO_UPGRADE. This separate protocol does not rewrite that result.

Removing nonnegative multipliers can increase the norm of their vector sum.
Consequently a negative fixed-scale dual objective is neither a feasibility
proof nor evidence that the remaining direction carries no information.

## Proposition

Consider only the recorded finite affine system A delta >= b and the original
closed Euclidean ball ||delta|| <= R. Let lambda be one supplied, nonnegative,
represented binary64 vector, interpreted exactly as dyadic rationals. Define

    alpha = lambda^T b
    v = A^T lambda
    beta = v^T v.

Any feasible delta satisfies alpha <= v^T delta <= R sqrt(beta).
Therefore alpha > 0 and alpha^2 > R^2 beta is a sufficient exclusion
certificate. The strict inequality is essential for a closed ball.

If beta = 0 and alpha > 0, the recorded affine system is inconsistent:
0 = v^T delta >= alpha > 0. This is a nonnegative Farkas ray.
It is not a statement that a neural decision cell is impossible at every
radius, because the recorded outer roundoff enclosure was constructed
for the original radius.

If alpha <= 0, the squared inequality alone proves nothing. In particular,
squaring a large negative alpha must never produce an exclusion.

## Relation to the original dual objective

For any scalar t >= 0, the original norm-minimization dual is

    D(t lambda) = t alpha - t^2 beta / 2.

For beta > 0 and alpha > 0 its exact maximum on this ray is
alpha^2/(2 beta), attained at t = alpha/beta. For alpha <= 0 the maximum
is zero at t=0. For beta=0 and alpha>0 the dual is unbounded above.

Comparing the positive finite maximum with R^2/2 gives precisely the
Cauchy inequality above. No square root and no floating scaling of the
multiplier vector is required. No numerical QP, NNLS, SVD, gradient or
new head is constructed. This is still an analytic scalar optimization,
and the result reports it explicitly.

The original Q147 experiment uses R^2 = ||parent_q||^2/4.
Before evaluating a ray the implementation rechecks the complete little
endian word hashes and requires exact equality of both

    D(lambda) = alpha - beta/2
    original_ball_objective_bound = ||parent_q||^2/8

with supplied previously recorded fractions. The outer source-owning
adapter must bind those expectations to the original authenticated
arrays, row order, necessity classification and receipt. Pure arithmetic
cannot grant that authority to itself.

## Why this can change a conclusion

With A=[1], b=[2], R=1 and lambda=[100], D(lambda)=-4800.
The same direction has t*=1/50 and maximum D=2 > 1/2.
The scalar scale alone obscures a valid exclusion.

With A=[1], b=[1], R=1 and the same lambda, the optimum is exactly 1/2.
The point delta=1 is feasible, so equality must not exclude it.
For b=-2 the positive squared margin also cannot exclude anything,
because alpha<0.

These are manufactured controls, padded to the fixed 147-dimensional
interface. They are not evidence that the original parents 37 or 71
will pass. Their alpha and beta must be reconstructed from the already
saved full arrays in a separately frozen actual execution.

## Numerical and work contract

Every source value is a finite, plain Python binary64 word. Inputs are
copied into immutable tuples and hashed in C-order little-endian f64,
including signed zero. All geometry uses Fraction arithmetic thereafter.
At most 4096 rows and exactly 147 columns are accepted.

Fraction numerator and denominator sizes are capped at 8192 bits.
Intermediate comparison products have at most 16384 bits. The module
aborts on a cap, without a feasibility or exclusion claim. This is a
bounded arithmetic contract, not a promise to process every possible
extreme binary64 system.

Counters distinguish word visits, bytes hashed, conversions, arithmetic
call attempts and budget checks. They are not hardware instruction counts.
Whole-process CPU, input reconstruction, imports, original certificates,
serialization, private artifact retention and final cleanup belong in the
actual external owner's accounting.

The complete JSON certificate, including its projected final ledger,
must fit 64 KiB and pass the final budget check before completion is
recorded. Interruptions and encoding-cap failures do not complete an audit.

## Scope of a future actual result

A successful ray excludes only this original recorded ball and system.
A failed ray is inconclusive: other nonnegative directions, feasible
heads or smaller improvements are not ruled in or out. A necessity
adapter can lift exclusion to joint original-world upper-bound attainment
only when every retained row is already proved necessary.

A positive forbidden-action value gap can quantify a strict objective
shortfall only after that separate theorem and its source premises are
composed explicitly. This module makes no quantitative regret, fresh
generalization, production adoption, minimum edit norm, new radius, or
physical First-Passage/Reset claim.
