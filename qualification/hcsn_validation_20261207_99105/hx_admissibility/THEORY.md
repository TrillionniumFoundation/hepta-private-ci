# Admissible He–Xiong parameters for a trainable analytic cell

## Finding and scope

The archived `RolloverCell` checks finite parameters, their elementary ranges,
and a positive stationary boundary. Those checks do not ensure that the
smooth-fit expression is a nonnegative equity value. This matters when a neural
controller or direct parameter edit moves beyond the calibrated parameter set.
The original Table I parameters pass the stronger test below. This finding is
not evidence that an existing fitted checkpoint uses invalid parameters.

Source: He and Xiong, *Rollover Risk and Credit Risk*, Journal of Finance 67(2),
391–430 (2012), equations (5), (8), (11), (12) and Appendix A7;
<https://www.princeton.edu/~wxiong/papers/rollover.pdf>.
The existing implementation and prior derivations are preserved. The new work
here is the counterexample, the verified sufficient parameter domain, the
versioned wrapper, and the constrained local editing step.

## 1. A necessary condition missed by elementary parameter checks

Write `x=log(V/B)`, `D=sigma^2/2`, and `mu=r-delta-D`. For a candidate boundary B,
let `g_B(x)=delta B exp(x)-(1-tax)C+d_B(x,m)-P/m` be the equity cash flow.
The candidate solves

\[
D E''+\mu E'-rE+g_B=0,\qquad E(0)=E'(0)=0.
\]

Consequently

\[
E''(0+)=-g_B(0)/D,\qquad
g_B(0)=(\delta+\alpha/m)B-(1-\pi)C-P/m.
\]

If `g_B(0)>0`, Taylor's theorem gives
`E(x)=-g_B(0)x^2/(2D)+o(x^2)<0` for sufficiently small positive x.
The immediate-stop action has value zero, so this candidate fails the equity
obstacle condition. A stationary smooth-fit root alone is insufficient.

A simple accepted-by-legacy witness is

\[
(r,\delta,\sigma,\ell,m,\pi,\alpha,C,P)
=(.05,.05,.1,.2,.1,.25,.4,1,40).
\]

The old constructor returns `B=105.4243828726`, `g_B(0)=26.21875063394` and
`E(.001)=-.002589860181`. Independent integration of the killed Green kernel
also returns negative equity. Its recovery payoff exceeds principal, which
also falls outside the usual interpretation of liquidation recovery as a
fraction of the debt owed. These are distinct observations: the positive
boundary cash flow proves mathematical failure of the stopping value; a
recovery/principal ordering is an economic modeling restriction.

## 2. A conservative sufficient domain

Assume the original nondegenerate range `r,delta,sigma,m,P>0`, `C>=0`,
`ell>=0`, `0<=alpha,tax<=1`, and a finite positive B. Set

\[
q=r+\ell,\quad R=\alpha B/m,\quad p=P/m,\quad c=C/m.
\]

An explicit sufficient condition is

\[
\boxed{R\le \min(p,c/q)}. \tag{1}
\]

This is sufficient, not necessary. A parameter set outside (1) that does not
fail the local condition is classified as **outside the proved domain**, not
declared invalid. The wrapper does not silently clamp a negative value.

**Monotone debt.** Couple two log-margin processes with the same Brownian path.
The process starting higher hits zero later. As a function of a hit time t<m,
the discounted bond payoff including coupons is

\[
h(t)=c/q+(R-c/q)e^{-qt},\qquad h'(t)=(c-qR)e^{-qt}\ge0.
\]

At maturity the payoff has a nonnegative jump `exp(-qm)(p-R)`. Thus debt
value is nondecreasing in the initial margin. Since delta and B are positive,
`g_B(x)` is strictly increasing and tends to infinity.

**Positive equity.** Let

\[
\eta={\sqrt{\mu^2+4Dr}-\mu\over2D}>1,
\qquad \gamma={\sqrt{\mu^2+4Dr}+\mu\over2D}>0.
\]

The killed resolvent and smooth pasting give
`integral_0^infinity exp(-eta y)g_B(y)dy=0`. Strict monotonicity forces one
cash-flow sign change and `g_B(0)<0`. Therefore

\[
H(x)=\int_x^\infty e^{-\eta y}g_B(y)dy>0\quad(x>0).
\]

Factor the differential operator as `D(partial_x-eta)(partial_x+gamma)`.
For the admissible growth solution,

\[
E'(x)+\gamma E(x)={e^{\eta x}\over D}H(x)>0,
\quad
E(x)={e^{-\gamma x}\over D}
\int_0^x e^{(\gamma+\eta)s}H(s)ds>0.
\]

