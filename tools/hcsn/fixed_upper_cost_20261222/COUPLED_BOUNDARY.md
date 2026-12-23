# A coupled fixed-wall boundary layer with exact implicit gradients

**Status:** a real-arithmetic theorem with a small executable
[NumPy coupled reference](coupled.py) and
[independently converged finite-difference qualification](qualify_coupled.py).
The [local receipt](COUPLED_QUALIFICATION.json) records stopped, active and
contact checks, actual input/coupling gradients, residuals and scalar solve
counts. There is no training result or recurrent-flow experiment. The new
coupling algebra uses NumPy; the unchanged scalar inverse retains its existing
SciPy/mpmath dependencies. The construction uses the scalar family
implemented in [fixed_upper.py](fixed_upper.py), proved in
[BOUNDARY_COST_SENSITIVITY.md](../reflected_network_20261221/BOUNDARY_COST_SENSITIVITY.md)
and [GLOBAL_COST_RANGE.md](../reflected_network_20261221/GLOBAL_COST_RANGE.md).
The existing [network derivative theorem](../reflected_network_20261221/TRAINABILITY.md)
and [drive-residual bound](../reflected_comparison_20261221/DRIVE_RESIDUAL_PROPAGATION.md)
use fixed interval length; they do not prove the fixed physical wall result
below. The construction is a new neural use of the repository's reflected
delayed-intervention model, not a neural-network theorem of He–Xiong (2012).

All physical constants and cost-box endpoints below are fixed. Trainable
quantities are encoder, coupling and readout weights. Differentiating learned
physical constants would require additional scalar partial derivatives.

## 1. Scalar fields and contact derivatives

For each cell fix `D>0, r>0, Q>0, tau>0, mu in R, R<H`. Write
`delta=exp(-r*tau)` and `eta=1-delta`. Choose a finite cost interval

\[
J=[\underline K,\overline K],\qquad
\max(0,K_{\min})<\underline K<\overline K<\infty.
\tag{1}
\]

The stationary compatible-cost function has a unique inverse
`b=beta(K)<R`. Let `L=H-b`, `C_b(x)=V_b(x)-I_H(b)`, and let `h_b` be the
discounted hitting transform. Extend `C_b=0` and `h_b=1` for `x<=b`.
All derivatives in this note hold physical `x` and `H` fixed. Define

\[
\kappa(L)=\partial_{xx}C_b(b+)>0,\quad
\ell(L)=-\partial_xh_b(b+)>0,\quad a=\kappa/\ell,\quad
d=1-\delta h_b(R)>0.
\]

The scalar shape identities give

\[
K_H'(b)=-ad,\qquad \beta'(K)=-\frac1{ad},\qquad
\partial_K C_b(x)=\frac{1-h_b(x)}d.
\tag{2}
\]

The two analytic features and an optional boundary message are

\[
N(K)=C_b(H),\qquad c(x,K)=C_b(x)/N(K),
\]
\[
\psi(x,K)=2h_b(x)-h_b(x)^2,\quad
e(K)=1-\delta\psi(R,K),\quad
\mathcal A(K)=\eta/e(K),\quad P(x,K)=\mathcal A(K)\psi(x,K),
\]
\[
m(x,K)=\frac{x-\beta(K)}{H-\beta(K)}.
\tag{3}
\]

`m` is a signed normalized safety margin, not a third physical value channel.
Set its coupling weights to zero for a strictly two-channel layer. Keep the
negative margin; replacing it by `max(m,0)` creates a derivative kink.
Both `c` and `P` lie in `[0,1]`. Risk `P` is the specified discounted source
observable: in continuation,
`(r-L_generator)psi = r*h^2 + 2*D*(h_x)^2`, and
`P(b)=eta+delta*P(R)`. It is neither a default probability nor a vanilla put.

For `x>b`, write `h=h_b(x)`, `q=partial_x C_b(x)`. Then

\[
h_K=-\ell h/(ad),\qquad
\psi_K=2(1-h)h_K,\qquad
\mathcal A_K=\mathcal A\delta\psi_K(R)/e,
\]
\[
c_K=\frac{(1-h)-c(1-h_b(H))}{dN},\quad c_x=q/N,
\]
\[
P_K=\mathcal A_K\psi+\mathcal A\psi_K,\quad
P_x=2\mathcal A(1-h)h_x,\quad
m_K=\frac{H-x}{L^2ad},\quad m_x=1/L.
\tag{4}
\]

