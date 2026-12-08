# Positive transmission delay: a globally defined continuous-population variant

## Scope and relation to the earlier model

This note changes the model by adding a strictly positive transmission delay
delta, independently of the positive refractory duration d. It does not alter
the frozen zero-transmission-delay audio prototype. The theorem below concerns
a finite number of zero-drift diffusions, a reflecting fixed upper endpoint,
an absorbing guarded moving lower endpoint, a fixed absolute reset position,
and deterministic refractory time. It does not cover arbitrary generators,
zero transmission delay, a finite-dimensional moment closure, or an arbitrary
continuum neural network.

The construction uses the classical heat-potential jump relation and a method
of steps. Positive synaptic delay as a mechanism for obtaining global neural
population solutions is prior work; it is not claimed as new here. The present
calculation supplies the missing mixed-boundary, fixed-reset, guarded-controller
details for this particular model instead of applying a different NNLIF theorem
without checking its hypotheses.

## 1. Model and admissible initial data

There are finitely many populations i. For each one fix

\[
D_i>0,\quad \tau_i>0,\quad d_i>0,\quad
\ell_i<u_i<a_i<L_i,\quad \delta>0.
\tag{D1}
\]

All matrix entries B_ij and W_ij and all baselines beta_i are finite real
numbers. Their signs are unrestricted in this theorem. Define

\[
\mathcal B_i(q)=\ell_i+(u_i-\ell_i)\operatorname{sigmoid}(q),
\quad b_i(t)=\mathcal B_i(q_i(t)),
\quad m_i(b)={(b-\ell_i)(u_i-b)\over u_i-\ell_i}.
\]

The controller and active population equation are

\[
\tau_i\dot q_i(t)=\beta_i+\sum_jB_{ij}b_j(t)
      +\sum_jW_{ij}J_j(t-\delta)-b_i(t),
\tag{D2}
\]

\[
\partial_t p_i=D_i\partial_{yy}p_i
       +J_i(t-d_i)\delta_{a_i},\quad b_i(t)<y<L_i,
\quad p_i(t,b_i(t))=0,\quad \partial_y p_i(t,L_i)=0,
\quad J_i(t)=D_i\partial_y p_i(t,b_i(t)+).
\tag{D3}
\]

Let H=max(delta,d_1,...,d_n). Specify finite q_i(0) and nonnegative bounded
continuous flux histories eta_i on [-H,0]. Initial densities p_i^0 are
nonnegative and Lipschitz on [b_i(0),L_i], vanish at b_i(0), have a continuous
one-sided derivative near the absorbing endpoint, and obey the reflecting
compatibility condition at L_i. Piecewise C1 densities with a finite derivative
jump at a_i are admitted. Require

\[
\eta_i(0)=D_i(p_i^0)'(b_i(0)+),\qquad
\int_{b_i(0)}^{L_i}p_i^0(y)\,dy
  +\int_{-d_i}^0\eta_i(s)\,ds=1.
\tag{D4}
\]

The initial refractory-age density is rho_i^0(v)=eta_i(-v), 0<v<d_i.
Its later evolution is rho_t+rho_v=0, with rho_i(t,0)=J_i(t).
Thus the reinjection rate is exactly J_i(t-d_i), including the supplied
history before time zero. Additional history needed when delta>d_i is bounded
and nonnegative but is not counted a second time in the initial mass.

The solution class is: q and b are C1 on every finite time interval; J is
continuous and bounded on each such interval; p is a nonnegative continuous
density with a uniform W1-infinity bound on each finite moving strip, is a
distributional solution at the reset point, and solves the heat equation
classically away from that point for positive times. Its absorbing-boundary
derivative is the continuous trace J/D. No global C1 condition across the
delta reset source is asserted.

## 2. Linear moving-boundary lemma, proved with an explicit reflected kernel

