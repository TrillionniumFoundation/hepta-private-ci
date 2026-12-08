# Finite-horizon Frechet differentiability of the positive-delay population

## 1. The precise claim

Fix a finite horizon T, finitely many populations, positive D_i, positive
refractory durations d_i, a positive transmission delay delta, and fixed
geometry ell_i < u_i < a_i < L_i. Keep D, both delays and all geometry fixed
throughout this result. Let the model be

\[
\tau_i q_i'=\beta_i+\sum_j B_{ij}b_j+
 \sum_j W_{ij}\widetilde J_j(t-\delta)-b_i+f_i(t),
\quad b_i=\mathcal B_i(q_i),
\tag{F1}
\]

\[
p_{i,t}=D_i p_{i,yy}+\widetilde J_i(t-d_i)\delta_{a_i},\quad
p_i(t,b_i(t))=0,\quad p_{i,y}(t,L_i)=0,\quad
J_i=D_i p_{i,y}(t,b_i(t)+),
\tag{F2}
\]

where tilde J extends J by its specified initial history. The guard is
mathcal B(q)=ell+(u-ell)*sigmoid(q). The external controller forcing f is
continuous on [0,T]. Controller coefficients beta,B,W are finite and tau_i>0.

**Theorem.** In the compatible data chart below, the full finite-time solution
map is continuously Frechet differentiable into

\[
q,b\in C^1([0,T])^n,\qquad J\in C([0,T])^n,
\]

\[
\widetilde p_i\in C([0,T];L^1([\ell_i,L_i])),\qquad
\rho_i\in C([0,T]\times[0,d_i]).
\tag{F3}
\]

Here tilde p denotes the physical density extended by zero below the moving
absorbing boundary, and rho is the refractory age density. The derivative
acts on the initial coordinate, compatible initial density/history, continuous
forcing, beta,B,W and tau. Its norm is finite locally around any admitted base
data at fixed T and fixed positive delays. No uniform bound as T tends to
infinity or delta tends to zero is asserted.

This is a differentiability result for the continuum population, not merely
for a finite-volume discretization. It does not make individual particle
hitting times everywhere differentiable, supply a finite-dimensional closure,
or select a differentiable steady branch through a fold.

## 2. Data chart, compatibility and topology

Set H=max(delta,d_1,...,d_n). For population i write b_i^0=mathcal B_i(q_i^0),
Z_i^0=L_i-b_i^0, and use an initial **reference mass density** R_i^0(x) on
0<=x<=1:

\[
p_i^0(b_i^0+Z_i^0x)=R_i^0(x)/Z_i^0.
\tag{F4}
\]

Take a fixed finite partition of [0,1]. R^0 is continuous across its partition
points and C1 on each closed piece, with R^0(0)=0 and (R^0)'(1)=0. Its norm
is the maximum of the C1 norms on the pieces. This is a Banach space with
bounded one-sided endpoint traces; a fixed interior derivative jump is
allowed. The first and last pieces have positive length. This stronger,
explicit topology is used for differentiation; arbitrary L1 initial laws
are not included in this claim.

The compatible history condition is

\[
\eta_i(0)=D_i(R_i^0)'(0)/(Z_i^0)^2.
\tag{F5}
\]

A convenient open signed chart takes q^0,R^0 and a continuous history
hat eta_i on [-H,0] with hat eta_i(0)=0 as independent coordinates, and defines

\[
\eta_i(s)=\widehat\eta_i(s)+D_i(R_i^0)'(0)/(Z_i^0)^2.
\tag{F6}
\]

The other input spaces are C([0,T])^n for f and Euclidean spaces for beta,B,W,
and positive tau. Use the sum of these norms and the displayed initial norms.
Physical initial states are the nonnegative members satisfying

\[
\int_0^1R_i^0(x)\,dx+\int_{-d_i}^0\eta_i(s)\,ds=1.
\tag{F7}
\]

