# Prospective certificate for the fixed nonlinear alpha=1/100 instance

This document states the proof obligations before any numerical root, spectrum
or BVP calculation in this directory. `PROTOCOL.json` fixes the parameters and
finite work limits. The already sealed parent family is read-only. Its
unquantified neighborhood theorem is not used to assume this instance passes.

## 1. Stationary roots and why three brackets count every guard root

Keep D=L=1, a=9/10, d=351/200, w=45/8, controller baseline -5/2,
ell=-2,u=4/5,tau=50, transmission delay 1/10, and alpha=1/100. Let
Z=L-b, Z_a=L-a and kappa=1/10. The actual mean is

\[
T(Z)={Z\tanh(\kappa Z)-Z_a\tanh(\kappa Z_a)\over2D\kappa},
\quad J=\Phi(b)=(d+T)^{-1},\quad
F(b)=-5/2+(45/8)\Phi(b)-b.
\]

On the entire guard interval, 1/5<Z<3 and 0<x=kappa Z<3/10. Put A=T_Z.
Differentiation gives

\[
A={\tanh x+x\operatorname{sech}^2x\over2D\kappa}>0,
\quad A'={\operatorname{sech}^2x\over D}(1-x\tanh x)>0,
\]

\[
A''={\kappa\operatorname{sech}^2x\over D}
       [-3\tanh x+3x\tanh^2x-x]<0.
\]

These signs are analytic, not mesh observations: 0<tanh x<x,
x tanh x<x^2<=9/100<1, and
3x tanh^2 x-x<3x^3-x<=-(73/100)x<0.
Now Phi_b=A/(d+T)^2. Its derivative with respect to Z has the sign of

\[
V(Z)=(d+T)A'-2A^2,
\qquad V'(Z)=(d+T)A''-3AA'<0.
\]

Consequently Phi_b is unimodal (or monotone if V has no zero). The equation
F_b=w Phi_b-1=0 has at most two roots. By Rolle's theorem F has at most three
distinct roots in the guard. Certified opposite endpoint signs in the three
fixed, disjoint protocol brackets therefore prove exactly three roots, one in
each. No bracket is expanded if an endpoint sign or root enclosure fails.

All computations of exact signs and parameter bounds use rational inputs and
outward interval elementary functions. Tight root enclosures, rather than
floating root estimates, are used by the spectrum certificate.

## 2. Remove the mass zero before bounding the feedback loop

For a fixed threshold b, write H(y)=cosh(kappa(L-y)), a_H=H'/H and
k_s^2=s/D+alpha. The actual boundary response from the parent theorem is

\[
\chi(s)=J\,{k_s\tanh(k_sZ)+a_H(b)\over1-e^{-sd}h_s(a)},
\qquad
h_s(y)={H(b)\cosh(k_s(L-y))\over H(y)\cosh(k_sZ)}.
\]

Here h_s(y)=E_y exp(-s tau_b) for the actual drift, not an auxiliary heat
first-passage law. Both numerator and denominator vanish at s=0. Define their
removable quotients

\[
Q(s)={k_s\tanh(k_sZ)+a_H(b)\over s},\qquad
B(s)={1-e^{-sd}h_s(a)\over s},\qquad \chi(s)=JQ(s)/B(s).
\]