Suppress the population index and consider one time slab [0,T]. Suppose b is
C1, ell<b(t)<u<a<L, and |b'(t)|<=M. A known continuous source f is nonnegative
and bounded by F. Initial p0 satisfies the density conditions above, with
K0=||p0'||_infinity. Set Z_min=L-u>0 and

\[
G_D(t,z)={e^{-z^2/(4Dt)}\over\sqrt{4\pi Dt}},\qquad
N_D(t;y,z)=G_D(t,y-z)+G_D(t,y+z-2L).
\tag{D5}
\]

N is the heat kernel on (-infinity,L] reflected at L. The absorbing lower
boundary is imposed by a boundary sink, not by treating N itself as the killed
kernel. Define the known heat field and a single-layer potential by

\[
A(t,y)=\int_{b(0)}^L N_D(t;y,z)p_0(z)\,dz
       +\int_0^tN_D(t-s;y,a)f(s)\,ds,
\quad
S[J](t,y)=\int_0^tN_D(t-s;y,b(s))J(s)\,ds.
\tag{D6}
\]

The required field will be p=A-S[J]. For continuous J and a C1 curve b, the
single-layer derivative has the one-sided traces

\[
S_y(t,b(t)+)=-{J(t)\over2D}
 +\int_0^t\partial_yN_D(t-s;b(t),b(s))J(s)\,ds,
\]

\[
S_y(t,b(t)-)=+{J(t)\over2D}
 +\int_0^t\partial_yN_D(t-s;b(t),b(s))J(s)\,ds.
\tag{D7}
\]

The image term is smooth at the absorbing boundary and adds no jump. The
coefficient 1/(2D) follows either by direct integration of the Gaussian
derivative or by rescaling the Brownian convention D=1/2 in Lee's Lemma 2.5,
equation (2.4), cited below. In the present orientation the active domain is to
the **right** of b, hence the minus sign in the first trace.

Consequently the flux satisfies the Volterra equation

\[
J(t)=g(t)+\int_0^t K(t,s)J(s)\,ds,\quad
g(t)=2D A_y(t,b(t)),\quad
K(t,s)=-2D\partial_yN_D(t-s;b(t),b(s)).
\tag{D8}
\]

### 2.1 An explicit weak-singularity bound

Write v=t-s, z=b(t)-b(s), and r=b(t)+b(s)-2L. Direct differentiation gives

\[
K(t,s)={z\over v}G_D(v,z)+{r\over v}G_D(v,r).
\]

The first term has |z|<=Mv. For the second, |r|>=2Z_min. For any positive v,

\[
{|r|\over v}e^{-r^2/(4Dv)}
 ={4D\over|r|}\,z_1e^{-z_1}
 \le {4D\over e|r|}\le {2D\over eZ_{\min}},
\quad z_1={r^2\over4Dv}.
\]

It follows that

\[
|K(t,s)|\le {c\over\sqrt{t-s}},\qquad
c={M+2D/(eZ_{\min})\over\sqrt{4\pi D}}.
\tag{D9}
\]

This bound is valid for nonmonotone b. No stationary-rate bound is used.

### 2.2 Bounded known forcing and the flux estimate

Even-reflect p0 about L and extend it by zero outside
[b(0),2L-b(0)]. Because p0(b(0))=0, this extension is globally Lipschitz with
Lipschitz constant K0. The initial term in A is its full-line heat convolution,
so its spatial derivative is bounded by K0.

For the source term, at y=b(t) both distances a-b(t) and 2L-a-b(t) are positive.
For r>0,

\[
\int_0^t {r\over2Dv}G_D(v,r)\,dv
 ={1\over2D}\operatorname{erfc}\!\left({r\over\sqrt{4Dt}}\right)
 \le {1\over2D}.
\]

The two reflected source contributions therefore give |A_y|<=K0+F/D, and

\[
\|g\|_\infty\le H_0:=2DK_0+2F.
\]

The uniformly convergent Volterra Neumann series, using (D9), yields a unique
continuous J and the explicit finite bound