The nonnegative cone has a boundary, so an ordinary Frechet derivative should
not be asserted merely by pretending it is open. We first extend the heat-
potential and method-of-steps construction to signed compatible data in the
open chart, then restrict that differentiable map to physical families.
The absolute-value estimates used for finite-time existence do not require
positivity. The additional unit-mass condition is a smooth constraint in
this chart; a history perturbation supported inside (-d_i,0) shows that its
derivative has full scalar rank. Positivity and mass preservation of the
physical solutions remain those of the preceding existence theorem.

For an initial variation k_i=delta R_i^0, xi_i^0=delta q_i^0, set
h_i^0=mathcal B_i'(q_i^0)xi_i^0. The compatibility tangent is explicitly

\[
\delta\eta_i(0)
 ={D_i k_i'(0)\over(Z_i^0)^2}
 +{2D_i(R_i^0)'(0)h_i^0\over(Z_i^0)^3}.
\tag{F8}
\]

For normalized physical variations, also require
integral k_i + integral_{-d_i}^0 delta eta_i=0. An independent arbitrary
perturbation of eta(0) that violates (F8) is outside this chart.

## 3. Reflected Volterra representation

Suppress i and put

\[
G_D(v,z)={e^{-z^2/(4Dv)}\over\sqrt{4\pi Dv}},\qquad
N_D(v;y,z)=G_D(v,y-z)+G_D(v,y+z-2L).
\]

Let z_0(x)=b^0+Z^0x and F(t)=tilde J(t-d). For a prescribed C1 boundary b,

\[
A(t,y)=\int_0^1 N_D(t;y,z_0(x))R^0(x)\,dx
       +\int_0^t N_D(t-s;y,a)F(s)\,ds,
\]

\[
p(t,y)=A(t,y)-\int_0^tN_D(t-s;y,b(s))J(s)\,ds.
\tag{F9}
\]

The jump relation and exterior-energy argument proved in
`../transmission_delayed_guard/THEORY.md` give

\[
J=g_b+\mathcal K_bJ,\qquad
g_b(t)=2D A_y(t,b(t)),\quad
(\mathcal K_bJ)(t)=\int_0^tK_b(t,s)J(s)\,ds,
\tag{F10}
\]

\[
K_b(t,s)=F_D(v,z)+F_D(v,r),\quad
F_D(v,x)={x\over v}G_D(v,x),\quad
v=t-s,\ z=b(t)-b(s),\ r=b(t)+b(s)-2L.
\tag{F11}
\]

In this section F_D is the kernel function; F(t) without its subscript is
the reset source rate. This representation is valid for signed as well as
nonnegative data. The preceding construction bounds |K| by c/sqrt(v) and
gives a bounded Volterra inverse R_b=(I-mathcal K_b)^(-1) on C[0,T], with

\[
\|R_b\|\le E_{1/2}(c\sqrt{\pi T}).
\tag{F12}
\]

All constants below may depend on the fixed T, geometry, D and a bounded
C1 neighborhood of the base boundary. No contraction constant below one is
required for this Volterra inverse.

## 4. The shape derivative of the singular kernel

For a boundary variation h in C1[0,T],

\[
DK_b[h](t,s)=F_{D,x}(v,z)[h(t)-h(s)]
             +F_{D,x}(v,r)[h(t)+h(s)],
\tag{F13}
\]

\[
F_{D,x}(v,x)={G_D(v,x)\over v}
 \left(1-{x^2\over2Dv}\right).
\]

The direct derivative contains a nominal v^(-3/2) factor. It is multiplied
by the **difference** h(t)-h(s), whose absolute value is at most
v*||h'||_infinity. Thus it remains a weak v^(-1/2) kernel. In fact
|(1-2u)e^(-u)|<=1 for u>=0 gives

\[
\sqrt v\,|F_{D,x}(v,z)[h(t)-h(s)]|
 \le {\|h'\|_\infty\over\sqrt{4\pi D}}.
\tag{F14}
\]

For the image term |r|>=2Z_min with Z_min=L-u>0. Since
u e^(-u)<=1/e and u^2e^(-u)<=4/e^2,

\[
\sqrt v\,|F_{D,x}(v,r)|
 \le {D\over Z_{\min}^2\sqrt{4\pi D}}
            (1/e+8/e^2).
\tag{F15}
\]

Multiplying this by 2||h||_infinity gives a uniform weighted-kernel norm
bound for the second term. The reflected endpoint adds no uncancelled
short-time singularity because its distance is uniformly positive.

These are derivative bounds, not just formal pointwise differentiation. For
the remainder, F_{D,xx} is

\[
F_{D,xx}(v,x)={x\over2Dv^2}G_D(v,x)
                 \left({x^2\over2Dv}-3\right).
\]

Gaussian scaling bounds sup_x |F_{D,xx}(v,x)| by C_D v^(-2).
Each direct shape increment contributes a factor at most v||h'||, so its
quadratic Taylor remainder is uniformly bounded in the weighted norm
sup sqrt(v)|kernel| by C_T||h'||^2. The image remainder has the same property
using the positive image gap. Mixed nearby curves retain these bounds.
Consequently b -> mathcal K_b is C1 in operator norm C1 -> L(C,C), since a
weighted-kernel norm epsilon gives operator norm at most 2sqrt(T)*epsilon.

The weighted derivative has diagonal limit h'(t)/sqrt(4*pi*D); the image
limit is zero. Splitting the direct difference into two separate integrals
with h(t) and h(s) would destroy the cancellation and is not an admissible
adjoint or bound.

## 5. Initial shape and the t=0 cancellation

For t>0, differentiating the initial part of g in (F10) gives

\[
\begin{aligned}
\dot g_{\rm init}(t)
={}&2D\int_0^1 N_y(t;b(t),z_0(x))k(x)\,dx\\
 &+2D\int_0^1
 [N_{yy}(t;b(t),z_0(x))h(t)
   +N_{yz}(t;b(t),z_0(x))h^0(1-x)]R^0(x)\,dx.
\end{aligned}
\tag{F16}
\]

The second line contains both the current evaluation-point variation and
the initial physical-coordinate variation. Estimating them separately by
an uncancelled 1/sqrt(t) term would not establish a derivative in C[0,T].
The direct Gaussian argument is b(t)-z_0(x). Its actual shape increment is

\[
h(t)-h^0(1-x)=[h(t)-h^0]+h^0x.
\tag{F17}
\]

Here |h(t)-h^0|<=t||h'||, while R^0(0)=0 implies
|R^0(x)|<=||R^0{}'||_infinity*x. Both vanishing factors are essential.

For completeness, Gaussian scaling gives the following elementary estimate.
If Delta(t)=b(t)-b^0 and |Delta(t)|<=Mt, then for nonnegative integers k,m,

\[
\int_0^1|\partial_z^kG_D(t,\Delta(t)-Z^0x)|x^m dx
 \le C_{k,m}t^{(m-k)/2},\quad 0<t\le T.
\tag{F18}
\]

To see this, substitute x=sqrt(t)*v/Z^0. Gaussian derivatives are a Hermite
polynomial times t^(-(k+1)/2) and a Gaussian; Delta(t)/sqrt(t) stays in the
compact interval [-M sqrt(T),M sqrt(T)]. The remaining weighted Gaussian
integrals over v>=0 are bounded uniformly, and Z^0 stays bounded away from
zero. This proves (F18) directly.

Applying (F18) to the two terms in (F17), the first shape derivative is bounded
by C||R^0{}'||[sqrt(t)||h'||+|h^0|]. Its quadratic remainder uses
G_D''' and the square of (F17). The pairs (k,m)=(3,1),(3,3) give the uniform
bound C||R^0{}'||[t||h'||^2+|h^0|^2]. The mixed initial-profile/shape term is
bounded by C||k||_(piecewise C1)||h||_(C1). The reflected initial image is
uniformly separated from b(t) by at least L-u and has ordinary bounded
derivatives, including at t=0.

The one-sided expansion R^0(x)=R^0{}'(0)x+o(x), together with (F17), gives
the continuous endpoint trace

\[
\dot g_{\rm init}(0)
 ={Dk'(0)\over(Z^0)^2}
 +{2D R^0{}'(0)h^0\over(Z^0)^3}.
\tag{F19}
\]

The same trace for g itself is D R^0{}'(0)/(Z^0)^2. One may check the second
coefficient from integral_0^infinity G_D''(t,z)z^2 dz=1. Thus (F19) is exactly
the compatible history tangent (F8), not a new arbitrary endpoint condition.
The uniform Taylor remainder bounds prove Frechet differentiability of the
initial forcing as a map into C[0,T], including varying q^0.

## 6. Source term and complete flux tangent

The reset remains at its fixed absolute position a. Both distances from the
absorbing boundary to a and its image are bounded away from zero. Therefore
the time integrals of every fixed finite spatial derivative of N at (b(t),a)
are locally uniformly finite. This follows directly by integrating a power
of v^(-1) times exp(-gamma^2/(C v)) near v=0, with gamma=a-u>0.

For source variation dot F, the source part of g has derivative

\[
\dot g_{\rm src}(t)=2D\int_0^t
 [N_y(t-s;b(t),a)\dot F(s)
   +N_{yy}(t-s;b(t),a)h(t)F(s)]ds.
\tag{F20}
\]

It has zero trace at t=0. Its Taylor remainder in the C norm is quadratic
in ||h||_infinity+||dot F||_infinity on bounded neighborhoods, by the same
gap and the next spatial Gaussian derivative. Combining sections 4-6 shows
that (b,R^0,F) -> g and b -> mathcal K are C1 in their specified norms.

The inverse identity for bounded operators, or the Volterra resolvent series,
then gives the unique complete flux tangent

\[
j=R_b[\dot g_{\rm init}+\dot g_{\rm src}+DK_b[h]J],
\qquad \dot F(t)=\widetilde j(t-d).
\tag{F21}
\]

The extended tangent tilde j equals delta eta at negative times. At zero,
j(0)=(F19)=delta eta(0). A useful local estimate is

\[
\|j\|_C\le \|R_b\|
\left[C_0(\|k\|_{C^1_{\rm pw}}+\|h\|_{C^1})
 +C_1\|\dot F\|_C
 +2\sqrt T C_2\|J\|_C\|h\|_{C^1}\right],
\tag{F22}
\]

with finite constants on a bounded admissible neighborhood. The result is a
bounded linear derivative with a uniform little-o remainder in the input
norm; it is stronger than a directional or pointwise Gateaux calculation.

## 7. Coupled controller tangent and finite method of steps

Let xi=delta q and h_i=m_i xi_i, where m_i=mathcal B_i'(q_i). Differentiate
the controller without omitting the time-scale term:

\[
\begin{aligned}
\tau_i\xi_i'={}&\dot\beta_i+\sum_j\dot B_{ij}b_j
             +\sum_j B_{ij}h_j-h_i\\
 &+\sum_j\dot W_{ij}\widetilde J_j(t-\delta)
             +\sum_j W_{ij}\widetilde j_j(t-\delta)
             +\dot f_i(t)-\dot\tau_i q_i'(t),\qquad
\xi_i(0)=\dot q_i^0.
\end{aligned}
\tag{F23}
\]

Put h_step=min(delta,d_1,...,d_n)>0. On each time slab of that fixed length,
the delayed flux and delayed tangent are known from histories or preceding
slabs. The controller is a smooth globally Lipschitz ODE in q on that slab.
Its solution map from continuous forcing and finite parameters to C1 q is
C1: subtract its integral equations, use Gronwall, and then use the bounded
second derivatives of the sigmoid and the locally positive tau to bound the
Taylor remainder. Equation (F23) is its unique linear variational equation.

Once b and h on the slab are known, the reset source and its tangent are also
known, since h_step<=d_i. Equation (F21) gives J and j through the end of the
slab. One can use the global heat-potential formula from time zero on every
slab. This is useful: no unproved preservation of a C1 *density tangent*
at an intermediate reset kink is needed to restart a differentiation theorem.
The past portions agree by uniqueness. The initial compatibility and (F8)
make the histories, fluxes and their tangents continuous at the joins.

There are finitely many such slabs at fixed T. This is a finite composition
of C1 maps. On each slab an ODE bound followed by (F22) gives a finite local
derivative constant. Recursively it has the form C_(k+1)<=A_k(1+C_k), with
finite A_k on a bounded neighborhood of the base solution. This proves both
the Frechet assertion and finite derivative norm for q,b,J on [0,T]. The
preceding existence theorem supplies uniform finite base-solution bounds
in that neighborhood; its absolute-value estimates also cover the signed
extension needed for the open chart.

Nothing in this argument controls these constants uniformly as h_step tends
to zero, the number of slabs tends to infinity, or T grows. In particular it
cannot be passed to the instantaneous-feedback model by setting delta=0.
Nor does finite-time differentiability remove the known divergence of an
implicit *stationary* branch derivative at a fold.

## 8. Full density and refractory derivative in the admitted norms

At fixed physical y, differentiating (F9) gives the Eulerian tangent

\[
\begin{aligned}
v(t,y)={}&\int_0^1 N(t;y,z_0(x))k(x)dx
  +h^0\int_0^1N_z(t;y,z_0(x))(1-x)R^0(x)dx\\
 &+\int_0^tN(t-s;y,a)\widetilde j(s-d)ds
  -\int_0^tN(t-s;y,b(s))j(s)ds\\
 &-\int_0^tN_z(t-s;y,b(s))h(s)J(s)ds.
\end{aligned}
\tag{F24}
\]

At t=0 this is the zero-extended L1 derivative of (F4). In the initial active
interval its expression is

\[
v^0(y)={k(x)\over Z^0}
       +{h^0\over(Z^0)^2}[R^0(x)-(1-x)R^0{}'(x)],
\qquad x=(y-b^0)/Z^0.
\tag{F25}
\]

There is no initial boundary delta: R^0(0)=0. The elementary change-of-variable
map (b^0,R^0)->zero-extended p^0 is C1 into L1. This follows from L1 continuity
of translations of the piecewise bounded derivative; the thin interval swept
by the initial boundary contributes O(|h^0|^2) because p^0 vanishes there.
The reflected heat semigroup is L1 bounded uniformly in time, so this initial
derivative holds in C([0,T];L1), including t=0.

For the source and sink terms, N has bounded L1 norm and
||N_z(v;.,z)||_1<=C_D v^(-1/2). The last integral in (F24) is therefore a
bounded L1 derivative, continuous in time. A naive quadratic estimate using
||N_zz||_1<=C_D/v would have a divergent integral at zero. To justify the
Frechet remainder correctly, split v at epsilon^2 for a boundary increment
of C norm at most epsilon. On the short interval use the first-derivative
bound, obtaining O(epsilon^2). On the remaining interval use the second-
derivative Taylor bound, obtaining O(epsilon^2 log(1/epsilon)). Both are
o(epsilon), uniformly for t<=T. Mixed flux/boundary increments are quadratic.
The same split proves operator-norm continuity of the first derivative.
Thus (F24) is a genuine Frechet derivative in the physical C_t L1 norm.

The refractory derivative is especially simple:

\[
\dot\rho_i(t,v)=\widetilde j_i(t-v),\qquad 0\le v\le d_i.
\tag{F26}
\]

The compatibility tangent makes this continuous across t=v. Fixed delays are
essential here: no derivative of a translation with respect to its delay is
claimed for merely continuous histories.

One must not upgrade (F24) to a uniform spatial derivative statement.
At the moving absorbing boundary its interior trace is typically
v(t,b(t)+)=-h(t)J(t)/D, whereas the exterior tangent is zero. Also, an ALE
coordinate pulls a fixed physical reset kink to a moving reference location.
Translations of such kinks need not be differentiable in C or W1-infinity.
The theorem deliberately uses the common physical L1 space in (F3), not one
of those stronger spaces.

## 9. Consequence for smooth population readouts

For a bounded smooth frozen-parameter readout phi(y,b) with locally bounded
phi_b, the physical population output

\[
Y(t)=\int_{\ell}^{L}\phi(y,b(t))\widetilde p(t,y)dy
\]

has derivative

\[
\dot Y(t)=\int_{\ell}^{L}
 [\phi(y,b(t))v(t,y)+\phi_b(y,b(t))h(t)\widetilde p(t,y)]dy.
\tag{F27}
\]

An arbitrary smooth extension of phi below b may be used; the physical density
vanishes there. The analytic C/h channels satisfy this local readout condition
on a fixed compact geometry when their fixed parameters are admitted. Their
readout derivatives can therefore be chained with the continuum tangent.
This still calls them frozen-parameter readouts, not the true nonstationary
future reward value under a changing boundary.

A differentiable scalar objective built from finitely many such readouts,
q, and bounded continuous integrals of flux has a bounded first derivative
by the chain rule. This supports continuous-model credit assignment in the
stated finite-time function spaces. It establishes neither a favorable
gradient condition number nor an efficient finite-state implementation.

## 10. A precisely scoped continuous adjoint block

The forward theorem and complete tangent above do not require a formal PDE
adjoint with unspecified boundary terms. A useful exact reverse block is
available for the prescribed-b, prescribed-F Volterra subproblem. For a
continuous weight a(t), let L=integral_0^T a(t)J(t)dt. Define lambda by

\[
\lambda(s)=a(s)+\int_s^T K_b(t,s)\lambda(t)dt.
\tag{F28}
\]

Time reversal turns this into a weakly singular Volterra equation of the
same class, hence it has a unique continuous solution. Fubini is justified
by (F14)-(F15), and

\[
\dot L=\int_0^T\lambda(t)\dot g(t)dt
 +\int_0^T\int_0^t\lambda(t)DK_b[h](t,s)J(s)\,ds\,dt.
\tag{F29}
\]

This is a bounded dual action on C1 boundary directions, the specified initial
profile space and continuous source directions. In its direct-kernel term
the difference h(t)-h(s) must remain intact, or be written as
integral_s^t h'(r)dr before a further Fubini rearrangement. Integrating its
two pieces separately would create a false divergent adjoint coefficient.

(F28)-(F29) are an adjoint for that linear block. A full closed-loop reverse
implementation must also transpose the controller ODE, the finite method of
steps, and both history shifts; this directory does not advertise (F28) alone
as that implementation. Bounded adjoints of those composed Frechet maps exist
on their Banach duals, but no claim about an unevaluated strong-form PDE
adjoint or its numerical performance is needed for the present theorem.

## 11. Prior work and novelty boundary

Differentiability of boundary-crossing functionals is established prior work.
Liang and Borovkov, *On time-dependent boundary crossing probabilities of
diffusion processes as differentiable functionals of the boundary*,
[arXiv:2401.16787v3](https://arxiv.org/pdf/2401.16787), Theorems 3-4 on printed
p. 8, treat Gateaux derivatives and Cameron--Martin Frechet derivatives of
non-crossing probabilities. The published article is in *Stochastic Processes
and their Applications* 190 (2025), 104742,
[DOI](https://doi.org/10.1016/j.spa.2025.104742). Those are different outputs,
norms and boundary assumptions; their theorem is not silently substituted
for the coupled reflected/reset model or for uniform flux differentiability.

Lee, *First Passage Time Densities through Holder curves*, ALEA 15 (2018),
837-849, [publisher PDF](https://alea.math.cnrs.fr/articles/v15/15-31.pdf),
Lemma 2.5 equation (2.4), provides the underlying local single-layer jump
identity used by the preceding existence construction. The positive-delay
neural global-existence idea also predates this work, as documented in that
construction.

The contribution here is the explicit model-specific differentiability chain:
initial mass-coordinate and history compatibility, both direct and reflected
shape terms, their uniform remainders at time zero and the diagonal, positive-
delay composition, and a complete density derivative in a norm that admits
the moving boundary. It is not a claim to have invented boundary derivatives,
continuous adjoints, delay equations or backpropagation.