The term containing `h_b(H)` differentiates the moving normalization `N`.
For `x<=b`, use `c_K=c_x=0`, `psi_K=0`, `P_K=A_K`, and `P_x=0`.
In particular, stopped Risk still depends on cost through its amplitude.
These derivatives match the continuation traces at `x=b`: smooth pasting
makes `q=0`, and `1-h=0` removes the hitting-transform derivative jump.
Thus `(c,P,m)` is jointly **C1 in `(x,K)`**, including moving contact, and
piecewise C2. The raw extended `h` itself is not C1 there. First-order BP
below uses the C1 features; it does not assume a contact Hessian exists.

## 2. Explicit bounds from two endpoint fields

Fix a finite physical input range `x in [x_lo,H]`, with `x_lo<H`. Define

\[
b^-=\beta(\overline K),\quad b^+=\beta(\underline K),\quad
L_{\min}=H-b^+,\quad L_{\max}=H-b^-.
\]

The following constants require only endpoint scalar fields, rather than a
sampled supremum over costs:

\[
a_* =\frac{\kappa(L_{\min})}{\ell(L_{\max})},\quad
h_R^+=h_{b^+}(R),\quad h_H^-=h_{b^-}(H),
\]
\[
d_*=1-\delta h_R^+,\quad
e_*=\eta+\delta(1-h_R^+)^2,\quad
B=\frac1{a_*d_*},\quad N_*=C_{b^+}(H),\quad
A_*=\frac\eta{e_*},\quad G_\psi=\frac{\ell(L_{\max})B}{2}.
\tag{5}
\]

All are finite and positive. Let `k_-<0` be the negative root of
`D*k^2+mu*k-r=0`. Uniform bounds `|phi_K^alpha|<=L_alpha` and
`|phi_x^alpha|<=M_alpha` on the whole rectangle are:

| Feature `phi^alpha` | Cost bound `L_alpha` | Spatial bound `M_alpha` |
| --- | --- | --- |
| Normalized Call `c` | `(1-h_H^-)/(d_* N_*)` | `Q/(r N_*)` |
| Risk `P` | `A_* G_psi (1+delta/e_*)` | `A_* abs(k_-)/2` |
| Optional signed margin `m` | `(H-x_lo) B/L_min^2` | `1/L_min` |

Also `|beta'(K)|<=B`.

**Proof of the bounds.** The derivative `q(y;L)` solves
`(r-mu*d_y-D*d_yy)q=Q` with zero Dirichlet endpoints, so
`0<q<Q/r` in the interior. Enlarging `L` increases `q` on the shorter
interval: their difference solves the homogeneous equation, has value zero
at zero and positive value at the shorter upper endpoint. The maximum
principle and the lower-end Hopf derivative give increasing `kappa(L)`.
With `p=k_+>0`, `s=-k_->0`, and `z=exp(-(p+s)L)`,

\[
\ell(L)=\frac{ps(1-z)}{p+sz}
\]

is increasing in `L`. Therefore `a>=a_*`; no monotonicity of `a` is assumed.
The identity `partial_b h_b(x)=ell*h_b(x)` on the common continuation
domain gives the stated extrema of `h_b(R)` and `h_b(H)`.
Equation (2) gives `N_K=(1-h_b(H))/d>0`, hence `N>=N_*`.
These facts prove (5) bounds `d,e,a,N,A,|beta'|` in the needed directions.

For Call, both terms `(1-h)` and `c*(1-h_b(H))` in (4) belong to
`[0,1-h_b(H)]`; their difference needs no extra factor of two.
For Risk, `2*h*(1-h)<=1/2` gives `|psi_K|<=G_psi`, while
`|A_K|<=A_* delta G_psi/e_*` includes the amplitude derivative.
The positive two-exponential formula for `h` gives
`0<=-h_x<=abs(k_-)*h`; hence `|psi_x|<=abs(k_-)/2`.
The remaining bounds follow directly from (4). This also covers the stopped
branch and the matching first derivatives at contact. ∎

