# Complete fixed-feature functional-KL floor solver

Independent of the old V2 solver. The reviewed KL/geometry kernel is copied
byte for byte from commit f005657b51821177b5d5166e597d6151e524c0c2,
SHA256 a71528bf5bf5df1b42f5ed48f871f70c73996b367fce93a032ae928e6c546d01.
No actual model or previous observation arrays enter this synthetic protocol.

## Objective and baseline

\[
F_\kappa(U)=\tfrac12\operatorname{tr}(U^\top Q U)+\kappa K(U),\qquad
PU=0,\quad L(U)\le\alpha=-\log\rho .
\]

U has d by q entries. L sums complete-vocabulary target NLL over supplied fixed
true prefixes; K averages complete-vocabulary forward KL on calibration rows.
Kappa is fixed and nonnegative, Q is SPD, and every target token belongs to the
proper writable subset S. On a nonempty feasible set the coercive strongly
convex objective has a unique minimizer. This is uniqueness under a criterion,
not identification of original model weights. Finite optimal multipliers
require an appropriate constraint qualification, such as relative Slater.

The same calibration logits define parent probabilities and parent
log-partition. A fixed-feature F64 baseline defines a proxy distinct from actual
F32 forward KL. The solver does not use calibration labels.

## Complete vocabulary compression and joint geometry

Frozen columns contribute their complete logsumexp, without renormalizing S.
\[
K(U)=m^{-1}\sum_i[\log Z_i(U)-\log Z_i(0)-p_{i,S}^{0\top}(RU)_i].
\]
The original-coordinate evaluator independently constructs the full candidate
vocabulary and calculates sum p0*(log p0-log pU). Signed F64 cancellation
residuals are retained; no KL clipping occurs.

For Q=LL^T let N span null(P L^(-T)), J span the rows of [H;R] L^(-T) N,
and B=L^(-T) N J. Then P B=0 and B^T Q B=I. Set U=B W, A=HB, C=RB.
Deleting any nonzero component outside this JOINT rowspace preserves HU/RU
and strictly reduces energy. Its rank is at most min(d-rank(P), T+m).
Every kappa, including zero, uses this joint construction.

The fixed-lambda inner objective excludes only the constant -lambda*alpha:
\[
f_\lambda(W)=\|W\|_F^2/2+\kappa K(BW)+\lambda L(BW).
\]
Its complete Hessian action is
\[
D+\frac{\kappa}{m}C^\top
[p^{cal}_S\odot(CD)-p^{cal}_S\sum_S p^{cal}_S\odot(CD)]
+\lambda A^\top
[p^{path}_S\odot(AD)-p^{path}_S\sum_S p^{path}_S\odot(AD)] .
\]
The complete diagonal is
\[
1+\frac{\kappa}{m}(C\odot C)^\top[p^{cal}_S\odot(1-p^{cal}_S)]
+\lambda(A\odot A)^\top[p^{path}_S\odot(1-p^{path}_S)] .
\]
Both KL and path terms enter the HVP and Jacobi preconditioner. Probabilities
come directly from complete partitions, never gradient-plus-onehot recovery.
The Hessian lies between I and
[1+kappa*||C||^2/(2m)+lambda*||A||^2/2] I.

Bounded L-BFGS is followed by generic Newton/PCG. PCG uses its recursive
residual only as a stopping hint, then recomputes the true unpreconditioned
residual and verifies descent of squared gradient norm. Residual-merit
backtracking never installs an unaccepted trial. Every stop remains in trace.

## Original-coordinate dual lower diagnostic

At a candidate let g=QU+kappa*grad K+lambda*grad L. For
P L^(-T)=A_p Sigma V_p^T, the registered numerical-rank recovery is
\[
\Xi=-A_{p,r}\Sigma_r^{-1}V_{p,r}^{\top}L^{-1}g .
\]
The code then recomputes r_d=g+P^T Xi in original coordinates. This minimizes
the Q-inverse residual for that numerical rank. The lower-bound identity itself
holds for any Xi, so it does not assume multiplier recovery is exact:
\[
F_\kappa(U)+\lambda(L(U)-\alpha)+\langle\Xi,PU\rangle
-\tfrac12\|L^{-1}r_d\|_F^2\le F_\kappa^* .
\]
The equality term is retained even when P U is small. Each inner endpoint is
independently evaluated in original coordinates and can improve best lower.
Zero is another mathematical bound because energy and KL are nonnegative.
F64 values and the negative-gap allowance are diagnostics, not interval
certificates. Numerical rank is also explicitly a F64 diagnostic.

## Outer search and acceptance

The unconstrained lambda=0 optimum is zero. If its original strict floor passes,
it returns without optimization. Otherwise lambda doubles to a fixed cap and
then bisects, warming from the feasible-side point. Numerical inner loss signs
are not certified derivative intervals; final acceptance does not rely on
bracketing alone.

Eligible candidates are compared only by the registered F_kappa objective
after original primal gates. No quality metric or observation label selects
them. Final gates require:

- Original full NLL <= -log(rho) AND exp(-NLL) >= rho, with no buffer.
- Raw max(abs(P U)) within the frozen protection tolerance.
- Q-energy, H/R lift, full/grouped loss and KL, and complete chain-gradient
  consistency.
- Q-inverse stationarity and original NLL complementarity tolerances.
- Objective minus best original-coordinate lower within the frozen gap range.

The report includes lambda for the original NLL constraint, Xi, complete
objective components, residuals, complementarity, best lower, gap, counts and
every inner history. Rejection returns None. Finite terminal arrays remain in
the audit report when retain_candidate=True; this never permits installation.
Failure of a bounded search does not prove infeasibility.

## Fixed synthetic plan

Ten groups are registered before execution. A full seven-token vocabulary and
non-diagonal Q check the complete gradient, HVP, Jacobi diagonal and spectral
bounds using independently assembled full covariances and finite differences.
A nonzero joint-null direction has a separate analytic fourth-coordinate
minimum; projection preserves H/R outputs and obeys Q-Pythagorean energy.

Four binary analytic toys use kappa=[0,.1,1,10]. With u1=logit(rho), u2 is the
unique scalar root of u2+(kappa/2)tanh((u1+u2)/2)=0. Compare update, objective,
original NLL multiplier, lower value and Pareto ordering. A protected
non-diagonal three-dimensional toy additionally checks analytic Xi. A symmetric
two-token toy verifies summed path NLL and mean-KL scaling.

One group preserves zero-update, zero-space, hard-evaluation-budget and
bounded-unreachable-target results. One group records nine invalid-input
controls including ambiguous rank. Thus 2 geometry/derivative + 4 binary +
1 protected + 1 path + 1 failure + 1 invalid group = 10.

Every group is saved before the next starts. Individual failure does not
suppress remaining checks. The wrapper keeps stdout, stderr, partial results,
source checks and terminal receipt. No actual quality, distributed execution,
HIA or full-network identification claim follows. Later real-data work requires
a separate protocol reporting every fixed kappa, including failures.
