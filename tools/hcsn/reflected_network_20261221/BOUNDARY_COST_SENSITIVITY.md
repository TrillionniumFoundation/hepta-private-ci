# Fixed-wall boundary/cost inversion and nondegeneracy

The proposed fixed-H argument is valid. It gives a strict derivative sign
and a locally unique inverse for the compatible stationary threshold.
This document concerns the continuous stationary model verified in
[STATIONARY_VERIFICATION.md](STATIONARY_VERIFICATION.md).
It does not change the fixed-L native fields, controller, numerical results
or previously frozen proofs. No numerical experiment is used below.

## 1. The family being differentiated

Fix H, R_reset<H, mu, D>0, r>0, Q>0 and tau>0. Let b<R_reset vary and set
L(b)=H-b. For each b define the exact stationary candidate

\[
V_b(x)=I_H(b)+C(x-b;L(b))\quad(b<x\le H),
\]

\[
I_H(b)=\frac{Qb+D C_{yy}(0;L(b))}{r},\qquad
K_H(b)=\delta V_b(R_{\rm reset})-I_H(b),\quad
\delta=e^{-r\tau}.
\tag{1}
\]

Below b the extension is V_b(x)=I_H(b). Restrict to compatible positive
costs when applying the stationary optimal-control theorem. The analytic
derivative identities themselves hold on b<R_reset without that sign
restriction.

The two-exponential field formulas are smooth in L>0, with nonvanishing
denominators. Thus V_b(x) is differentiable in b on the common active
domain b<x<=H; all continuation boundary traces used below are smooth.
The partial derivative always holds the physical coordinate x and the
upper wall H fixed. It is not a derivative at fixed moving coordinate y.

Let h_b(x) be the discounted hitting transform for the diffusion reflected
at H and stopped at b:

\[
(r-\mathcal L)h_b=0,\quad h_b(b)=1,\quad h_b'(H)=0,\qquad
\mathcal L=\mu\partial_x+D\partial_{xx}.
\tag{2}
\]

Here primes on h_b denote spatial x derivatives. For b<x<=H,
0<h_b(x)<1, and h_b'(b)<0.

## 2. Shape derivative of the continuation value

Define W_b(x)=partial_b V_b(x), holding x,H fixed. Since the physical
generator and the running payoff Qx do not depend on b,

\[
(r-\mathcal L)W_b=0,\qquad W_b'(H)=0.
\tag{3}
\]

Differentiate smooth pasting V_b'(b)=0 along the moving lower endpoint:

\[
W_b'(b)+V_b''(b+)=0.
\tag{4}
\]

Solutions of the homogeneous second-order equation satisfying the one
Neumann condition at H form a one-dimensional space. The normalized
positive solution is h_b, so