\[
\|J\|_{C[0,T]}\le H_0 E_{1/2}(c\sqrt{\pi T}),\qquad
E_{1/2}(x)=\sum_{n=0}^{\infty}{x^n\over\Gamma(1+n/2)}
         =e^{x^2}\operatorname{erfc}(-x).
\tag{D10}
\]

Indeed, the n-th iterated integral is bounded by
H0*c^n*pi^(n/2)*T^(n/2)/Gamma(1+n/2). This proves both convergence and
uniqueness on the entire prescribed finite slab, rather than only on a small
contraction interval. Initial boundary compatibility gives
g(0)=D p0'(b(0)+), since convolution of the zero-extended derivative at its
boundary has the half-trace limit; the source and Volterra integrals vanish as
t decreases to zero.

### 2.3 Why the constructed p actually has Dirichlet value zero

An equation for the derivative alone should not be mistaken for an imposed
Dirichlet boundary condition. The following argument supplies that step.

Using the exterior trace in (D7) and (D8), the field p=A-S[J] has
p_y(t,b(t)-)=0. On the exterior moving half-line y<b(t), it solves the heat
equation with zero initial data and this homogeneous Neumann boundary condition.
All reset and image sources are outside that region. The Gaussian formula
decays at negative infinity and is square integrable there.

For E(t)=1/2 integral_{-infinity}^{b(t)} p(t,y)^2 dy, differentiation, the
Neumann condition, and the one-dimensional trace inequality give

\[
E'=-D\|p_y\|_2^2+{b'(t)\over2}|p(t,b(t))|^2
\le-D\|p_y\|_2^2+M\|p\|_2\|p_y\|_2
\le {M^2\over2D}E.
\]

The calculation can first be made with a far-left cutoff and a positive initial
time and then passed to the limit using the Gaussian decay and continuity.
Since E(0)=0, the exterior field is zero. A single-layer heat potential is
continuous across a C1 curve, so its interior boundary value is also zero.
The interior trace in (D7) now gives D p_y(t,b(t)+)=J(t). The reflected kernel
gives p_y(t,L)=0 identically. Thus all boundary conditions, not just the flux
equation, have been verified.

The weak minimum principle, or the negative-part energy identity, implies
p>=0 for p0>=0 and f>=0. The lower trace then implies J>=0. A difference of
two solutions with the same b, f, and p0 has zero source and boundary data;
its interior energy decreases. This proves uniqueness also in the declared
linear PDE solution class.

### 2.4 A finite W1-infinity bound that can be passed to the next slab

This is needed for continuation; a bound on J alone is not silently substituted
for a bound on the next initial density. The initial part has derivative bound
K0. At any fixed y, the absolute integral of each fixed-source Gaussian
derivative is at most 1/(2D), so the two source images contribute at most F/D.

For one moving sink, put x=y-b(t)>=0, v=t-s, and z=b(t)-b(s), with |z|<=Mv.
The elementary inequality

\[
(x+z)^2\ge x^2/2-z^2
\]

gives

\[
\int_0^t |\partial_yG_D(t-s,y-b(s))|\,ds
\le e^{M^2T/(4D)}
 \left({1\over\sqrt2 D}+{M\sqrt T\over2D\sqrt{\pi D}}\right).
\]

For the reflected sink use x=2L-y-b(t)>=0; the same bound holds. Therefore

\[
\|p_y\|_{L^\infty}\le
K_0+{F\over D}
 +\|J\|_\infty e^{M^2T/(4D)}
 \left({\sqrt2\over D}+{M\sqrt T\over D\sqrt{\pi D}}\right).
\tag{D11}
\]

At a the derivative may have a finite jump, so this is an essential-supremum
bound. The field itself is bounded by (L-ell) times the slope bound because it
vanishes at b(t). The absorbing trace remains continuous. Thus every finite
slab endpoint supplies admissible Lipschitz data for the next slab.

## 3. Global continuation for positive transmission delay

Let

\[
h=\min(\delta,d_1,\ldots,d_n)>0.
\]

