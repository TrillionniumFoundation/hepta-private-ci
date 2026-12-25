# Moving-boundary implicit phase cells and known-target editing

## 1. Scope and model identity

This directory introduces a separate, precisely defined discrete phase cell.
It reuses the closed-form fixed-upper-wall Call and Risk fields, their physical
boundary derivatives, and the margin/Risk coordinate decoder. It does not
modify or replace the earlier moving-boundary RK4 step.

The state is \(w=(x,v,b)\). The physical upper wall \(H\), reset coordinate
\(R<H\), channel parameters, and a compact boundary interval
\(\mathcal B=[b_-,b_+]\subset(-\infty,R)\) are fixed. A macrostep holds a drive
\(u\) and target boundary \(t\in\mathcal B\). Let the step size be \(h>0\), the
boundary relaxation rate be \(\lambda_b>0\), and

\[
q=e^{-\lambda_bh},\quad \alpha=1-q,\quad
a=\epsilon\gamma,\quad D_h=1+ha,\quad
d=1+h\kappa+\frac{h^2\epsilon}{D_h}.
\]

Here \(\kappa,\epsilon,\gamma>0\) and the restoring and Risk weights
\(A,B\ge0\). The step is

\[
b'=qb+\alpha t,\qquad
x'=x+h[u-\kappa x'-A c(x';b')-B P(x';b')-v'],\qquad
v'=v+h\epsilon(x'-\gamma v'). \tag{1}
\]

Thus the boundary endpoint is exact for its held-target relaxation, while the
two phase coordinates use backward Euler with fields at that endpoint. This
is an endpoint implicit-Euler discretization of the moving phase dynamics,
not the frozen package's RK4 sample-and-hold map. Every theorem below about
the discrete step refers to (1).

The implementation holds a MovingPhase(substeps=1) object only to reuse its
validated physical parameters, fields, and observations. It rejects an
unused RK4 substep count. Its configuration signature identifies the
different integration rule. The communicated observables are
\((c,P,s,b)\), where \(s=x-b\); an editing target specifies only the pair
\((s,P)\).

Dependency formulas are in
[the fixed-upper scalar reference](../fixed_upper_cost_20261222/fixed_upper.py),
[the moving field model](../fixed_upper_moving_phase_20261222/THEORY.md), and
[the margin/Risk geometry](../fixed_upper_geometry_20261222/THEORY.md).
Their source digests are fixed by PROTOCOL.json.

## 2. Uniform bounds for the extended channels

Write \(Q>0\) for the scalar running reward, \(r>0\) for discount, \(D>0\)
for diffusion, and \(\mu\) for drift. Let

\[
\rho_+>0>\rho_-,\qquad D\rho^2+\mu\rho-r=0,\qquad
\delta=e^{-r\tau},\quad\eta=1-\delta.
\]

For a boundary \(b\), set \(L=H-b\) and denote the reflected hitting
transform by \(h_b(x)\). On \(b\le x\le H\),

\[
h_b(x)=\frac{\rho_+e^{\rho_-(x-b)}
-\rho_-e^{(\rho_--\rho_+)L}e^{\rho_+(x-b)}}
{\rho_+-\rho_-e^{(\rho_--\rho_+)L}}.
\]

Set \(\ell(b)=-\partial_xh_b(b)>0\),
\(h_R(b)=h_b(R)\), \(h_H(b)=h_b(H)\), and

\[
D_R(b)=\eta+\delta[1-h_R(b)]^2,\qquad
M(b)=\eta/D_R(b),\qquad
P(x;b)=M(b)h_b(x)[2-h_b(x)].
\]

The normalized Call is \(c(x;b)=C_b(x)/C_b(H)\). Both channels are extended
constantly in \(x\) below \(b\) and above \(H\). These extensions are jointly
\(C^1\) in physical \((x,b)\), including both contacts, because the spatial
derivatives vanish there and the boundary derivatives match. They are in
general not \(C^2\) at those contacts.

The fixed-upper shape identities give

