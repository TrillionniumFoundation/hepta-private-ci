# A checkable global objective-gap bound for the converged CE baseline

The existing frozen-readout experiment continued all 207 cross-entropy
candidates to a declared convergence rule. That is useful numerical
evidence, but an optimizer stopping flag is not a rigorous objective-gap
certificate. This work checks the already serialized weights; it performs
no further fitting and makes no new model selection.

## Primal and feasible dual

Let X contain n finite row features, Y one-hot labels for K classes, W the
serialized coefficient matrix and b an unpenalized intercept. Fix lambda>0.
The objective used in the existing comparison is

    P(W,b) = mean_i[log(sum_k exp(z_ik)) - z_i,y_i]
             + lambda ||W||_F^2/2,             z = X W + b.

Every matrix Pi with nonnegative entries and

    sum_k Pi_ik = 1 for every row i,
    sum_i Pi_ik = sum_i Y_ik for every class k

provides the lower bound

    D(Pi) = -mean_i sum_k Pi_ik log(Pi_ik)
            - ||X^T(Pi-Y)/n||_F^2/(2 lambda).

Use the convention 0 log(0)=0. The column constraint is essential: it
eliminates the unpenalized intercept term. Row normalization alone does not
make a valid dual witness for this primal.

For any simplex vector p, log(sum exp(z)) >= p dot z - sum p log(p).
Applying that inequality row by row and then completing the square in W
proves D(Pi)<=P(W,b) for every W,b. Consequently

    0 <= P(W,b) - inf_{U,c} P(U,c) <= P(W,b) - D(Pi).

Weak duality alone is sufficient for this certificate. No assumption that
the optimizer found a global minimizer, no strong-duality numerical claim
and no Hessian condition estimate is needed. The objective is convex in
this fixed readout. The result says nothing about the full nonlinear
encoder, unconstrained classification accuracy, held-out risk or returns.

This is an application of standard convex conjugacy, not a new theorem
about the power of GPT. Background: Rifkin and Lippert (2007), *Value
Regularization and Fenchel Duality*, Journal of Machine Learning Research
8, 441–479, https://www.jmlr.org/papers/v8/rifkin07a.html.

## Exact feasibility after proposal rounding

A floating softmax evaluated at the saved model is only a proposal. The
certificate uses an integer matrix Q with a fixed denominator S=2^52:

    Pi = Q/S,   Q_ik >= 0,
    sum_k Q_ik=S,
    sum_i Q_ik = S * count(y_i=k).

Largest-remainder row rounding is followed by finite integer transport
from excess columns to deficit columns. A transfer subtracts and adds the
same nonnegative integer in one row, preserving its exact sum. It is
limited by the available mass and by the two remaining column deficits.
Every transfer eliminates an excess/deficit or an available source entry;
the finite procedure either reaches exact margins or fails. Its choice of
rows affects tightness only, not certificate validity. The verifier checks
all integer conditions itself and does not trust a producer feasibility
flag or any floating tolerance.

## Outward arithmetic contract

The proof evaluates the exact real primal at the submitted finite binary64
X, W, b and lambda, interpreted as dyadic rationals. It does not substitute
a rounded BLAS matrix product for X W. Integer dot products and the two
quadratic terms are evaluated exactly; rational divisions and transcendental
enclosures are rounded outward on a fixed 128-fractional-bit grid.

For logarithms, range-reduce a positive rational to m in [1,2), use
u=(m-1)/(m+1) in [0,1/3], and sum

    log(m)=2 sum_{j=0}^{N-1} u^(2j+1)/(2j+1) + remainder,
    0 <= remainder <= 2 u^(2N+1)/((2N+1)(1-u^2)).

The same enclosure at u=1/3 bounds log(2); integer multiplication with the
range-reduction exponent respects its sign. Each intermediate product,
division and sum is enclosed with integer floor/ceiling operations.

For exp(-t), t>=0, scale t/2^s into [0,1]. The positive Taylor series for
exp(t/2^s), through order N, has a geometric-tail bound with ratio at most
1/(N+2). Take positive reciprocal bounds and square s times. This avoids
any assumed accuracy of platform exp/log. Extremely small exponentials may
have lower bound zero; the softmax denominator still has lower bound at
least one because the maximum logit is included exactly.

For each row, use exact maximum-logit subtraction to evaluate the upper
bound on log(sum exp(z))-z_y. Evaluate Pi log(Pi) with signed interval
arithmetic and 0 log(0)=0. An upper primal P_upper and a lower dual D_lower
then imply a rigorous gap upper P_upper-D_lower. An upper gap above the
fixed target is an inconclusive certificate, not permission to keep
training or to alter the target after seeing the result.

## Planned actual scope

Use the three existing seeds and the four predeclared native arms
price_fixed_resting, phase_fixed_resting, gru and transformer. Take only the
v2 primary CE head, whose lambda was fixed by the prior v1 validation
selection. These 12 heads are selected by architecture names, not by any
new gap or test result. Read their original 1,845 training rows and labels
and the existing serialized parameters. No validation or test array is
needed by the certificate. A fresh source/plan identity and finite CPU work
budget must be sealed before this qualification opens those arrays.

The target will be fixed in the prospective plan. The proof applies to the
declared finite-feature objective only. It does not convert the already
inspected public test set into a blind holdout or establish that an affine
head is sufficient for the original market or physical state process.
