# Offline grouped readout check

This module returns a single candidate update and checks supplied binary32 scorer outputs. It has no model loader, network dependency, release action or dataset. A caller must keep the parent on any exception, absent group, unsuccessful numerical check or failed external condition. A passed result says nothing about unobserved rows.

## Inputs and sequence

1. Freeze feature rows, label order, parent readout, native logits and the complete mapping of rows to groups. A group ID is a zero-based integer and every ID less than the declared count must appear.
2. Call `propose(features, scores, labels, groups, count)`. Supply finite floating point matrices with shape (rows, features) and (rows, classes). Labels are integer indices in class order. The result is an additive binary64 update with shape (features + 1, classes). The final row is the bias.
3. Apply the update exactly once to the parent, round to binary32 and reload using the same scorer. Supply the actual before and after binary32 logits and both decoded binary32 weight matrices to `certify`. The caller is responsible for model identity, matching rows, unchanged feature extraction and checking the output of the real scorer. Passing arbitrary arrays cannot establish provenance.
4. Retain the parent unless all checks pass. This module does not decide activation, require an exception to be recoverable, or define a population-level quality threshold.

## Mathematical scope

With augmented design X, residuals R and group gradients G, the grouped loss difference is at most the inner product of the residual with the actual score displacement plus one quarter of its squared Euclidean norm. The softmax cross-entropy Hessian along a displacement is the variance of the displacement under the intermediate softmax probabilities. It is at most a quarter of the squared range, hence at most half the squared Euclidean norm. Integrating the second derivative gives the stated bound.

Whiten the gradients with a Cholesky factor of I + XᵀX / 2. Normalize each flattened whitened gradient to form a row of C. From the negative sum v of the unnormalized gradients, project onto equalities with targets equal to the smaller of each current projection and the negative norm of that gradient. For full row rank this gives strict descent slopes in exact arithmetic. Rank failure means the sufficient construction was unavailable, even if another direction could exist. The step is the smaller of the penalized global quadratic minimizer and half the first positive root of every grouped bound.

Strict nominal inequalities can fail after a weight cast or during native evaluation. The final check uses actual score displacements. Decimal input conversion is exact for binary32. Subtraction uses 210 decimal digits, enough for finite binary32 differences. Positive exponential terms and logarithms are evaluated with correctly rounded Decimal operations at precision 60 and widened by adjacent representable values. Sums, products and divisions use outward rounding, including sign-aware multiplication by score changes. The reported upper bounds are strings so no binary64 conversion is required for decisions. Equalities, unresolved signs and zero penalty all fail the strict check. This is a numerical certificate on the supplied rows, conditional on the Python Decimal implementation.

Use Python 3.11 or later with NumPy. Run the synthetic tests in this directory with `python3 -BO -m unittest test_group_readout`. The module also supports package-relative tests.