\[
\partial_b h_b(x)=\ell(b)h_b(x)\quad\text{at fixed interior }x,\qquad
\partial_b C_b(x)=-S(b)[1-h_b(x)],
\quad S(b)=C_b''(b)/\ell(b)>0.
\]

The functions \(h_R,h_H,M\) increase with \(b\), \(\ell\) decreases with
\(b\), and \(C_b(H)\) decreases. Write
\(h_R^\pm=h_R(b_\pm)\), \(h_H^\pm=h_H(b_\pm)\),
\(\ell_\pm=\ell(b_\pm)\), \(C_{\min}=C_{b_+}(H)>0\), and
\(M_{\max}=M(b_+)\). In particular
\(\ell_+\le\ell(b)\le\ell_-\).

### 2.1 Spatial derivatives

The exponential representation of Call gives
\(0\le C_b'(x)\le Q/r\). For the hitting transform,
\(\rho_-\le h_b'(x)/h_b(x)\le0\). Therefore

\[
0\le c_x\le S_c:=\frac{Q}{rC_{\min}},\qquad
|P_x|\le S_P:=\frac{M_{\max}(-\rho_-)}2. \tag{2}
\]

The factor \(1/2\) follows from
\(2h(1-h)\le1/2\) for \(0\le h\le1\). The constant extensions satisfy the
same inequalities with zero spatial slope. Also
\(0\le c\le1\) and \(0<P\le M_{\max}\).

### 2.2 Physical-boundary derivatives

The positive exponential coefficients in the Call formula sum to one at
the lower endpoint. Thus
\(0<C_b''(b)\le Q(-\rho_-)/r\). Differentiating the normalization gives

\[
c_b=-\frac{S(b)}{C_b(H)}
\{[1-h_b(x)]-c(x;b)[1-h_H(b)]\}.
\]

Both terms inside braces lie in \([0,1-h_H(b)]\). Their difference is
bounded by the interval length, without adding two such lengths. Consequently

\[
|c_b|\le S_{cb}:=
\frac{Q(-\rho_-)(1-h_H^-)}
{r\ell_+C_{\min}}. \tag{3}
\]

The extended Call is exactly zero or one, so its boundary derivative is zero
outside the active interval; (3) remains valid globally.

For Risk,

\[
M'(b)=\frac{2\delta\eta(1-h_R)h_R\ell(b)}{D_R(b)^2},\qquad
P_b=M'(b)h(2-h)+2M(b)(1-h)\ell(b)h.
\]

Let \(D_{\min}=\eta+\delta(1-h_R^+)^2\) and
\(J_R=\max_{z\in[h_R^-,h_R^+]}z(1-z)\). This maximum is \(1/4\) if that
interval contains \(1/2\), otherwise the larger endpoint product. Then

\[
M'_{\max}=\frac{2\delta\eta J_R\ell_-}{D_{\min}^2},\qquad
|P_b|\le S_{Pb}:=M'_{\max}+\frac{M_{\max}\ell_-}{2}. \tag{4}
\]

Below \(b\), \(P=M(b)\) and \(P_b=M'(b)\); above the fixed \(H\), its
boundary derivative is the derivative of \(P(H;b)\). Both satisfy (4).
For any two physical points with boundaries in the box,

\[
|\Delta c|\le S_c|\Delta x|+S_{cb}|\Delta b|,\qquad
|\Delta P|\le S_P|\Delta x|+S_{Pb}|\Delta b|. \tag{5}
\]

These are real-arithmetic global bounds. The finite numerical grid checks
implementation consistency, not the proof of the global quantifiers.
The constants are conservative and need not be tight.

## 3. Global uniqueness and differentiability of one implicit step

Eliminating \(v'\) from (1) gives

\[
v'=\frac{v+h\epsilon z}{D_h},\qquad
G(z;b')=dz+hA c(z;b')+hB P(z;b')
-\left[x+hu-\frac{hv}{D_h}\right]=0. \tag{6}
\]

Set \(m_{\rm root}=d-hB S_P\) and \(F_b=A S_{cb}+B S_{Pb}\).

**Sufficient condition.** Require \(m_{\rm root}>0\). By (2),

\[
G_z=d+hA c_x+hB P_x\ge m_{\rm root}>0. \tag{7}
\]

For every finite old state and finite drive, the unique root lies in

\[
\left[\frac{\mathrm{rhs}-h(A+B M_{\max})}{d},
      \frac{\mathrm{rhs}}d\right],\qquad
\mathrm{rhs}=x+hu-hv/D_h. \tag{8}
\]

The signs at the two endpoints follow from the channel bounds; strict
monotonicity gives uniqueness. Alternatively, bounded nonlinear terms and
\(d>0\) imply coercivity of \(G\). A nonpositive sufficient margin is
rejected; it does not prove that all particular roots for that configuration
would be nonunique.

Because the extended fields are \(C^1\), the implicit-function theorem
makes this mathematical step \(C^1\) throughout the admissible state and
control domain, including the two field contacts. The lower bound (7)
makes its inverse sensitivities finite. The boundary interval is invariant
under \(b'=qb+\alpha t\).

The reference brackets the root by (8), permits a small representable
outward extension of that bracket to resolve rounding, and uses Brent's
method. It retains scalar, recovery, boundary, and original two-equation
dynamic residuals. Its derivative is the implicit-function derivative
evaluated at the numerical root. It is not a derivative of the individual
Brent iterations or a proof of correct rounding.

### 3.1 Exact discrete pullback

First add the observation seed through the saved endpoint observation
Jacobian to obtain a seed \((\bar z,\bar v',\bar b')\) on the three state
coordinates. Define

\[
R_*=\bar z+\frac{h\epsilon}{D_h}\bar v',\qquad
J=G_z,\qquad G_b=h[A c_b(z;b')+B P_b(z;b')],
\qquad \widehat b=\bar b'-G_bR_*/J.
\]

Then

\[
\begin{aligned}
\bar x&=R_*/J,&
\bar v&=\bar v'/D_h-hR_*/(D_hJ),&
\bar b&=q\widehat b,\\
\bar u&=hR_*/J,&
\bar t&=\alpha\widehat b.&&
\end{aligned} \tag{9}
\]

All shape terms in (9) are evaluated at the actual endpoint \(b'\), not
the target \(t\) or the old boundary. These derivatives provide an
optional discrete BP interface. The known-target weight edit below does
not invoke it.

## 4. Energy bounds and their numerical residual correction

Let \(E(x,v)=(\epsilon x^2+v^2)/2\). For any continuous boundary path inside
the box and bounded drive, the associated continuous phase ODE satisfies

\[
\dot E=\epsilon x[u-Ac-BP]-\epsilon\kappa x^2-\epsilon\gamma v^2
\le-\lambda_E E+C_u,
\]

where

\[
\lambda_E=\min(\kappa,2\epsilon\gamma)>0,\qquad
C_u=\frac{\epsilon(|u|+A+B M_{\max})^2}{2\kappa}. \tag{10}
\]

This follows from Young's inequality. The boundary derivative does not
enter this energy, and the box makes the channel bound uniform. Replacing
\(|u|\) by a uniform input bound gives the usual absorbing estimate.

For exact solutions of (1), the quadratic energy identity subtracts the
nonnegative increment energy:

\[
E'-E=\epsilon z(z-x)+v'(v'-v)
-\tfrac12[\epsilon(z-x)^2+(v'-v)^2].
\]

Substituting (1), cancelling the two phase cross terms, and applying (10)
gives

\[
E'\le\frac{E+hC_u}{1+h\lambda_E}. \tag{11}
\]

This energy estimate itself has no step-size restriction. The root-margin
condition is separately required for global uniqueness. Energy dissipation
does not imply that two distinct trajectories contract.

For a numerical endpoint define physical residuals

\[
\rho_x=z-x-h[u-\kappa z-Ac-BP-v'],\qquad
\rho_v=v'-v-h\epsilon(z-\gamma v').
\]

Then the valid corrected inequality is

\[
E'\le
\frac{E+hC_u+\epsilon|z\rho_x|+|v'\rho_v|}
{1+h\lambda_E}. \tag{12}
\]

If the scalar residual in (6) is \(\rho_G\), and
\(\rho_{\rm rec}=v'-(v+h\epsilon z)/D_h\), then
\(\rho_x=\rho_G+h\rho_{\rm rec}\) and
\(\rho_v=D_h\rho_{\rm rec}\). The code also computes the physical residuals
directly, so it does not silently discard recovery rounding.
The complete edit budget uses an independent high-precision field
representation rather than treating a binary64 residual as exact.

## 5. Inverting a known next margin/Risk target

Fix an old state \(w_0=(x_0,v_0,b_0)\), and suppose a desired internal
coordinate pair \((s_*,P_*)\) has been supplied. The geometry result gives
a unique decoded \((z_*,b_*)\) whenever the pair is in the image:

\[
s_*=z_*-b_*,\qquad P_*=P(z_*;b_*).
\]

At fixed margin, Risk is strictly increasing in the boundary, with a
positive uniform lower derivative on the compact box. This is why the
two-channel pair can determine \(b_*\); margin alone cannot.

### 5.1 Strict one-step reachability

Finite affine logits use the target parameterization

\[
t=b_-+(b_+-b_-)\sigma(\ell),\qquad \ell\in\mathbb R.
\]

Therefore the necessary and sufficient boundary condition is

\[
qb_0+\alpha b_-<b_*<qb_0+\alpha b_+. \tag{13}
\]

For an admissible target,

\[
t_*=\frac{b_*-qb_0}{\alpha},\qquad
\pi_*=\frac{t_*-b_-}{b_+-b_-}\in(0,1),\qquad
\ell_*=\log\pi_*-\log(1-\pi_*). \tag{14}
\]

Box endpoints would require infinite logits. The code first checks the
strict Risk-coordinate interval at the two reachable boundaries, before
decoding; it then checks strictness again after decoding and after solving
(14). This avoids turning an encoded endpoint into an apparently interior
target through inverse rounding. Unresolved strictness is rejected rather
than clipped.

The remaining next coordinate and required drive are

\[
v_*=\frac{v_0+h\epsilon z_*}{D_h},\qquad
u_*=\frac{z_*-x_0}{h}+\kappa z_*+A c(z_*;b_*)+
B P(z_*;b_*)+v_*. \tag{15}
\]

Thus \(v_*\) is determined by the desired pair and old state. It cannot be
an independently arbitrary third next-state target. Equations (14)-(15)
give the exact inverse in real arithmetic, and global uniqueness from
(7) guarantees that these controls realize the desired state.

Target preparation uses the scalar monotone geometry decoder, analytic
field values, and affine algebra. It does not run a neuron forward step,
differentiate a neuron, or invert the compatible-cost map. This is still
an inverse problem with a numerical scalar coordinate decode; it is not
a claim that all preprocessing is a finite elementary formula.

## 6. A prior-centered affine edit and its limitation

Let fixed feature rows be \(f_i\), append a constant to obtain a design
matrix \(X\), and let the two columns of \(\Theta\) produce drive and
boundary logit. Preparation supplies rows \(D_i=(u_{*,i},\ell_{*,i})\).
For a fixed prior \(\Theta_0\) and \(\lambda>0\), solve

\[
\min_\Theta\ \tfrac12\|X\Theta-D\|_F^2+
\tfrac{\lambda}{2}\|\Theta-\Theta_0\|_F^2. \tag{16}
\]

The solution is unique even when \(X\) is rank deficient. The reference
solves the augmented least-squares system for
\(\Delta=\Theta-\Theta_0\), without forming an explicit inverse. It retains
the normal-equation residual, singular values, rank, and the irreducible
target residual \((I-XX^\dagger)D\).

For one row \(a^T\), the solution has the rank-one formula

\[
\Theta=\Theta_0+
\frac{a(D-a^T\Theta_0)}{\lambda+\|a\|_2^2}. \tag{17}
\]

The qualifier checks this formula independently. Positive regularization
generally leaves a nonzero realization residual even for an exactly
representable teacher.

If a known teacher \(\Theta_T\) exists, put \(E_D=D-X\Theta_T\), and let
\(R_N=X^T(X\widehat\Theta-D)+\lambda(\widehat\Theta-\Theta_0)\).
The retained numerical solution obeys

\[
\|\widehat\Theta-\Theta_T\|_F\le
\frac{\|X\|_2\|E_D\|_F+
\lambda\|\Theta_0-\Theta_T\|_F+\|R_N\|_F}
{\sigma_{\min}(X)^2+\lambda}. \tag{18}
\]

Here \(\sigma_{\min}=0\) when there is a nontrivial column nullspace.
This follows by subtracting the teacher from the normal equation.
It explains the teacher check; it is not a claim about an unknown optimal
task network.

Identical feature rows necessarily receive identical controls. With
identical old states they therefore receive identical next states. Two
different requested pairs cannot both be realized; their maximum pair
error is at least half their separation in the maximum norm. The
qualification retains such a contradictory-anchor case and its nonzero
SVD residual. It does not hide that case by changing targets.

## 7. Complete realization bounds

An exact-inverse theorem is insufficient for stored floating-point targets.
Both the desired and actual sides can have residuals, and the actual old
state or features can differ from the planning anchors. This section
retains all of those terms.

Use subscripts \(a,t\) for actual and target-side quantities. Let
\(w_{0,a},w_{0,t}\) be their old states,
\((z_a,v_a,b_a)\), \((z_t,v_t,b_t)\) their endpoints,
and \((u_a,\ell_a)\), \((u_t,\ell_t)\) their raw controls. Denote their stored
physical target boundaries by \(t_a,t_t\). Define

\[
\begin{aligned}
\rho_{s,j}&=t_j-[b_-+(b_+-b_-)\sigma(\ell_j)],\\
\rho_{b,j}&=b_j-qb_{0,j}-\alpha t_j,\\
\rho_{G,j}&=d z_j+hA c(z_j;b_j)+hB P(z_j;b_j)
-[x_{0,j}+hu_j-hv_{0,j}/D_h],\\
\rho_{v,j}&=v_j-(v_{0,j}+h\epsilon z_j)/D_h,
\qquad j\in\{a,t\}.
\end{aligned}
\]

Set \(\Delta x_0=|x_{0,a}-x_{0,t}|\), and similarly for \(v_0,b_0\);
\(\Delta u=|u_a-u_t|\), \(\Delta\ell=|\ell_a-\ell_t|\). Since
\(|\sigma'|\le1/4\),

\[
\begin{aligned}
E_t&=\frac{b_+-b_-}{4}\Delta\ell+
|\rho_{s,a}|+|\rho_{s,t}|,\\
E_b&=q\Delta b_0+\alpha E_t+
|\rho_{b,a}|+|\rho_{b,t}|,\\
E_x&=\frac{\Delta x_0+h\Delta u+h\Delta v_0/D_h+
hF_bE_b+|\rho_{G,a}|+|\rho_{G,t}|}{m_{\rm root}},\\
E_v&=\frac{\Delta v_0+h\epsilon E_x}{D_h}
+|\rho_{v,a}|+|\rho_{v,t}|.
\end{aligned} \tag{19}
\]

Then \(|b_a-b_t|\le E_b\), \(|z_a-z_t|\le E_x\), and
\(|v_a-v_t|\le E_v\). To prove the root bound, compare the two scalar
equations, split the field change into a spatial part at one boundary and
a boundary part, apply the strong monotonicity (7) to the first and the
uniform \(F_b\) bound to the second, and use the triangle inequality.
No cancellation of target and actual residuals is assumed.

### 7.1 Observed-coordinate residuals

Let \(\widetilde c_j,\widetilde P_j,\widetilde s_j\) be the requested or
stored observation values. Add the two-sided field-evaluation residuals

\[
r_{c,j}=\widetilde c_j-c(z_j;b_j),\quad
r_{P,j}=\widetilde P_j-P(z_j;b_j),\quad
r_{s,j}=\widetilde s_j-(z_j-b_j).
\]

Then

\[
\begin{aligned}
|\widetilde c_a-\widetilde c_t|
&\le S_cE_x+S_{cb}E_b+|r_{c,a}|+|r_{c,t}|,\\
|\widetilde P_a-\widetilde P_t|
&\le S_PE_x+S_{Pb}E_b+|r_{P,a}|+|r_{P,t}|,\\
|\widetilde s_a-\widetilde s_t|
&\le E_x+E_b+|r_{s,a}|+|r_{s,t}|.
\end{aligned} \tag{20}
\]

The target Risk observation is the originally requested value, so
\(r_{P,t}\) includes the coordinate decoder's residual. The target margin
likewise retains subtraction rounding. The Call target is a derived
observation, not an extra independently specified control.

The budget implementation evaluates (19)-(20) using an independent
mpmath closed-form field representation at 80 digits, repeated at 160
digits for the teacher case. It treats the supplied binary64 parameters
and saved states as exact input numbers, recomputes exponential and sigmoid
coefficients at that precision, and includes the resulting boundary and
coefficient residuals. Final positive bounds are moved one binary64 ulp
upward. This is a high-precision diagnostic of complete real-arithmetic
inequalities, **not an outward interval proof for every floating-point
operation**. The qualification reports a separate comparison slack.

### 7.2 Changed features and free-running state drift

With changed design \(\widetilde X\), the actual raw-control residual is

\[
\widetilde X\widehat\Theta-D
=(X\widehat\Theta-D)+(\widetilde X-X)\widehat\Theta. \tag{21}
\]

Verification uses the full actual residual, and retains the numerical
rounding of this decomposition. The state-drift terms in (19) cannot be
discarded merely because the same weights were edited once.

For exact coefficients and zero residual terms, the state-error recurrence
is bounded by a nonnegative matrix plus the drive/logit residual forcing.
Its state matrix is

\[
\mathcal A=
\begin{pmatrix}
1/m_{\rm root}&h/(D_hm_{\rm root})&hF_bq/m_{\rm root}\\
h\epsilon/(D_hm_{\rm root})&
1/D_h+h^2\epsilon/(D_h^2m_{\rm root})&
h^2\epsilon F_bq/(D_hm_{\rm root})\\
0&0&q
\end{pmatrix}. \tag{22}
\]

Iterating this inequality is a valid finite-horizon error bound.
There is no assertion that this conservative matrix has spectral radius
below one. Errors in previous states and upstream features can accumulate;
local target inversion does not solve temporal credit assignment.

## 8. What the retained synthetic qualification establishes

The default box is approximately
\([-0.844183015368,-0.279389673856]\), with \(h=0.1\),
\(\lambda_b=2\), \(A=1\), \(B=6.2594850859985565\),
\(\kappa=\epsilon=0.1\), and \(\gamma=1\). Its computed sufficient
root margin is \(0.9285607269629655>0\). The recorded uniform constants are
\(S_P=0.131687145052\), \(S_c=0.929475522931\),
\(S_{cb}=0.844765241221\), and \(S_{Pb}=0.848073137322\).

The fixed protocol contains three local derivative cases, a 16-anchor
known-family teacher, a rank-one edit, conflicting anchors, a 32-case
energy sweep, old-state and feature drift, and 13 invalid-call checks.
All checks in QUALIFICATION.json passed. The work was 154 successful
implicit forward steps, 1,736 scalar-equation evaluations, 21 verification
pullbacks, and three synthetic affine edits. The editing calls themselves
were guarded against neuron steps, neuron pullbacks, and cost inversion;
they made none of those calls.

The interior 7-output by 5-input derivative check has scaled error
\(4.291\times10^{-11}\). At the lower and upper \(C^1\) contacts the raw
central-difference errors are \(1.737\times10^{-7}\) and
\(2.751\times10^{-6}\), respectively. Their independently retained
left/right three-point derivative errors are at most
\(1.708\times10^{-10}\) and \(5.470\times10^{-10}\).
A jump in the second derivative makes a central derivative across a
contact only first-order accurate; those raw numbers are therefore
reported separately, not silently substituted for interior accuracy.
Independent 90-digit root/field values agree to scaled error at most
\(4.355\times10^{-17}\).

For the 16-anchor teacher, recovered drive/logit targets agree to
\(8.922\times10^{-15}\) scaled error. Regularization leaves a maximum
margin/Risk error \(2.617\times10^{-7}\), below the complete reported
bound \(9.811\times10^{-7}\). The parameter error
\(1.768\times10^{-5}\) is below (18)'s \(2.715\times10^{-5}\) bound.
The final binary64 budget arrays from the 80- and 160-digit calculations
are identical.

Changing the old state by \((0.02,-0.015,0.025)\) produces a maximum pair
error \(0.008244826789\). Reusing the original same-state bound would
violate it by \(0.008244681343\); the full drift-aware bound is
\(0.057171017051\) and covers the result. Changing the three features by
\((0.03,-0.04,0.02)\) gives pair error \(0.0006520567281\), below its
full-control-residual bound \(0.0014195025701\).

The contradictory-anchor residual has norm \(1.079351657246\). Its pair
error \(0.0222563998700\) exceeds the unavoidable half-separation
\(0.0221365345860\), as it must, while remaining below the reported
error budget. These are deliberate negative controls, not omitted failures.

All finite energy checks satisfy the residual-corrected inequality; the
largest observed \(E'-E_{\rm upper}\) is
\(-0.003399769808\). The largest saved scalar residual is
\(4.441\times10^{-16}\). These finite checks supplement the algebraic
derivation; they do not extend it into an outward floating-point proof.

The first run completed the numerical work and saved the NPZ, then failed
while serializing a NumPy Boolean in the JSON check dictionary. Its source
and NPZ are retained. The only correction converts check values to native
Python Booleans. The rerun's 55-array archive has the same byte-for-byte
SHA-256 as the first archive. No fixture, equation, comparison gate, or
numerical operation was changed to obtain the pass.

## 9. Remaining boundaries of the result

- Targets are known internal next margin/Risk values. Discovering them
  from task labels, selecting their timing, allocating credit across depth
  or time, and judging generalization remain separate problems.
- A single affine ridge solve can be inexpensive after targets are given,
  but this qualification contains no real-data fit and no matched end-to-end
  timing comparison. It cannot establish a training speed advantage.
- The strong-monotonicity condition is sufficient, not necessary. Near
  configurations that fail it, this package deliberately declines a global
  unique-root claim.
- The energy estimate establishes boundedness under bounded drive and a
  fixed boundary box. It neither proves difference contraction nor proves
  an attracting oscillation for every chosen parameter.
- On the invariant plane \(b=t\), a continuous phase equilibrium with
  planar Jacobian \(J_c\) has an implicit-step linearization
  \((I-hJ_c)^{-1}\), with the additional boundary eigenvalue \(q\).
  At a continuous Hopf pair \(\pm i\omega\), the planar multiplier modulus
  is \(1/\sqrt{1+h^2\omega^2}<1\). In the complex-pair regime a discrete
  unit-circle crossing instead requires
  \(\operatorname{tr}J_c=h\det J_c\). The earlier continuous or RK4 Hopf
  threshold is not automatically this implicit cell's threshold.
- Endpoint implicit Euler is a different finite-step model from the
  frozen RK4 network. This package does not import that network's
  qualification, trained parameters, or performance claims.

The contribution of this package is the explicit bridge from supplied
two-channel internal coordinates to finite boundary logits and drives,
together with a globally unique implicit update, its exact mathematical
pullback, and a complete conditional realization budget.
