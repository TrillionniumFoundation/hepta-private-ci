# Independent review of margin/Risk geometry

## Reviewed snapshot and scope

This review read geometry.py, qualify.py and the complete saved
QUALIFICATION.json from the shared ROG recovery checkout. No reviewed
source or numerical record was changed, and the qualifier was not rerun.

| File | SHA256 |
|---|---|
| geometry.py | 46afc39c9df1dd9afd03673ecd23e8f1c6589ea806e4a402f4b05a60dc68a682 |
| qualify.py | eee876994dac10f12dbacc7a93682a25c07fef124c8dbbd40c28bccd97b6e55a |
| QUALIFICATION.json | 01693deb7ac11636ff8287f226ee5ebd2eb87c5543c794883878e71e752dffd1 |
| scalar dependency fixed_upper.py | 7c8abb00d3866557b075c53c71d35490f0c39e2d1873ba71246d4d9b87749cb3 |

The report's recorded source hashes agree with this source snapshot.
The conclusions concern the positive-delay, fixed-H field family and a
declared compact boundary box strictly below R. This is not an audit of
task learning or finite-bandwidth communication performance.

## 1. The derivative in at_margin is the correct one

Write the characteristic roots as \(a>0>n\),
\(L=H-b\), \(q=e^{(n-a)L}\), and

\[
 h(y;L)=\frac{a e^{ny}-nq e^{ay}}{a-nq},\qquad
 \ell(b)=-h_x(b;b)=\frac{(-an)(1-q)}{a-nq}>0 .
\]

At fixed physical x in the continuation interval,

\[
 h_b(x;b)=\ell(b)h(x;b).
\]

This follows either from the explicit expression or by differentiating
the homogeneous boundary problem with fixed reflecting H. In particular,
it applies at fixed R and H.

With \(\delta=e^{-r\tau}\), \(\eta=1-\delta\),
\(d=\eta+\delta(1-h_R)^2\), and \(M=\eta/d\),

\[
 M_b=\frac{2\delta\eta(1-h_R)h_R\ell}{d^2}>0. \tag{1}
\]

The code's amplitude_b implements exactly (1). Positive finite delay is
essential; the constructor rejects the unresolved or zero eta/delta
limits rather than claiming this theorem there.

For fixed interior margin \(m=x-b\), differentiation holds y=m constant:

\[
 \partial_q h=
 \frac{an(e^{ny}-e^{ay})}{(a-nq)^2}>0,\qquad
 -h_L=(a-n)q\,\partial_q h>0.
\]

The implementation's scaled expression

\[
 (a-n)(-an)\,
 e^{nL-a(L-m)}[1-e^{(n-a)m}]/(a-nq)^2
\]

is algebraically exactly \(-h_L\); it is not the fixed-physical-x
shape derivative. Thus the returned derivative is

\[
 J=\partial_b P(m,b)|_m
   =M_b\psi(h)+2M(1-h)(-h_L)
   =p_b+p_x>0,\qquad \psi(h)=h(2-h). \tag{2}
\]

This distinction is correctly implemented.

## 2. Both constant extensions and moving seams are covered

For m≤0, the extended Risk is M(b), so P_m=0 and J=M_b>0.
For m≥H−b, it is \(M(b)\psi(h_H(b))\), giving

\[
 P_m=0,\qquad
 J=M_b\psi(h_H)+2M(1-h_H)\ell h_H>0.
\]

The code uses these two cases explicitly rather than evaluating the
unextended interior expression outside the physical interval.