Assume the solution is known up to nh. On [nh,(n+1)h], all J_j(t-delta) and
J_i(t-d_i) are known bounded continuous functions from the history or previous
slabs. The q system (D2) is then a finite-dimensional ODE with globally
Lipschitz dependence on q, since

\[
0<\mathcal B_i'(q)\le (u_i-\ell_i)/4.
\]

It has a unique finite solution on the whole slab. With
R_i=max(|ell_i|,|u_i|) and H_j a bound on the already known delayed flux,

\[
|\dot b_i|\le M_i:={u_i-\ell_i\over4\tau_i}
 \left(|\beta_i|+R_i+\sum_j|B_{ij}|R_j
                   +\sum_j|W_{ij}|H_j\right)<\infty.
\tag{D12}
\]

The linear lemma then supplies each p_i and J_i uniquely on that entire slab,
using F_i=sup J_i(t-d_i), K_i=||partial_y p_i(nh)||_infinity, and M_i in
(D10)-(D11). Their endpoint data again satisfy the required regularity.
Compatibility makes J and the ODE derivative continuous when slabs are joined.

Every finite horizon contains only finitely many positive-length slabs. The
successive upper bounds can grow rapidly, but each is finite. This proves
global existence and uniqueness in the stated class, together with local
boundedness of the actual flux. It does not prove a time-uniform flux bound.
In particular it does not assert J(t)<=1/d.

The proof is constructive in the sense of a method of steps and linear
Volterra equations; it is not an elementary closed-form solution of the full
nonlinear population. It retains the complete density and age history.

For fixed positive delays and fixed geometry, the construction also gives
finite-horizon continuous dependence for compatible, uniformly admissible
data. One convenient stronger data topology uses initial C1 density profiles
pulled back to their initial unit intervals and continuous flux histories,
with compatible boundary traces. The weighted kernel
sqrt(t-s)K(t,s) is continuous under C1 perturbations of b; its diagonal limit
is b'(t)/sqrt(4*pi*D), and its image part vanishes on the diagonal. The known
heat term converges uniformly, including its half-trace limit at time zero.
The uniformly bounded Volterra resolvents, followed by ODE continuous
dependence on each slab, give convergence of b in C1, J in C, and the density
fields in their continuous moving-coordinate representation. This assertion
does not concern varying a positive delay down to zero or differentiation
through a bifurcation.

## 4. Mass, continuous cumulative spikes, and the guard

Integrating (D3) over its moving domain yields

\[
{d\over dt}\int_{b_i(t)}^{L_i}p_i(t,y)\,dy
=-J_i(t)+J_i(t-d_i).
\]

The moving-endpoint term vanishes because p_i(t,b_i(t))=0. The age mass has
the opposite derivative. Hence active plus refractory mass remains one and
both components are nonnegative. In particular,

\[
\int_{t-d_i}^{t}J_i(s)\,ds\le1.
\]

Partitioning a finite interval into refractory-length windows and a remaining
short interval gives

\[
\Lambda_i(T):=\int_0^TJ_i(s)\,ds\le1+T/d_i.
\tag{D13}
\]

This is a bound on the cumulative continuous flux, obtained **after** existence
and positivity were proved. It is not a pointwise flux bound. Since J is
continuous, Lambda is absolutely continuous and has no event atoms.

Let H_i^- = integral_{-delta}^0 eta_i(s) ds. From (D2), bounded B-coupled
boundaries and (D13) give the explicit finite-horizon coordinate bound

\[
|q_i(t)-q_i(0)|\le{1\over\tau_i}
\left[
 (|\beta_i|+R_i+\sum_j|B_{ij}|R_j)T
 +\sum_j|W_{ij}|(H_j^-+1+T/d_j)
\right],\quad 0\le t\le T.
\tag{D14}
\]

Substitution into the logistic map gives positive finite-time separation from
both guard endpoints. Independently, the reset gap is uniformly at least
a_i-u_i>0 for all time. This does not identify a finite-N model with boundary
jumps with the present continuous population, and it is not a mean-field-limit
theorem for that different finite-N convention.

