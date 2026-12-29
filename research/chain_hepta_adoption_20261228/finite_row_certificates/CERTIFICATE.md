# Finite-row certainty-equivalent certificates

The standalone companion checks small rows of the Dirichlet joint
experiment. It does not change the upstream floating-point implementation.
Use Python 3.11 or later. The default Python Fraction interpretation treats
floating input as its exact binary value. In particular, pass the same
alpha, payoffs and risk coefficient used by the measured implementation.
For a fixed, declared complete support, row count R, error allocation
alpha, Jeffreys prior (all parameters 1/2), counts k, n = sum(k), certify
the closed confidence set. For each law q in that set,

    product(q_i ** k_i) >= K
    K = alpha/R * product_i product_{j=0}^{k_i-1} (1+2j)
                   / product_{j=0}^{n-1} (d+2j)

where d includes unobserved coordinates. This is the finite likelihood
constraint obtained by expanding the Dirichlet normalizer with the gamma
recurrence. The maximum-likelihood law is feasible because a mixture of
likelihoods cannot exceed their maximum. This code does not establish
the statistical assumptions on the source or the coverage of a changing
distribution.

## Proof objects

Multiply the moment coefficients by U = 2^96. For an integer objective c,
supply lambda at least max(c), t nonnegative and integer, and a feasible
probability vector represented with common denominator n U. Check its
normalization, positivity on the observed support and likelihood by
integer multiplication. With p_i = k_i/n on the observed support, require

    t^n * product_i k_i^k_i <= K n^n * product_i (lambda-c_i)^k_i.

Here and in products with exponent zero the coordinate is omitted. Then
lambda minus the expected objective is a sum of nonnegative terms on
the full support. Drop the unobserved terms and apply weighted AM-GM
to q_i (lambda-c_i)/p_i with weights p_i. The resulting geometric mean
is at least t by the two product inequalities. Thus the expectation
is at most lambda-t. The supplied law independently bounds the optimum
from the other side. Finding a proposal numerically is optional for this
proof. A coarse trial can widen an enclosure. Rechecking the integers
is mandatory and does not assume convergence or monotonicity of rounded
iterates.

For each outcome, subtract the minimum payoff and bound exp(-s) for the
resulting scaled difference s. On [0,16], consecutive Taylor sums 35 and
36 at -s/32 enclose the exponential by alternating terms. Round outward
on the grid and square outward five times. For the largest moment use
the upper coefficients in the dual and the lower ones with the feasible
law. For the smallest moment maximize the negatives of the lower
coefficients and evaluate the upper coefficients with its feasible law.
For nominal use the empirical probabilities directly.

The certainty equivalent equals the anchor minus log(moment)/eta. For
a moment in (0,1], multiply by powers of two until x is in [1/2,1].
For u=(1-x)/(1+x), sum 2 u^(2j+1)/(2j+1) for j=0,...,35. The remaining
positive terms are at most 2 u^73/(73(1-u^2)). The same formula at 1/2
encloses log(2). Apply endpoint order for the decreasing map, intersect
with the payoff range and check the outward binary64 conversion against
the exact rational endpoints.

## Usage and scope

    from certificate import certify
    limits, proof = certify([0, 85, 171], [-8, .8, 1.5], 1, 3, .05)
    checked, _ = certify([0, 85, 171], [-8, .8, 1.5], 1, 3, .05, proof)

The labels lower, upper and nominal each contain an interval for that
specific endpoint. For a conservative overall range take the first
number of lower and the last number of upper. Store the integer proof
without conversion to floating point. Run python test_certificate.py
for closed-form and branch checks.

The accepted profile has 1 to 8 atoms, integer total 1 to 256,
1 to 2^24 declared rows, alpha in [2^-32,1), eta in [1/256,16],
absolute payoffs at most 2^20 and risk-scaled span at most 16. No
general-prior, zero-count row, unknown-support or large-n floating
enclosure is claimed. Only successful verifications provide certificates.