## 3. An input-dependent coupled boundary equation

For `n` cells use their individual constants and cost intervals (1).
Let `u` be the external input, `s in R^n` a recurrent state, and `sigma`
the logistic function. One smooth physical encoder is

\[
x_i(s,u)=x_{{\rm lo},i}+(H_i-x_{{\rm lo},i})
\sigma(s_i+(Eu)_i+\xi_i),\quad
|x_s|\le X:=\operatorname{diag}((H_i-x_{{\rm lo},i})/4).
\tag{6}
\]

All matrix inequalities with absolute values are entrywise. This diagonal
`X` uses the displayed coordinatewise state encoder; for a more general
encoder replace it by a proved nonnegative matrix bounding `|x_s|`.
Define vectors `phi^alpha_j=phi^alpha_j(x_j,K_j)` and

\[
T_i(K;s,u)=\underline K_i+\Delta_i\sigma(z_i),\quad
\Delta_i=\overline K_i-\underline K_i,
\]
\[
z=Uu+Vs+c_0+\sum_\alpha W^\alpha\phi^\alpha(K,x(s,u)).
\tag{7}
\]

The sum is over Call and Risk, optionally including the margin. Write
`D_L^alpha=diag(L_alpha,j)` and `D_M^alpha=diag(M_alpha,j)`.

**Theorem 1 — unique coupled boundary and exact first derivatives.** If

\[
\overline G=\operatorname{diag}(\Delta_i/4)
\sum_\alpha |W^\alpha|D_L^\alpha,\qquad
\rho:=\|\overline G\|_\infty<1,
\tag{8}
\]

then (7) has exactly one fixed point in the product cost box for every
finite `s,u`. Its boundaries `b_i=beta_i(K_i)` are unique in the associated
boundary box. This map is C1 in inputs, state and weights, including contact.

**Proof.** Logistic maps the closed box into its interior, and (4)-(5)
bound the cost Jacobian by `overline G`. Thus `T` is a contraction in the
infinity norm on a complete box. Banach's theorem gives existence,
uniqueness and convergence of simultaneous Picard iteration. Since the
features are C1, the implicit-function theorem applies to `K-T(K)=0`:

