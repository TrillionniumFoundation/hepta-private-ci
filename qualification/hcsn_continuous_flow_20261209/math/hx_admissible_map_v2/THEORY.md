# A sufficient HX family with a finite numerator and recovery margin

This is a different mathematical family from v1. It is introduced to control
the sensitivity of the financial-parameter entry when P and alpha are stored
separately. It does not restore the v1 outputs at identical coordinates, change
the seven historical case labels, or establish a large-model training result.

## Positive numerator margin

Hold r, delta, sigma, maturity m, tax and liquidity fixed. Let J, I_G, A0 and
n_C be the fixed finite-maturity HX constants used by v1. For epsilon>0 define

\[
u=\tfrac12(\sqrt{n_C^2+\epsilon^2}-n_C)>0,\qquad
v=\tfrac12(\sqrt{n_C^2+\epsilon^2}+n_C)>0,
\qquad v-u=n_C.
\]

Choose the fixed-shape constant and recovery factor

\[
\chi=\frac{\sqrt{1+n_C^2}}{1024}>0,\qquad
\beta=\frac{1023}{1024}.
\]

For positive C and zeta put zeta_eff=zeta+C*chi and define

\[
P=\frac mJ[\zeta+C(u+\chi)],\qquad
N=\frac PmJ+C n_C=\zeta+C(v+\chi)>C\chi>0.
\]

Set p=P/m, g=C/(mq), M_h=p*g/(p+g), K=m*A0 and H=K*M_h. For any finite
real z_alpha use

\[
\alpha=\beta\,s(z_\alpha)\frac{H}{N+H},\qquad
b=\frac{N}{A_0+\alpha I_G/m},\qquad R=\frac{\alpha b}{m}.
\]

All quantities are positive, alpha<beta<1, and

\[
R<\frac{\alpha N}{K}
<\beta M_h\frac{N}{N+H}<\beta M_h<\beta\min(p,g).
\]

The exact sufficient-domain proof therefore applies with a fixed recovery
margin. No claim is made that all valid HX parameters lie in this family.

## Three-coordinate derivative

The differentiated coordinates are C, zeta and z_alpha. Shape and epsilon,
including chi, are fixed. Use x=zeta/C, k=1/(mq),

\[
\bar p=\frac{x+u+\chi}{J},\quad
n=x+v+\chi,\quad h=\frac{k\bar p}{\bar p+k}.
\]

Then alpha=beta*s*K*h/(n+K*h) and

\[
\alpha_x=\frac{\beta s Kk\,[k n_C/J-\bar p^2]}
{(\bar p+k)^2(n+Kh)^2}.
\]

Both u and v receive the same chi, so their difference remains n_C. The
coordinate derivatives are

\[
\alpha_C=-\frac{x}{C}\alpha_x,\quad
\alpha_\zeta=\frac{\alpha_x}{C},\quad
\alpha_{z_\alpha}=\beta s'(z_\alpha)\frac{Kh}{n+Kh}.
\]

Here x is the original zeta/C, not zeta_eff/C. Thus the C derivative includes
the complete zeta_eff_C=chi path without subtracting nearly equal chain terms.
Also P_C=m*(u+chi)/J, P_zeta=m/J, P_z_alpha=0 and N_C=v+chi, N_zeta=1.
The full b and R chains are the same positive-denominator identities as v1.
The homogeneous identity remains J_map*(C,zeta,0)=(P,0,b,R).

No derivative of chi with respect to physical shape is provided by this
three-coordinate interface. A full physical-parameter derivative would have
to include that path and the derivatives of J, I_G, A0 and n_C.

## Effect of separately generated P and alpha

Fix the same shape and C. Let P_hat=P*(1+delta_P) and
alpha_hat=alpha*(1+delta_alpha), with |delta_P|<=e_P and
|delta_alpha|<=e_alpha. These errors include all parameter-generation errors
relative to the ideal v2 map, including moment approximation and rounding.
They are not restricted to the final storage operation.

The original financial numerator reconstructed from the stored parameter is
N_hat=(P_hat/m)*J+C*n_C. Its relative error is bounded by

\[
\left|\frac{\widehat N}{N}-1\right|
=\frac{(P/m)J}{N}|\delta_P|
\le\left(1+\frac{|n_C|C}{N}\right)e_P
\le1025e_P=:d.
\]

The factor follows from N>C*chi and |n_C|/chi<1024. Write
w=(alpha*I_G/m)/(A0+alpha*I_G/m), so 0<w<1. The exact ratios satisfy

\[
\frac{\widehat b}{b}=\frac{1+\delta_N}{1+w\delta_\alpha},\qquad
\frac{\widehat R}{R}=\frac{(1+\delta_N)(1+\delta_\alpha)}
{1+w\delta_\alpha}.
\]

For e_alpha<1 this yields

\[
e_b\le\frac{d+e_\alpha}{1-e_\alpha},\qquad
e_R\le\frac{(1+e_\alpha)d+e_\alpha}{1-e_\alpha}.
\]

The second is the direct tighter bound: its numerator before taking absolute
values is delta_N*(1+delta_alpha)+(1-w)*delta_alpha. It does not charge the
alpha perturbation twice as a generic product bound would.

## A sufficient domain condition after materialization

Assume d<1 and e_alpha<1. Then N_hat, P_hat, alpha_hat and b_hat remain
positive. If

\[
\beta(1+e_\alpha)<1,\qquad
\beta(1+e_R)<1-e_P,
\]

then alpha_hat<1 and the strict recovery bound is also preserved. To see the
stronger harmonic version, monotonicity and homogeneity give

\[
M_{h,\mathrm{hat}}=h(P_{\mathrm{hat}}/m,g)
\ge h((1-e_P)p,g)
\ge (1-e_P)h(p,g)=(1-e_P)M_h.
\]

Consequently

\[
\widehat R\le (1+e_R)R
<\beta(1+e_R)M_h
<(1-e_P)M_h\le M_{h,\mathrm{hat}}<\min(P_{\mathrm{hat}}/m,g).
\]

The finite qualification records all four positive slack quantities
1-d, 1-e_alpha, 1-beta*(1+e_alpha), and
(1-e_P)-beta*(1+e_R), as well as the actual reconstructed inequalities.
This proof is analytic; its measured inputs and the implementation still
require the independent finite numerical checks in the protocol. The bounds
above hold the physical moments fixed at their exact values. A downstream
float64 entry that recomputes these moments adds its own approximation and
arithmetic errors; the proof does not absorb those errors automatically.
The protocol tests that existing float64 entry separately on the same points.
