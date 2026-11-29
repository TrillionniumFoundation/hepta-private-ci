# Conservative Q147 constraint compiler: mathematical core

This stage implements a new supervised weight-edit program and its bounded
numerical solver. Real checkpoints have not been dispatched. The earlier
rank-one protocol and results are not changed. A separate source-bound driver
must assemble actual inputs and independently verify every final head.

For fixed hidden features and Belief, each score comparison is affine in
147 Q coordinates. Protect the incumbent winner against every negative
incumbent-policy-advantage action on every full generation-graph node.
Force one positive-advantage action, and preserve a fixed positive
incumbent path to it. This is a sufficient constraint set, not all safe policies.

For nonnegative stored DAG edge weights, candidate occupancy of that target
is at least the product along the preserved path. Exact performance difference
therefore gives target-world improvement at least path_weight * advantage.
The 32-world mean lower bound is this quantity divided by 32. Fees are already
inside the old-policy one-step values. Branch probabilities are not renormalized.

Cyclic dual-coordinate updates minimize norm numerically. Any nonnegative
dual vector supplies the independent exact dyadic lower bound
b^T lambda - ||C^T lambda||^2/2. A bound greater than ||parent_Q||^2/8
excludes only the recorded affine constraint set within the original radius.
Nonconvergence or failed policy checks remain failures/unknown, not a general
joint-196 impossibility theorem.

The affine proposal uses stored parent score constants; floating-point head
evaluation is not certified by a QP residual. Actual serialized-head argmax,
path preservation, exact radius and full-DAG certificates remain mandatory.
No model loss-gradient or backpropagation is used; task supervision and
numerical convex optimization are used. This is not an RPI code reproduction.