Integrating (H^2 h_s')'=(s/D)H^2 h_s from b to L gives

\[
Q(s)={1\over D H(b)^2}\int_b^L H(y)^2 h_s(y)\,dy,
\qquad |Q(s)|\le Q_0=-T_b=A>0\quad(\Re s\ge0).
\tag{S1}
\]

If X=d+tau_b when starting at a, then

\[
B(s)=E\int_0^X e^{-st}dt,\quad B_0=EX=d+T(a;b),\quad
|B'(s)|\le EX^2/2\quad(\Re s\ge0).
\tag{S2}
\]

Let T_L=T(L;b). The Markov property gives
E_a tau_b^2=2 E_a integral_0^tau_b T(Y_t;b)dt<=2 T_L T(a;b).
Thus

\[
EX^2\le M_2:=d^2+2dT(a;b)+2T_LT(a;b).
\tag{S3}
\]

There is also a sharper high-frequency derivative bound on the imaginary axis:
from B=(1-E exp(-sX))/s, |(E exp(-sX))'|<=B_0 and
|1-E exp(-sX)|<=2,

\[
|B'(i\omega)|\le
\min\{M_2/2,\ B_0/\omega+2/\omega^2\}.
\tag{S4}
\]

Using both valid bounds through their minimum is predetermined by the
protocol. It does not select favorable frequencies or alter the mathematical
target after seeing results.

## 3. Low, middle and high frequencies

The comparison loop is L_50(s)=w chi(s)/(1+50s). The actual guarded controller
has tau_eff=50/m(b)>=50, since m<=7/10, and also the multiplier exp(-s/10).
For Re(s)>=0 these changes cannot increase its modulus. It suffices to bound
L_50 strictly below the fixed target 99/100.

For 0<=omega<=epsilon=1/100, (S2)-(S3) give

\[
|B(i\omega)|\ge B_0-\epsilon M_2/2,
\qquad
|L_{50}(i\omega)|\le {wJQ_0\over B_0-\epsilon M_2/2}.
\tag{S5}
\]

The denominator must be strictly positive, as an interval lower bound; otherwise
this fixed low-frequency certificate fails.

For a middle segment [l,u] in [1/100,64], evaluate B(i*c) at the exact rational
center c=(l+u)/2 with the entire root interval. Set h=(u-l)/2 and use the
interval upper bound L_B=min(M2/2,B0/l+2/l^2). Then

\[
|B(i\omega)|\ge\underline{|B(ic)|}-L_Bh=:B_{\rm low},
\]

\[
\sup_{\omega\in[l,u]}|L_{50}(i\omega)|
\le {wJQ_0\over B_{\rm low}\sqrt{1+50^2l^2}}.
\tag{S6}
\]

All products and quotients use outward upper/lower bounds. A segment is accepted
only when B_low>0 and the upper bound is <99/100. Otherwise the prescribed exact
bisection is applied, with the fixed depth and total segment caps. Exhausting
those caps is an inconclusive certificate, not a license to increase them. The
stored accepted segments must be checked with exact Fraction endpoints to cover
the whole middle interval without gaps or overlaps.

For all Re(s)>=0 and |s|>=R=64, write x=Re sqrt(s/D+alpha). Since R>=4D|alpha|,
x>=x_R=sqrt(R/(4D)). The parent proof gives

\[
|h_s(a)|\le h_R:={H(b)\over H(a)}
 {2e^{-x_R(a-b)}\over1-e^{-2x_RZ}},
\quad |\tanh(k_sZ)|\le\coth(x_RZ).
\]

If h_R<1,

\[
|L_{50}(s)|\le
{wJ\{\sqrt{R/D+|\alpha|}\coth(x_RZ)+|a_H(b)|\}
 \over 50R(1-h_R)}.
\tag{S7}
\]

The right side bounds all larger radii: the exponential hitting bound and coth
decrease, and sqrt(t/D+|alpha|)/t and 1/t decrease for t>0. Interval extrema
over the root enclosure make the statement uniform in the unknown exact root.

The mass-normalized loop is analytic in the right half-plane and continuous
through s=0. The renewal denominator has no other closed-right-half-plane zero,
and the killed transform has no pole there. Combine (S5)-(S7), their strict
finite covering bounds, and the maximum-modulus principle on growing right
half-disks. This excludes actual feedback characteristic roots when successful.
A finite frequency table and a tail estimate without (S6) would not suffice.

## 4. Arithmetic contract

The protocol fixes 80-decimal mpmath interval arithmetic. Alpha, all original
parameters, the root intervals, every midpoint and frequency endpoint enter as
exact rational numerators and denominators. In particular a binary64 computed
root is never promoted to an exact interval input.

For imaginary-axis evaluations use

\[
x=\sqrt{(\sqrt{\alpha^2+(\omega/D)^2}+\alpha)/2},\qquad
y=(\omega/D)/(2x),\quad k_s=x+iy.
\]

Complex cosh is formed from real interval cosh/sinh and sin/cos. Its rectangle
modulus is bounded with real interval squares and square root, and division
requires a positive lower modulus-squared bound. This avoids the unsupported
complex interval sqrt path. A complex point estimate plus a printed tolerance
is not a replacement for those enclosures.

Saved bounds are conservative rational values obtained by exact conversion of
the binary interval endpoints and directed rational rounding to denominator
10^30. This preserves the inequality direction when JSON is read elsewhere.
The certificate is a mathematical interval proof under the library's
outward-rounding contract; it is not a formal proof checked by a proof assistant.
An independent reviewer can reconstruct every accepted segment and the low/high
bounds without running a model fit.

## 5. Middle root and independent physical response check

At the middle isolated root certify w Phi_b>1. The actual characteristic function
is

\[
C(s)=1+[50/m(b)]s-w e^{-s/10}\chi(s).
\]

Use the removable limit chi(0)=Phi_b for C(0), and the fixed positive real point
s=1/100 for the other endpoint. If the protocol certifies C(0)<0<C(1/100), the
intermediate-value theorem gives a true positive real characteristic root.
There is no artificial mass zero or search for a favorable pole.

Separately, at all five prescribed nonzero imaginary frequencies, solve the
physical two-piece linearized FP BVP with unknown flux j. The flux condition
must include the moving-boundary term j=D u'(b)+mu(b)J/D. The interior derivative
jump is u'(a+)-u'(a-)=-exp(-sd)j/D. Continuity of u and reflection at L supply
the remaining equations. Starting from a zero guess and comparing its response
with chi checks signs and coefficients independently of the closed-form algebra.
This is a floating-point cross-check, not part of the interval proof.

The declared result can be positive, negative or incomplete. An outer small-gain
failure is not automatically a proof of instability. All branches, frequencies,
accepted/incomplete partitions and the first failure are retained. No audio,
training, alpha sweep, post hoc parameter change or nonlinear attraction claim
is included.