## 5. Stationary values and previously certified local spectra

A constant flux is unchanged by a transmission delay. Therefore all stationary
equations remain

\[
b_i^*=\beta_i+\sum_jB_{ij}b_j^*+\sum_jW_{ij}\Phi_j(b_j^*).
\]

The stationary renewal rates, the same-generator C/h frozen readouts, and the
previous stationary fold calculations are unchanged. For a fixed normalized
population, let chi_i(s) be the previously derived actual transient boundary
to flux response. Linearization gives

\[
\left[\operatorname{diag}(1+\tau_i^{\rm eff}s)
       -B-e^{-s\delta}W\operatorname{diag}(\chi_i(s))\right]\hat b=0,
\qquad \tau_i^{\rm eff}=\tau_i/m_i(b_i^*).
\tag{D15}
\]

If B=0, the flux feedback matrix is

\[
e^{-s\delta}\operatorname{diag}
 \left({\chi_i(s)\over1+\tau_i^{\rm eff}s}\right)W.
\]

Because |exp(-s delta)|<=1 for Re(s)>=0, any prior strict full-right-half-plane
small-gain bound for this matrix remains valid for every delta>=0. In
particular the two-population, cross-flux example in `guarded_feedback` keeps
its conservative bound 0.95390408 when its original operating point and
controller times are retained.

If W is diagonal and B is strictly lower triangular, (D15) is triangular.
Each diagonal scalar feedback acquires only the factor exp(-s delta), so the
previous strict scalar small-gain certificates also survive. Finite DAG
boundary transmission can still amplify transients and gradients. A general
mixture of recurrent B and recurrent W requires a new combined bound; it is
not covered by either special case just stated.

These are characteristic-spectrum exclusions for selected equilibria in the
normalized-mass space. Neither the new global existence result nor a local
small-gain certificate proves global convergence to an equilibrium or a stable
limit cycle. Positive delay can change phases and create other spectral
crossings outside the admitted small-gain regime.

## 6. What remains outside the theorem

The zero-transmission-delay feedback problem remains outside this proof:
when delta=0, the current unknown J drives the current boundary, and the method
of steps no longer supplies a prescribed moving boundary on a whole slab.
The continuation constants and number of steps here give no uniform limit as
delta decreases to zero. The theorem also does not justify a reduced finite
state replacing the active density and age distribution, automatic global
steady-state differentiability, or reuse of the stationary value as the true
nonstationary future value.

The unchanged audio implementation uses no newly inserted transmission-delay
buffer and is therefore not an experimental validation of this extension.
This extension is an additional admissible continuous-population model and a
mathematical route around one specific global-existence obstruction.

## Primary mathematical references

1. Jimyeong Lee, *First Passage Time Densities through Holder curves*, ALEA 15
   (2018), 837-849, DOI 10.30757/ALEA.v15-31. In particular Lemma 2.5, equation
   (2.4), p. 840 gives the single-layer jump relation in the D=1/2 convention;
   Theorem 2.1 and equations (2.18)-(2.19) explain the moving-boundary heat
   representation. [Publisher PDF](https://alea.math.cnrs.fr/articles/v15/15-31.pdf).
   We use the local Gaussian jump identity, not its whole one-boundary theorem
   as a theorem about this reflected reset model.
2. Maria J. Caceres, Pierre Roux, Delphine Salort, Ricarda Schneider,
   *Global-in-time classical solutions and qualitative properties for the NNLIF
   neuron model with synaptic delay*, arXiv:1806.01934. Section 3 explains the
   delayed linear subproblems; Theorem 4.9, p. 13 of the PDF, proves global
   existence for their own NNLIF model. [Author manuscript](https://arxiv.org/pdf/1806.01934).
   Its drift, unbounded domain, and instantaneous reset source differ from
   (D2)-(D3), so that theorem is not imported as a proof of the present result.
