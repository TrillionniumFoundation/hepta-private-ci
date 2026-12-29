# Fixed saved-point dual residual certificate

This is a four-case extension of the successful P160 saved-control enclosure. It does not evaluate the objective, an implicit root, a new optimizer, a model or the original bounds function. The complete original candidate and successful parent RESULT are immutable inputs.

Let C={q>=0:Aq<=1}, with four rows A_j q=sum_i x_i+sum_i y_ji. The parent's fixed-objective proof gives -Hessian_q V>=2*mu_F*I and a positive certified lower endpoint mu. For the exact feasible saved q and the same-objective maximizer q*, write d=q*-q. Strong antimonotonicity and the constrained first-order condition at q* imply

    2*mu*||d||^2 <= g(q) dot d.

For any nonnegative lambda and nu, n=A^T lambda-nu, r=g(q)-n and epsilon=lambda dot(1-Aq)+nu dot q, feasibility gives epsilon>=0 and

    n dot d <= epsilon,
    2*mu*||d||^2 <= ||r||*||d||+epsilon.

Consequently, any R>=||r|| and outward epsilon interval give the distance upper bound

    (R+sqrt(R^2+8*mu*epsilon))/(4*mu).

The implementation evaluates this expression with the parent's positive mu lower endpoint, a point at the new R upper endpoint, and outward P160 arithmetic. It takes the smaller of its upper endpoint and the parent's already valid sqrt(Gamma/(2*mu_F)) upper endpoint. It then multiplies by the parent's L upper endpoint, adds the original saved-z numerical error upper endpoint, and also intersects with the parent's original saved-z envelope error upper endpoint. Each retained upper bound was independently valid, so taking their minimum is valid. No strictly smaller result is required for success.

## Frozen multiplier choice

The saved F64 gradient is only a selector, not a premise that it equals g(q). All its words are decoded as exact dyadics.

For late row j, select coordinates with exact saved y_ji>0. Take their exact dyadic sum divided by their count, floor the mean onto the P160 grid, and clip this integer below at zero. This is lambda_j. An empty selected set gives lambda_j=0. A mean with a factor-three denominator is handled by exact integer floor, not a floating average.

Construct n0=A^T lambda exactly: each early coordinate equals sum_j lambda_j and each late coordinate in row j equals lambda_j. Only at exact q_k=0 choose nu_k=max(0,n0_k-saved_g_k); elsewhere set nu_k=0. This difference is retained as an exact dyadic, even if its denominator is finer than P160. Recompute n=n0-nu exactly; Interval.ratio then encloses n outward on P160 for the residual calculation. There is no truncation of the normal vector disguised as an exact equality.

Original q must be exactly P160-representable as it was for the parent. Every coordinate and all four budget slacks are checked with integers. Negative slack rejects; no infeasible q is clipped or projected. Both lambda and slack are P160 integers, so their products have the common denominator 2^320. All nu*q terms are exactly zero by the selected support and are explicitly checked. The exact epsilon numerator, scale 320, each branch product and its outward P160 enclosure are retained.

For each true control-gradient interval [l_k,u_k] from the parent, subtract an outward enclosure of the exact n_k. Let m_k be the largest absolute endpoint. The inherited integer interval arithmetic encloses sqrt(sum_k m_k^2); its upper endpoint is R. This is a bound for the full 20-dimensional residual, including all early/late coupling.

## Scope and failure

The same parent law, fees, clock, target, q, mu and L are required by exact input identities and duplicate-field checks. Parent control_gradient and numerical-z error come from the original real enclosure; they are not regenerated from the saved point gradient. The parent's positive curvature normalization is explicitly checked.

The certificate is about the fixed empirical/model objective. It does not establish encoder/Jacobian accuracy, new policy gain, population accuracy or training improvement. A proof in which epsilon is omitted, q is infeasible, mu is not a valid positive lower bound, or the gradient belongs to another objective is not admitted.

Every completed algebra stage is attached to its case before later stages. Any case failure remains a failed case; remaining fixed cases may run within the same predeclared deadline. Source/input/I/O failure stops dependent work. The original successful parent and all four candidates are retained unchanged; no prior failed or successful scientific entry is replayed.