At m=0, \(\psi'(1)=0\), so both first partials match. At m=H−b,
\(h_y(L;L)=0\) and \(-h_L(L;L)=\ell h_H\), so the interior first
partials match the upper extension. The moving seam is jointly C1.
The possible second-derivative jumps do not invalidate this C1 inverse.

## 3. The published global lower bound has the right endpoint directions

For b in \([b_-,b_+]\), h_R and h_H increase with b by the fixed-x
shape identity. Also

\[
 \frac{d\ell}{dq}
   =\frac{(-an)(n-a)}{(a-nq)^2}<0,\qquad
 \frac{dq}{db}=(a-n)q>0,
\]

so ell decreases with b. Since \(d\le\eta+\delta=1\), the implemented
lower_jacobian is

\[
 J_*=
 2\delta\eta[1-h_R(b_+)]h_R(b_-)\ell(b_+)
       \psi(h_H(b_-))>0. \tag{3}
\]

Every endpoint factor is conservative in the correct direction.
The positive or zero remaining geometric term in (2) can be discarded.
All three margin regions obey the same bound, including arbitrarily
large positive/negative margins after constant extension.

The spatial inequality \(|h_x|\le(-n)h\) gives

\[
 |p_x|\le2M(-n)h(1-h)\le M(b_+)(-n)/2.
\]

This is exactly spatial_slope_bound. Therefore perturbation_bound
correctly implements

\[
 |\Delta b|\le(|\Delta P|+S|\Delta m|)/J_*,
 \qquad |\Delta x|\le|\Delta b|+|\Delta m|. \tag{4}
\]

### A stronger optional theorem, without changing this qualification

Put \(A_R=h_R(b_-)\), \(D_R=h_R(b_+)\) and
\(d_-=\eta+\delta(1-A_R)^2\). Concavity of t(1−t) implies its minimum
on [AR,DR] is at an endpoint. The denominator d decreases with b,
so d≤d−. The same proof yields

\[
 J\ge\widetilde J_*=
 \frac{2\delta\eta\,\ell(b_+)\psi(h_H(b_-))}{d_-^2}
 \min\{A_R(1-A_R),D_R(1-D_R)\}>0. \tag{5}
\]

This is at least as strong as (3), because \(d_-\le1\) and the minimum
product is at least \((1-D_R)A_R\). Equation (5) is an independently
derived theoretical improvement. It has not replaced the qualified
code, recorded numeric constant, or original diagnostic.

## 4. Inverse map, output ordering and feasibility

At fixed m, P(m,b) is strictly increasing in b. The exact feasible image
is

\[
 \{(m,P):P(m,b_-)\le P\le P(m,b_+)\}.
\]

Decode computes these endpoints, rejects unresolved or out-of-image
coordinates, and performs a scalar bracketed solve only inside the
declared b interval. Its neighbor-candidate check is a finite-precision
residual refinement, not a change to the analytic inverse.

The inverse Jacobian is in output order (x,b) and input order (m,P):

\[
 \begin{pmatrix}
 1-p_x/J&1/J\\
 -p_x/J&1/J
 \end{pmatrix}.
\]

The code's pm is p_x, so this matrix and the qualifier's forward
Jacobian multiplication are correct. The inverse is C1 on the open
image and extends from the admissible side to the closed box edges.

Decoded.boundary_error_bound computes \(|\rho|/J_*\). This is the
real-arithmetic residual theorem applied to the evaluated residual,
and is a useful numeric indicator. It is not a complete floating-point
error enclosure: the saved records include zero evaluated residual
alongside a nonzero round-trip error at roughly machine precision.
Field-evaluation and input-rounding uncertainty would also be needed
for a rigorous numerical enclosure. The saved report already explicitly
states that it is not an outward error certificate.

## 5. Recovery-state reconstruction has the required control assumptions

The two instantaneous channels recover x and b, not all three internal
states. With known u, K and relaxation rate,

\[
 v=u-\kappa x-Ac(x;b)-BP-\dot m
       -\lambda_b[\beta(K)-b]. \tag{6}
\]

The qualifier constructs mdot and reconstructs v using the same known
u, K and relaxation, exactly as required. It does not estimate mdot
from a sampled noisy signal.

In variable order (x,b,v), the observation Jacobian of (m,P,mdot) is

\[
 \begin{pmatrix}
 1&-1&0\\
 p_x&p_b&0\\
 f_x&f_b+\lambda_b&-1
 \end{pmatrix},
 \qquad \det=-J\ne0.
\]

For code state order (x,v,b), the determinant sign is positive.
The rank statement is unchanged. If only u and mdot are known while K
is unknown, equation (6) does not determine v. If xdot is directly
known instead, the boundary-velocity term is no longer needed.

## 6. Qualification audit and remaining limits

The saved qualifier covers 40 states across five costs, both boundary
box endpoints, both channel contacts, and lower/interior/upper extension
regions. Its independently constructed 90-digit expression uses its own
characteristic roots and Risk formula; it does not differentiate the
implementation's derivative code.

The inverse finite differences use the three interior cost settings and
exclude the exact contacts. Contacts are checked by the high-precision
first partials and the algebra above. A 561-point grid probes the
analytic bounds; the grid is not their proof.

| Reported diagnostic | Maximum or value |
|---|---:|
| Independent Risk error | \(1.111\times10^{-16}\) |
| Independent first-partial error | \(3.331\times10^{-16}\) |
| Inverse identity error | \(3.574\times10^{-16}\) |
| State round-trip error | \(3.331\times10^{-16}\) |
| Scaled inverse FD error | \(1.427\times10^{-9}\) |
| Known-control v reconstruction error | \(1.582\times10^{-15}\) |
| Analytic bound \(J_*\) as evaluated | 0.001186348558012916 |
| Minimum J over the recorded grid | 0.0231398176914206 |

The report explicitly distinguishes the real-arithmetic theorem from
binary64 diagnostics and records zero parameter updates and real-data
rows. No claim of finite-bandwidth losslessness, task-quality benefit or
temporal learning follows from this qualification.

**Review outcome:** no mathematical or implementation inconsistency was
found within the stated scope. The finite-precision residual indicator
must retain its stated qualification, and the full-state observability
claim must retain known controls plus noiseless mdot. The optional
sharper lower bound in (5) is a new analytic result only.