Extend E by zero below the boundary. The inherited implementation uses the
constant boundary recovery `d_B(x)=alpha B/m` at x<=0. Its cash flow still
satisfies `g_B(x)<=g_B(0)<0` there. The original economic immediate-liquidation
extension `d_B(x)=alpha B exp(x)/m` has the same inequality; both extensions
agree at zero and leave all strictly positive-margin values and continuous
first hits unchanged. These facts
verify the obstacle equation
`max{D E''+mu E'-rE+g_B,-E}=0`, with smooth fit removing the boundary
local-time term. Since `delta>0`, the exponentially growing component has
`E[exp(-rt)exp(X_t)]=exp(x-delta t)`; localization and discount give the
usual transversality condition. Optional stopping then verifies the threshold
as an optimal response to either specified extension of the debt price curve.
For the original economic interpretation of starting already inside the
stopping region, the state-dependent immediate-liquidation extension is needed;
the wrapper preserves the legacy constant extension and does not claim that
all-state economic interpretation. This does not establish optimality after
adding arbitrary neural forces, changing the reset action, or replacing the
specified cash-flow objective with task loss.

## 3. A feasible direct editing subproblem

With kinetics, maturity, tax, recovery and liquidity fixed, the previously
derived boundary is linear: `B=a_C C+a_P P`. Thus (1), with an interior guard
epsilon, becomes two linear inequalities:

\[
\alpha(a_C C+a_P P)\le(1-\epsilon)P,
\quad q\alpha(a_C C+a_P P)\le(1-\epsilon)C.
\]

Add positive floors on C, P and B. The proposed `(C,P)` edit can be projected
onto this convex polyhedron by minimizing a declared positive diagonal metric
distance. In two dimensions, enumerating zero, one and two independent active
constraints gives the global minimizer in exact arithmetic. The FP64
implementation reports KKT stationarity and re-runs the admissibility wrapper
before returning the edit; it does not enforce a separate stationarity cutoff.
The independent objective and derivative comparisons below qualify the tested
parameter range, not exact arithmetic optimality for every possible FP64 input.
Every candidate is additionally reconstructed and its two relative recovery
slacks are checked against the requested guard, allowing only `64*eps64`
absolute error in the dimensionless guards. Thus an absolute linear-algebra
tolerance cannot consume a small-scale relative guard.
If the fixed kinetic parameters yield no resolved feasible set, it fails and
the prior parameters should be retained.

Within one active set A, the Jacobian with respect to the proposed edit is

\[
J=I-M^{-1}A^T(AM^{-1}A^T)^{-1}A.
\]

The projection has kinks at active-set changes. Ordinary differentiation is
valid within an active set; generalized derivatives or constrained optimization
are appropriate at a switch. This gives a local gradient-free feasible edit,
not a solution to network-wide credit assignment or an assurance of lower
task loss. If kinetics themselves are edited, recompute the coefficients and
constraints, qualify the new cell, then evaluate task loss and retained behavior.

## 4. Reproduction and observed results

Run `python qualification/hcsn_validation_20261207_99105/hx_admissibility/validate.py`.
`RESULTS.json` retains the exact reference SHA-256, software versions, seeds,
parameters, numerical results and all projection candidates.

- The paper baseline is admitted. Analytic equity agrees with independent
  Green integration within `4.06e-13` over seven margins; margin derivatives
  pass centered finite-difference regression.
- The counterexample is rejected and its negative equity is independently
  reproduced.
- In a fixed synthetic stress scan of 1,000 parameter tuples, the legacy
  constructor rejects 76; the new necessary condition rejects 45 additional
  accepted tuples; 498 satisfy the sufficient domain and 381 remain unqualified.
  The scan is a numerical stress distribution, not a model of how real training
  samples its parameters. The 498 admitted tuples have positive grid equity
  and nondecreasing debt up to floating-point error.
- Fifty constrained edits agree with independent SLSQP objective evaluations
  to `1.71e-15` scaled discrepancy. Active-set Jacobians agree with finite
  differences within `1.43e-10`.

This closes the unguarded stationary-root issue for consumers of the new
wrapper and its proved domain. The frozen legacy file remains unchanged, and
existing production call sites have not been migrated by this research patch.

### Independent cross review and correction

Cross review found that the first projection version's absolute feasibility
tolerance could accept a small-scale proposed edit as a no-op even when it
missed the promised interior guard. At the default kinetic parameters and
target `(C,P)=(.00010240420916150671,.0017)`, a requested guard of `1e-6`
returned a coupon guard of only `1.0275e-8`. The candidate still satisfied the
value-positivity sufficient domain; this was a projection guard contract failure.
`CROSS_REVIEW_BEFORE_FIX.json` retains the failing source identity and output.
The correction filters every candidate using actual relative slacks before
selection and recomputes active intersections without subtracting two large
numbers. The regression requires a nontrivial admissible projection and checks
the returned guard directly. Guards at or below `128*eps64` are refused as
unresolved. Positive floors allow the reported FP64 evaluation allowance based
on the magnitudes of the terms, capped at one millionth of the requested floor;
this separate allowance cannot consume the relative recovery guard.
Cross review also prompted the explicit distinction
between the inherited constant stopping-region debt extension and the original
state-dependent liquidation extension above.
