# Reflected reset value/risk channels: physical-parameter chain

## Model and derivative semantics

This extends the historical zero-drift, reflecting-upper-wall, matched-cost
family. It does not change the generator or copy the moving double-absorbing
corridor's flux qualification.

With p=(D,r,c,L,a,d), fixed b<a<L, k=sqrt(r/D), Z=L-b, z=L-y,

\[
U_b(y)=\frac{y-c}{r}
+\frac{\sinh(k(z-Z/2))}{rk\cosh(kZ/2)},\quad
C_b(y)=U_b(y)-U_b(b),
\]
\[
h_b(y)=\frac{\cosh(kz)}{\cosh(kZ)},\quad
\rho=1-e^{-rd}h_b(a),\quad N_b(y)=h_b(y)/\rho,
\]
\[
K(b,p)=e^{-rd}U_b(a)-U_b(b).
\]

These solve the same reflected diffusion's reward, first-hit and reset
problems. Differentiating p at fixed b follows a family in which the matched
cost K changes. At fixed external cost, an additional implicit b derivative
would be required: db=-K_p dp/K_b, with K_b<0. That is a different query.

The elementary differentials are
\[
dk=\frac{k}{2}(dr/r-dD/D),\quad dZ=dL-db,
\]
\[
d\rho=e^{-rd}h(a)(d\,dr+r\,dd)-e^{-rd}\,d[h(a)],
\quad dN=\frac{dh}{\rho}-\frac{h\,d\rho}{\rho^2}.
\]
Here d[h(a)] includes the moving reset site a, even when every active query
y is treated as fixed. The same applies to d[U(a)] in K and age fields.
Forward dual arithmetic evaluates these complete chains analytically.

For fixed ALE x,
\[
dy=(1-x)db+x\,dL+(L-b)dx.
\]
Thus, for example, F_L at fixed x is F_L at fixed physical y plus x F_y;
F_b gains (1-x)F_y. These terms are essential when learning geometry.
At physical domain endpoints, independent coordinate/geometry derivatives
mean the analytic trace derivatives; actual finite perturbations must remain
in the model domain or use an admissible ALE direction.

## Stable small-discount derivatives

Stable values alone do not ensure stable parameter derivatives as r decreases.
Let q=y-b, t=y-(b+L)/2, H=kZ/2 and define the entire functions
\[
T(v)=\tanh(v)/v,\quad
C_2(v)=2(\cosh v-1)/v^2,\quad
S_3(v)=6(\sinh v-v)/v^3.
\]
At zero these have value 1. Their short-argument power series are functions
of v², so their derivatives do not subtract two large 1/r terms.

Near the lower wall the continuation advantage is exactly
\[
C_b(y)=\frac{Zq^2}{4D}T(H)C_2(kq)
       -\frac{q^3}{6D}S_3(kq).
\]

For small kZ, split U=M/r+R with M=(b+L)/2-c and
\[
R(y)=\frac{t}{D\cosh H}
\left[\frac{Z^2}{8}C_2(H)-\frac{t^2}{6}S_3(kt)\right].
\]
This avoids an artificial cancellation between the large derivative of
an affine particular solution and that of its homogeneous correction.

Finally write exprel(v)=expm1(v)/v. The compiled cost has the stable form
\[
K=C(a)-d\,\operatorname{exprel}(-rd)M
        +\operatorname{expm1}(-rd)R(a).
\]
All formulas remain the original model; only their numerical representation
changes. A finite power-series implementation is qualified on its declared
branches and test domain, not claimed to be symbolically exact at every
floating point input.

## Age fields and release matching

After an event, its cost and counted spike have already occurred. At remaining
refractory time u in [0,d], the future conditional fields are
\[
G_U=e^{-ru}U(a),\quad G_C=e^{-ru}U(a)-U(b),
\quad G_h=e^{-ru}h(a),\quad G_N=e^{-ru}N(a).
\]
All four obey G_F(0)=F(a). C uses the same intervention baseline U(b);
it is not merely e^{-ru}C(a). The stable expression is
\[
G_C=C(a)-u\,\operatorname{exprel}(-ru)M
       +\operatorname{expm1}(-ru)R(a).
\]

At firing, the U value jumps by the already-paid cost and the N count by one:
U(b)=-K+G_U(d), C(b)=0 while G_C(d)=K,
N(b)=1+G_N(d). Release matching does not imply matching at firing.

Remaining time u and elapsed age xi=d-u are different input semantics.
At fixed remaining u, du=0 under a d edit. At fixed elapsed xi,
du=dd-dxi, so all age fields must include their u derivative.
At the release interface xi=d, total differentiation also moves the endpoint:
G_d+G_xi agrees with the active reset field's d derivative. Likewise its a
derivative includes F_y(a); comparing only fixed-physical-y partials omits it.

For a continuous law, moving-delay release endpoint contributions cancel when
these matching fields are used consistently on both sides. The cancellation
does not remove the ordinary derivative of the active/age distributions.

## Full cell-mass readout

Given supplied active masses m_i and refractory masses n_j,
\[
R_F=\sum_i m_iF(b,y(x_i),p)+\sum_j n_jG(b,u_j,p).
\]
Its JVP includes
\[
dR_F=\sum_i(dm_iF_i+m_i\,dF_i)+
      \sum_j(dn_jG_j+n_j\,dG_j).
\]
The field differentials include six physical parameters, b, coordinate
motion, and the elapsed/remaining-age chain. There is no extra cell-width
factor and no normalization by active mass. This module consumes supplied
mass tangents; it does not derive the population trajectory tangents or
claim those reflected-model dynamics have been joined to another solver.
