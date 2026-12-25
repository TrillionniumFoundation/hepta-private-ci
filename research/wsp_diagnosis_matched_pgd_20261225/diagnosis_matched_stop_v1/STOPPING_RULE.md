# A direct-answer-independent stopping bound

This is a retrospective mathematical and record audit. It does not rerun PGD,
recover unsaved iterates, choose a new candidate, or add model forwards.

Let the editable-domain increment D satisfy ||D||F <= R, and use the exact
fixed-feature objective J(D)=||H D^T-T||F^2/(2n), with zero increments in frozen
rows. Write G=H^T H/n, N=T^T H/n and g=DG-N restricted to the editable rows.
G is positive semidefinite because it comes from the original exact H values.

Convexity gives J(Y)>=J(D)+<g,Y-D>. Minimizing this affine lower bound over the
ball proves

\[
0\le J(D)-J_*\le \langle D,g\rangle+R\|g\|_F.
\]

For any positive lambda, the following rational expression is also valid:

\[
B_\lambda(D)=\frac{\lambda}{2}(R^2-\|D\|_F^2)
 +\frac{\|g+\lambda D\|_F^2}{2\lambda}.
\]

Expanding gives <D,g>+lambda R^2/2+||g||F^2/(2lambda). Its minimum over lambda>0
is the affine/Frank-Wolfe gap at lambda=||g||F/R. Equivalently, add the ball
constraint with multiplier lambda/2, and use G+lambda I >= lambda I to lower
bound the unconstrained quadratic Lagrangian minimum by its value at D minus
the squared stationarity residual divided by 2lambda. Weak duality then yields
J(D)-J* <= B_lambda(D). No optimal multiplier, direct solution, final target
answer, validation result or test label is needed.

A positive dyadic lambda obtained from a finite F64 estimate of ||g||F/R is
valid even if that estimate is rounded; positivity, not optimality, is the
requirement. Evaluate g, norm squares and B_lambda against the original exact
H/T and the current binary64 D using rational arithmetic. This gives a
reproducible upper bound without assuming that the rounded working gradient is
exact. The computational cost of this additional check must be counted.

R=0 is a singleton feasible set and has zero suboptimality. If g=0 and D is
feasible, convexity gives zero suboptimality. Out-of-range or nonpositive
floating lambda proposals are unsupported; they are not accepted as a bound.

The stopping rule is: at a cadence and epsilon fixed before a future run, stop
at the first feasible current candidate with B_lambda<=epsilon. A finite
maximum budget and final-candidate rule must also be frozen. No epsilon or
cadence is chosen by the present audit. The proof is about the continuous
editable-domain ball; a F32 serialized candidate needs its own effective-delta
and physical-cap checks. Small surrogate gap does not imply bitwise equality,
classification preservation, or independent-distribution quality.

## What the retained trajectory can establish

The existing run retained scalar loss/norm samples at powers of two and the
final D. It did not retain intermediate D, exact g, stationarity residual or an
online upper bound. Equal rounded losses at two sampled times do not prove
their parameters or their KKT residuals are equal. Therefore one cannot certify
the earliest accepted stop, saved update count, early-candidate F32 identity,
or a counterfactual speedup from these records.

The companion audit evaluates this bound on the six already saved final PGD
vectors and reports a scalar-trace inventory. Its calculations never read an
old direct candidate, its multiplier, its lower bound or its predictions.
Any comparison to the last recorded PGD loss is explicitly retrospective and
not a valid online stopping rule. The previous 1024-update budget and all
results remain unchanged.