\[
S=\operatorname{diag}(\Delta_i\sigma'(z_i)),\quad
D_K^\alpha=\operatorname{diag}(\phi^\alpha_{K,i}),\quad
G=T_K=S\sum_\alpha W^\alpha D_K^\alpha,
\]
\[
\|(I-G)^{-1}\|_\infty\le\frac1{1-\rho}.
\tag{9}
\]

For the boundary residual
`F(b)=K_H(b)-T(K_H(b);s,u)`, this gives the explicit factorization

\[
F_b=(I-G)\operatorname{diag}(K_{H,i}'(b_i)),\qquad
F_b^{-1}=\operatorname{diag}(\beta_i')\,(I-G)^{-1}.
\tag{10}
\]

The diagonal factors never vanish by (2). This proves the boundary statement
without assuming iteration directly in unscaled boundaries is contractive. ∎

Condition (8) admits a smooth trainable parameterization. Choose fixed
`0<rho_i<1` and nonnegative allocations `omega^alpha_ij` summing to one
over `(alpha,j)` in each row. Set

\[
W^\alpha_{ij}
=\frac{4\rho_i\omega^\alpha_{ij}}{\Delta_i L_{\alpha,j}}
\tanh\Theta^\alpha_{ij}.
\tag{11}
\]

Then (8) holds uniformly with `rho<=max_i rho_i`, throughout training,
without a hard clipping or projection step. Signed nonzero coupling and
self-coupling are allowed. The sign or magnitude of these weights must
define any proposed restoring or regenerative force; the names of the
scalar fields alone do not establish that interpretation.

For `K_hat` inside the declared cost box, an exact residual
`epsilon=||K_hat-T(K_hat)||_infinity` implies

\[
\|K_{\rm hat}-K^*\|_\infty\le\frac\epsilon{1-\rho},\qquad
\|b(K_{\rm hat})-b(K^*)\|_\infty
\le\frac{B_{\max}\epsilon}{1-\rho}.
\tag{12}
\]

A computed residual must include the error in evaluating `T` before using
this bound. The scalar implementation's representability checks remain
necessary; a real-arithmetic existence theorem does not override a rejected
floating-point scalar solve.

## 4. Implicit BP without retaining fixed-point iterations

At the solution let output cotangents be `bar_b` and `bar_phi^alpha`.
Let `q_K^direct` denote any direct loss partial with respect to `K`, and form

\[
q_K=q_K^{\rm direct}+\operatorname{diag}(\beta_i')\,\bar b
       +\sum_\alpha D_K^\alpha\bar\phi^\alpha,
\qquad (I-G)^T v=q_K,\qquad \zeta=Sv.
\tag{13}
\]

This is one transposed linear solve. With
`D_x^alpha=diag(phi_x,i^alpha)`, the VJP is

\[
\bar W^\alpha=\zeta(\phi^\alpha)^T,\quad
\bar U=\zeta u^T,\quad \bar V=\zeta s^T,\quad \bar c_0=\zeta,
\]
\[
\bar x=\sum_\alpha D_x^\alpha
   [\bar\phi^\alpha+(W^\alpha)^T\zeta],\quad
\bar s=V^T\zeta+x_s^T\bar x,\quad
\bar u=U^T\zeta+x_u^T\bar x.
\tag{14}
\]

Add direct loss partials, then chain through (6) and (11) for raw parameters.
For a general parameter `theta`, the equivalent forward derivative is
`K_theta=(I-G)^(-1) T_theta`, holding `K` fixed in `T_theta`.
Equation (13) differentiates the mathematical equilibrium, not scalar
Brent iterations, ULP choices, precision fallback or float rounding. At a
fixed `G`, an adjoint residual `r_v` bounds its solve error by
`||v_hat-v||_1<=||r_v||_1/(1-rho)`. Forward and adjoint tolerances must be
reported. Using (13) at an incompletely solved equilibrium gives an
approximate VJP of the exact equilibrium map.

Dense linear algebra has a cost, and every forward fixed-point iteration
requires scalar inverses. Avoiding stored iteration graphs is a memory
property of this design, not measured training acceleration.

## 5. A recurrent flow with a quantitative stability condition

Using the same implicit layer, consider the constructed analog dynamics

\[
\dot s=-\Lambda s+B_u u+
\sum_\alpha A^\alpha\phi^\alpha(K(s,u),x(s,u)),\qquad
\Lambda=\operatorname{diag}(\lambda_i),\quad \lambda_i>0.
\tag{15}
\]

This is a chosen neural flow; it is not the scalar diffusion's probability
law or an asserted nonstationary optimal-control solution. Compute

\[
\overline B=\operatorname{diag}(\Delta_i/4)
\left(|V|+\sum_\alpha|W^\alpha|D_M^\alpha X\right),\quad
\mathcal B=(I-\overline G)^{-1}\overline B,
\]
\[
Q_s^\alpha=D_L^\alpha\mathcal B+D_M^\alpha X,\quad
\overline R=\sum_\alpha|A^\alpha|Q_s^\alpha.
\tag{16}
\]

**Theorem 2 — same-input recurrent stability.** Suppose (8) holds and

\[
\nu:=\min_i\left(\lambda_i-\sum_j\overline R_{ij}\right)>0.
\tag{17}
\]

For bounded piecewise-continuous inputs, (15) has global solutions and any
two solutions with the same input obey

\[
\|s(t)-\widetilde s(t)\|_\infty
\le e^{-\nu t}\|s(0)-\widetilde s(0)\|_\infty.
\tag{18}
\]

**Proof.** The Neumann series and `|G|<=overline G` imply
`|K_s|<=mathcal B`, hence `|phi_s^alpha|<=Q_s^alpha`. The infinity-norm
logarithmic norm of the vector-field Jacobian is at most `-nu`, which also
follows directly by taking the upper Dini derivative of the maximum
coordinate difference. Gronwall gives (18). The feature maps are bounded
on their cost/physical boxes, including the signed margin, and the input
is bounded. The leak therefore prevents finite-time escape; the same
derivative bounds give global uniqueness. ∎

This contraction concerns forward trajectories under a common input, not
convergence of training loss or optimization in parameter space.

This condition can remain valid while training. In (16) replace `|W|,|V|`
by fixed nonnegative caps, using (11) and a tanh cap on `V`. Denote the
resulting fixed bounds by `Q_hat^alpha`, and let
`chi_j^alpha=sum_k Q_hat^alpha_jk>0`. Choose fixed `0<gamma_i<1` and
nonnegative allocations `omega_A^alpha_ij` summing to one per row, and set

\[
A^\alpha_{ij}=\frac{\gamma_i\lambda_i\omega_{A,ij}^\alpha}
 {\chi_j^\alpha}\tanh\Omega^\alpha_{ij}.
\tag{19}
\]

Then `sum_j Rbar_ij<=gamma_i lambda_i`, so one can use
`nu>=min_i (1-gamma_i)lambda_i` for every raw parameter value. The positive
`chi` follows from (6) and the strictly positive spatial bound for each
included feature. This exhibits a nonempty, smoothly trainable stable
parameter domain, rather than checking stability only after a weight update.

A useful discrete update integrates the leak exactly while holding the
nonlinear forcing at the old state:

\[
s^+=e^{-\Lambda\Delta t}s+
\Lambda^{-1}(I-e^{-\Lambda\Delta t})
\left[B_u u+\sum_\alpha A^\alpha\phi^\alpha(K(s,u),x(s,u))\right].
\tag{20}
\]

Its same-input Lipschitz constant is bounded by
`max_i [exp(-lambda_i dt)+(1-exp(-lambda_i dt))*sum_j Rbar_ij/lambda_i]<1`
for every `dt>0`. This is a stable frozen-forcing discretization, not an
exact time solution of the coupled nonlinear flow or an accuracy guarantee
for arbitrarily large steps.

For constant input, (17) also makes the equilibrium map obtained by dividing
the forcing by `Lambda` a contraction. There is one attracting equilibrium;
this regime cannot produce autonomous multistability or a sustained limit
cycle. Boundary crossings give smooth contact changes, not discrete spike
events. A hard reset, event count, refractory population or moving probability
grid requires its own dynamics and derivative. The existing fixed-L grid
proof cannot supply these for (15). At contact the Call and Risk spatial
derivatives both vanish; the optional signed margin retains `m_x=1/L`.

## 6. Concrete integration follow-up

A small reference is worthwhile before any training benchmark. Use three
default-physics cells, fixed `K in [0.05,0.8]`, `x_lo=-1.5`, and predeclared
nonzero nonsymmetric couplings from (11), for example with all `rho_i=0.5`.
The reference implements items 1–3 below; item 4 remains a proposed follow-up.
Run `python tools/hcsn/fixed_upper_cost_20261222/qualify_coupled.py` from the
repository root to regenerate its separate receipt.

1. Evaluate endpoint constants (5), construct the coupling budgets, and call
   the public `solve_cost` for each cell during simultaneous Picard iteration.
   Keep its original scalar residual/representability acceptance rules.
2. At convergence use the existing `db_dcost`, normalized Call cost derivative
   and Risk cost derivative. Obtain spatial partials from `call_slope/N` and
   `2*A*(1-h)*hitting_slope`; assemble (13)-(14). The current scalar API already
   supplies all required data. The margin derivatives are (4).
3. Compare an adjoint directional derivative with independent finite
   differences of the converged coupled output, including stopped, active and
   contact configurations. Contact finite differences have first-order bias
   from the piecewise second derivatives. Record forward residual, adjoint
   residual and the proven gain budget instead of treating a finite sample
   of Jacobians as a global proof.
4. If recurrent integration is included, enforce (19), use (20), and test
   same-input trajectory differences against (18) or the discrete bound.

In numerical use the constants enforcing inequalities need conservative
evaluation margins or outward enclosures. Arbitrary binary64 point estimates
are not formal upper bounds. The reference uses 1% inflation of the numerical
endpoint bounds and an additional `rho<0.8` guard, explicitly without an
interval-enclosure claim. It exposes derivatives with respect to the actual
coupling matrix `W`; a caller using (11) must also chain through its tanh.
The delivered result covers one admissible fixed-H equilibrium layer and its
implicit VJP. It includes no training run, speed comparison, recurrent-flow
experiment or native HIA lowering, and does not establish the expressive
power or practical advantage of a full spiking or multimodal network.
