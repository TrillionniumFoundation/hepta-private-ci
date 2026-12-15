# Fixed-V boundary conditioning and v4 numerical design

## Local expansion

Let x=log(V/b(theta)), D=sigma^2/2, and let the smooth-fit equity satisfy

\[
D E_{xx}+\nu E_x-rE+f(x,\theta)=0,\qquad E(0)=E_x(0)=0.
\]

With
\[
f_0=(\delta+\alpha/m)b-(1-\pi)C-P/m,\qquad
A=-f_0/\sigma^2,
\]
the local expansion is E=A x^2+O(x^3). It also holds for an inadmissible
smooth-fit candidate with A<0; numerical code must preserve that sign.

Suppose a numerical boundary is b+Delta b and V is kept exact. Then
\[
\Delta x=-\log(1+\Delta b/b)
         =-\Delta b/b+O((\Delta b/b)^2).
\]
For A nonzero, including the boundary dependence of the source coefficient,
\[
\frac{\Delta E}{E}
=(2/x+O(1))\Delta x+(A_b/A+O(x))\Delta b
  +O((\Delta x/x)^2+(\Delta b)^2+|\Delta b\Delta x/x|),
\qquad
\Delta A=-\frac{\delta+\alpha/m}{\sigma^2}\Delta b.
\]
In particular its leading terms are 2 Delta x/x + Delta A/A. The displayed
remainder assumes a fixed nondegenerate parameter neighborhood.
Thus the leading relative boundary condition number of price is 2/|x|.
For x around 1e-14, an O(1e-15) relative error in b can yield tens of percent
relative price error, even while the absolute price error is very small.
The linear approximation requires |Delta b/b| << |x|. In the observed worst
v3 case that ratio is about .387, so the exact squared ratio, rather than only
its first-order term, explains the roughly .924 price error.

If the physical input is also perturbed, the leading coordinate error is
Delta x=Delta V/V-Delta b/b. This explains why nominal-decimal versus exact
binary64 input semantics must be separated from boundary evaluation error.

## Nine parameter gradients

For each financial parameter theta_j write kappa_j=b_j/b. The fixed-V
derivative is
\[
g_j=E_j|_x-\kappa_j E_x
   =-2A\kappa_j x+O(x^2),
\]
while the fixed-x derivative starts with A_j x^2. These are distinct input
semantics, not interchangeable optimization variables.

For independent numerical errors in b and b_j,
\[
\Delta\kappa_j=\Delta b_j/b-\kappa_j\Delta b/b
               +O(\|\Delta\|^2),
\]
and expansion of the local formula gives
\[
\Delta g_j
=x^2\Delta A_j-2\kappa_j x\Delta A
 -2Ax\Delta\kappa_j
 +(2A_jx-2A\kappa_j)\Delta x+\text{higher orders}.
\]
When A and kappa_j are nonzero, the leading relative relation is
\[
\frac{\Delta g_j}{g_j}
\simeq \frac{\Delta A}{A}
       +\frac{\Delta\kappa_j}{\kappa_j}
       +\frac{\Delta x}{x}.
\]
Hence a boundary coordinate error is amplified by approximately 1/|x| in
the fixed-V parameter gradient. Improving b without also carrying a
consistent b_j and -b_j/b does not close the derivative chain.

For completeness, let F(x,theta,B) denote the Volterra smooth-fit initial
value solution with B treated as an independent coefficient. At B=b,
\[
g_j=F_j+F_Bb_j-F_xb_j/b.
\]
Its first-order perturbation is
\[
\begin{aligned}
\Delta g_j={}&
\left(F_{jB}+F_{BB}b_j-F_{xB}\kappa_j+F_x\kappa_j/b\right)\Delta b\\
&+\left(F_{jx}+F_{Bx}b_j-F_{xx}\kappa_j\right)\Delta x\\
&+(F_B-F_x/b)\Delta b_j,
\qquad \Delta x=-\Delta b/b.
\end{aligned}
\]
This form does not assume any one of the nine parameter sensitivities is
nonzero. Relative formulas above are not valid at a vanishing g_j or A:
degenerate curvature and zero sensitivities require absolute/error-order
analysis, which the qualification reports separately.

## Why the v4 two-entry design is useful

An explicit x state removes subtraction of two close physical quantities
from the forward coordinate map. It does not change the dynamics for free:
if the intended state really is physical V, the parameter/state transform
must still include its b dependence. The API makes the two semantics
explicit and never substitutes one for the other.

For fixed V, high precision is needed in log(V/b) before rounding to float64,
and in b_j/b before forming its tangent. Converting b to float first would
reintroduce the same condition-number loss. Coefficient evaluation in the
local Volterra price can still use float64: its error multiplies x^2 instead
of contaminating the tiny distance x itself. The same high-precision b and
b_j are rounded together for those coefficients.

The 64/96-digit comparison is an auditable numerical consistency check,
not a rigorous interval enclosure. The allowed fixed-V distance floor and
the finite test roster delimit this reference's demonstrated behavior.
