# What count editing actually computes

A period row stores three positive integer pseudocounts a. Let N
denote their sum. The forecast r=a/N is used in the existing
independent product across the remaining unobserved legs. A new
status gives the unit target e in its public period.

## Exact equivalence and its scope

The direct edit sets a'=a+e and r'=a'/(N+1). On the simplex
coordinates of r the gradient of half the three-class Brier loss
is r−e. One Euclidean gradient step with step size 1/(N+1)
already stays in the simplex and gives exactly

    r − (r−e)/(N+1) = (a+e)/(N+1).

The count recurrence is the simplified implementation of this
gradient update. The initial unit per category and distinct-key
counting are shared by both methods. Without tracking the same
accumulated N, step size and filtering, the identity need not hold.
Only the period of the observed status changes. This loss is scored
on the observed status for the update. The downstream objective
evaluates the advice outcome after composing leg predictions and
is not the loss whose gradient was taken.

For a one-hot period feature, the corresponding logits are one row
of a three-column linear layer. The chain rule for the softmax
cross-entropy gives the logit derivative r−e. Taking a step in logit
space instead gives probabilities proportional to r_i exp(η(e_i−r_i)).
This need not match a probability step. From the uniform forecast,
η=1/4 and one observation, the count output at that category is
1/2 while the logit output is exp(1/4)/(2+exp(1/4)) < 1/2.
This comparison tests different update geometries on fixed features.
It cannot identify a speedup over backpropagation through hidden
features or direct editing of a foundation model.

The fixed probability steps use exact fractions. The logit controls
start at log(a_i), use 40 significant decimal digits with half-even
rounding, subtract the maximum before exponentiation and normalize.
Persist the decimal logits. After an update floor the first two
probabilities to multiples of 10^−18 for downstream reporting and
assign the remainder to the last category. This conversion does not
affect the next logit update. Until an update use a/N exactly for
all forecasts. No fixed rate is selected on held-out results.

## Matched integer execution

For the explicit variable-step gradient form, recover the new
counts as

    ((N+1) a_i + N e_i − a_i) / N.

Every quotient is exact. An optimizing implementation may instead
just add the indicator. Both kernels use the same header consisting
of three positive 32-bit counts and a 32-bit variant, followed by
one byte per category in {0,1,2}. Output is three 64-bit counts.
All fields are little endian. Require N plus the event count to
be at most 2^32−1. Thus in the loop N is at most 2^32−2, so
(N+1) a_i + N e_i ≤ N² + 2N < 2^64. Subtraction cannot
underflow, the divisor is positive, and the output is safely
reusable. A validation failure before the final store leaves the
output untouched. Width failure requires a wider host fallback or
stopping, never silently skipping the event.

Every single step is checked against the exact posterior and the
same stream also runs in one call per nonempty period of each
receiver, order, panel, graph and feedback rate. Preserving within-row
arrival order is sufficient because rows evolve independently. The
latter checks final state throughput on an already collected stream.
It cannot supply real-time forecasts between updates. The call times
include language dispatch and do not isolate instruction latency.
