# A bounded installed-library fallback for the unchanged sphere-constrained projection

Status: pure derivation, no solver/source invocation, no Actor, no DP, no new candidate. It does not modify frozen2288 protocol10fffd5aef7aac92f769c30a80a1c8a18ddb9bfa598eadaa6fa1599fbab546ee. Consider only after its necessary-outer result and a separate reviewed protocol.

This is standard dual coordinate maximization of a convex projection problem, not a newly invented optimization method. The attraction is that it retains the original objective and sphere explicitly without relying on the failed private HiGHS QP interface or installing a package.

Problem:
min_q 1/2 ||q-p||^2 subject to A q >= b, ||q-r||^2 <= t^2.
Here q has147 coordinates, p=BP4_Q, r=R_Q, and fixed inward t accounts for the original full196 R4 budget and fixedB. A,b must be the separately frozen sufficient deployment inner constraints, not the current necessaryouter constraints.

Lagrangian uses lambda>=0 for b-Aq and mu/2>=0 for the ball. Let z=A^T lambda and v=p-r. Minimizing over q gives
q(lambda,mu)=(p+z+mu*r)/(1+mu).
For any finite nonnegative dual variables, an exact rational lower bound is
D=lambda^T(b-Ap)+(mu/2)(||v||^2-t^2)-||z-mu*v||^2/[2(1+mu)].
No solver success or convergence claim is needed for this lower bound.

With mu fixed, one nonzero row a_i has an exact unconstrained coordinate maximizer:
lambda_i_new=max(0,lambda_i+(1+mu)*(b_i-a_i*q)/||a_i||^2).
Then z_new=z+(lambda_i_new-lambda_i)*a_i and q_new=q+(lambda_i_new-lambda_i)*a_i/(1+mu).
For an editable row, ||a_i||>0 because the hidden bias is1. Fixed/fixed rows stay outside this optimizer and retain exact strict/weak first-legal checks.

With all lambda fixed and t>0, the exact maximizing ball multiplier is
mu_new=max(0,||p+z-r||/t-1).
This follows from partial D/partial mu=(||q-r||^2-t^2)/2 and q-r=(p+z-r)/(1+mu).
It enforces the primal ball at the mu update, though subsequent row updates may leave the ball again. An endpoint must independently verify BOTH all affine constraints and the ball.

A deterministic scheme can freeze lambda=0,mu=0, a fixed lexicographic row order, one mu update after each full row sweep, a fixed sweep/CPU/wall budget, and exactly one final endpoint. No stopping rule may change the target/margin, restart, or select a favorable intermediate endpoint. It is one iterative planning procedure; all coordinate updates, dot operations, and sweeps must be counted, not labelled zero optimizer cost.

In exact arithmetic each coordinate update increases or preserves D. This is not a claim of finite convergence, guaranteed feasibility under a budget, or numerical monotonicity in binary64. Degenerate constraints can converge slowly. Nonfinite state fails closed. Actual finite storedF32 must pass exact radius/margins and the separately frozen original Actor closure gate. An exactly feasible continuous endpoint U gives an objective gap U-D>=0 and ||q-q*||^2<=2(U-D); an endpoint that only passes stored behavioral gates cannot be used as the continuous-inner upper bound.

For a numerical implementation, rational postvalidation can clip only dual negatives to0 using a predeclared extraction rule; any such dual values still yield a valid lower bound. It must not repair primal weights after looking at results. Original targets, radius, semantic margins and cast/accumulation envelopes stay unchanged. This fallback does not help a label system already proven infeasible by the necessaryouter certificate.


## Generic boundary cases (root static-review clarification; still0 execution)
If a compiled affine row has ||a_i||^2=0, never use the coordinate division. Its condition is the constant 0>=b_i: remove it only if it is satisfied, otherwise the frozen inner problem is infeasible by this explicit constant witness. Current editable head rows contain bias1, but the generic primitive must enforce this guard.
If t=0, the ball is the singleton q=r. Check all frozen affine rows at r, and if feasible its objective is exactly1/2||r-p||^2; do not use the mu norm/t formula.
A finite fixed sweep budget provides only a final candidate plus independently valid dual lower bound. Optimality or feasibility does not follow from termination, coordinate convergence intuition, or the number of sweeps. The current2288 necessary LP remains unchanged and takes precedence.