\[
W_b(x)=a_H(b)h_b(x),\qquad
a_H(b)=-\frac{V_b''(b+)}{h_b'(b)}>0.
\tag{5}
\]

The numerator is strictly positive: q=C_y is positive inside the
interval, q(0)=0, and (r-L)q=Q>0. If q'(0) were zero, its ODE would give
q''(0)=-Q/D<0, contradicting positivity just above zero. The denominator
is strictly negative by (2), or by the explicit expression below.

The derivative of the value at the moving endpoint includes the spatial
chain rule:

\[
I_H'(b)=\frac d{db}V_b(b)=W_b(b)+V_b'(b)=a_H(b).
\tag{6}
\]

This is not generally Q/r. The latter is the partial derivative of I
when L, rather than H, is held fixed.

For an explicit computation, put

\[
k_\pm=\frac{-\mu\pm\sqrt{\mu^2+4Dr}}{2D},\quad
z=e^{(k_--k_+)L},\quad
A_+=\frac{1-e^{k_-L}}{e^{k_+L}-e^{k_-L}},\quad A_-=1-A_+.
\]

Then

\[
h_b'(b)=\frac{k_+k_-(1-z)}{k_+-k_-z}<0,\qquad
V_b''(b+)=-\frac Qr(A_+k_++A_-k_-)>0.
\tag{7}
\]

Equations (5) and (7) determine a_H from the existing closed forms.
An equivalent cross-check obtained directly from (1) is

\[
a_H(b)=\frac Qr-\frac Dr\,\partial_L C_{yy}(0;L(b)).
\tag{8}
\]

## 3. Strict cost derivative and implicit inverse

The reset point is fixed and lies in the continuation region for every
b under consideration. Differentiating (1), and using (5)-(6), gives

\[
K_H'(b)=\delta W_b(R_{\rm reset})-I_H'(b)
       =a_H(b)[\delta h_b(R_{\rm reset})-1]<0.
\tag{9}
\]

In particular,

\[
-K_H'(b)=a_H(b)[1-\delta h_b(R_{\rm reset})]>0.
\]

No unproved monotonicity of the cost's complicated closed-form expression
is needed. The sign follows from positive curvature at the lower boundary,
the reflected hitting transform, and the discounted reset rule.

Let J=[b_-,b_+] be a compact interval with b_+<R_reset<H and fixed physical
constants as above. Restrict J further to K_H>0 if all of it is to carry
the verified positive-cost control interpretation.
Continuity and positivity give finite constants

\[
0<a_{\min}=\min_J a_H\le\max_J a_H=a_{\max}<\infty,
\]

\[
0<h_{\min}=\min_J h_b(R_{\rm reset})
\le\max_J h_b(R_{\rm reset})=h_{\max}<1.
\]

They can be bounded from the explicit one-dimensional functions in (7).
On J,

\[
a_{\min}(1-\delta h_{\max})
\le -K_H'(b)
\le a_{\max}(1-\delta h_{\min}).
\tag{10}
\]

Therefore every cost in [K_H(b_+),K_H(b_-)] has exactly one compatible
boundary in J. The inverse is smooth on the interior of that image, and

\[
\boxed{\frac{db}{dK}
=-\frac1{a_H(b)[1-\delta h_b(R_{\rm reset})]}}.
\tag{11}
\]

Its magnitude is bounded between the reciprocals of the upper and lower
bounds in (10). In particular, a simpler sufficient upper bound is
1/[a_min(1-delta)]. This is a compact-interval bound with explicitly
identified physical and interval dependence. It is not a claimed
universal conditioning bound over all parameter domains.
Costs outside that image are not asserted to have a boundary in J.

## 4. An independent interpretation through discounted interventions

For a fixed physical initial point x>b, the inverse-family value derivative
follows from (5) and (11):

\[
\frac{\partial}{\partial K}V_{b(K)}(x)
=-\frac{h_b(x)}{1-\delta h_b(R_{\rm reset})}.
\tag{12}
\]

If x<b, replace h_b(x) in this expression by one, because the initial
intervention is immediate. The first derivatives match at x=b through
h_b(b)=1 and smooth pasting. No assertion of a globally C2 dependence
at a change of stopping/continuation status is needed.

This derivative has a direct probabilistic check. Under the optimal
barrier policy, the first intervention has expected discount h_b(x)
(or one below the barrier). Each later hit-to-hit cycle consists of
the delay tau followed by a new reflected first passage from R_reset.
The strong Markov property gives mean discount delta h_b(R_reset) for
that cycle. Summing the convergent geometric series yields

\[
E_x\sum_n e^{-rS_n}
=\frac{h_b(x)}{1-\delta h_b(R_{\rm reset})},
\tag{13}
\]

with the same extension below b. Thus the value's derivative with respect
to its per-intervention cost is minus the expected discounted number of
interventions. This independently checks the denominator and sign in
(11)-(12). It is a stationary control sensitivity, not a classification
loss gradient.

## 5. Relationship to the fixed-L network

The fixed-L identity

\[
\left.\partial_bK\right|_L
=-(1-\delta)Q/r-\delta C_y(R_{\rm reset}-b;L)
\]

is a different derivative. Along fixed H, L'= -1, so
K_H'=partial_b K|_L-partial_L K|_b. Equation (9) is a simpler
nondegeneracy formula for that total derivative and is consistent with
the chain rule in STATIONARY_VERIFICATION.md.

The current native network keeps L and its grid fixed. Its Call
normalization C(L) is consequently independent of the 166 trainable
coordinates. In this fixed-H family, L varies with b, so that
normalization, other fields and any moving grid geometry acquire
additional derivatives. Equation (11) cannot be inserted into the
current native reverse pass while dropping those dependencies.

The result establishes an inverse for compatible stationary costs.
It does not establish an inverse for arbitrary neural feature targets,
global optimality of a learned b(t), an infinite-horizon coupled-network
gradient bound, or a training-speed advantage.
