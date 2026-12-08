# One nonlinear generator shared by elementary values and the delayed population

## 1. Claim, parameters and prior work

This construction extends the bounded zero-drift model by an explicit nonlinear
drift. The same generator is used for the static value, discounted hitting and
renewal risk, actual stationary rate, and the moving-boundary population. A
strictly positive transmission delay still gives a global finite-time solution
and a continuously Frechet differentiable solution map. A parameter that changes
the generator, alpha, can be differentiated while it remains constant in time
during each rollout.

This is a model-specific use of the classical Doob/gauge transform, not a new
transform. Hyperbolic diffusion drifts are established prior work: Liang and
Borovkov, [author manuscript](https://arxiv.org/pdf/2401.16787), Proposition 1
and Example 3, equation (6.7), printed p. 31, discuss h-transforms and a
hyperbolic drift. Their setting is not this reflected/reset/delayed population.
The contribution here is the checked combination and its exact scope.

Fix

\[
D,r,d>0,\qquad \ell<u<a<L,\qquad c\in\mathbb R,
\tag{G1}
\]

and take a fixed real alpha in the open interval

\[
\mathcal I=
\left(\max\left\{-{r\over2D},
                 -{\pi^2\over4(L-\ell)^2}\right\},
             {r\over2D}\right).
\tag{G2}
\]

Every differentiability and uniform-bound argument below is local on a compact
subset of this interval. The cosine constraint is on the entire physical
interval; checking a positive endpoint value after several cosine periods
would not suffice. The negative-alpha restriction involving r is conservative,
but provides one simple domain for all stated value formulas.

Put z=L-y and define the entire functions of alpha

\[
H_\alpha(y)=\sum_{n=0}^{\infty}{\alpha^n z^{2n}\over(2n)!},
\qquad
S_\alpha(z)=\sum_{n=0}^{\infty}{\alpha^n z^{2n+1}\over(2n+1)!}.
\tag{G3}
\]

Thus H is cosh(sqrt(alpha) z) for alpha>0, cos(sqrt(-alpha) z)
for alpha<0, and 1 for alpha=0. S is the corresponding sinh/sqrt, sin/sqrt,
or z. On [ell,L], H has a positive lower bound, H'(L)=0 and H''=alpha H.
Let

\[
a_H={H'\over H},\qquad \lambda=D\alpha,\qquad
\mu(y)=2Da_H(y),\qquad
\mathcal L_\alpha f=Df''+\mu f'.
\tag{G4}
\]

For alpha>0, mu=-2D sqrt(alpha) tanh(sqrt(alpha)(L-y)); for
alpha<0, mu=2D sqrt(-alpha) tan(sqrt(-alpha)(L-y)). Both are bounded
and smooth on the physical interval. For a fixed nonzero alpha the drift has
one sign on y<L. This fact alone creates neither bistability nor independently
adjustable restoring and regenerative forces.

The elementary identities

\[
a_H'=\alpha-a_H^2,\quad
\mu'=2D(\alpha-a_H^2)<r,\quad
\mathcal L_\alpha\mu=0,
\]

\[
\mathcal L_\alpha f=H^{-1}D(Hf)''-\lambda f
\tag{G5}
\]

follow by direct differentiation. In particular mu''=-4D a_H(alpha-a_H^2),
which cancels mu mu'/D. For alpha>=0 the derivative bound follows from
mu'<=2D alpha<r; for alpha<0 it is strictly negative. Also r+lambda>0.
These are identities of the actual generator, not a fit of unrelated features.

## 2. Elementary value and risk for a fixed threshold

Take ell<b<a and keep b fixed in this section. Set

\[
k=\sqrt{r/D+\alpha},\quad
q(y)={\cosh(k(L-y))\over H(y)},\quad
v(y)={\sinh(k(L-y))\over H(y)},
\quad P(y)={y-c\over r}+{\mu(y)\over r^2}.
\tag{G6}
\]

The running reward remains the prescribed linear function g(y)=y-c. It is not
defined retrospectively from a selected value function. Equations (G5) give

\[
(\mathcal L_\alpha-r)q=(\mathcal L_\alpha-r)v=0,
\qquad (\mathcal L_\alpha-r)P+(y-c)=0.
\]

Since q'(L)=0, v'(L)=-k and P'(L)=(r+2D alpha)/r^2, define

\[
B={r+2D\alpha\over r^2k},\qquad
A(b)=-{P'(b)+Bv'(b)\over q'(b)},\qquad
U_b(y)=P(y)+A(b)q(y)+Bv(y).
\tag{G7}
\]

Then U'_b(b)=U'_b(L)=0 and
(L_alpha-r)U_b+g=0 on (b,L). The denominator q'(b) is strictly negative:

\[
(H^2q')'={r\over D}H^2q,
\qquad
-H(y)^2q'(y)={r\over D}\int_y^L H(x)^2q(x)\,dx>0
\quad(y<L).
\tag{G8}
\]

On compact geometry b<=u<a<L and compact admitted alpha this denominator is
bounded away from zero. There is no degeneracy at alpha=0.

### 2.1 Monotonicity and smooth fit

The derivative w=U'_b solves

\[
Dw''+\mu w'+(\mu'-r)w=-1,\qquad w(b)=w(L)=0.
\tag{G9}
\]

The maximum principle, using mu'-r<0, gives w>0 in (b,L). Its lower derivative
w'(b)=U''_b(b) is strictly positive. One can see strictness directly: w'(b)>=0;
if it were zero, (G9) would give w''(b)=-1/D, contradicting w>0 immediately
to the right. Differentiating U'_b(b)=0 along the family gives

\[
A_b=-{U''_b(b)\over q'(b)}>0,\qquad
\partial_b U_b(y)=A_b q(y).
\tag{G10}
\]

The coefficient A itself need not be positive. It is its boundary derivative
that is positive.

Let s_r=exp(-rd), and define

\[
K(b,\alpha)=s_r U_b(a)-U_b(b),\qquad
\Delta_r=q(b)-s_rq(a)>0,
\]

\[
C_b(y)=U_b(y)-U_b(b),\qquad
h_r(y)={q(y)\over q(b)},\qquad
N_r(y)={q(y)\over\Delta_r}.
\tag{G11}
\]

Here h_r is the actual discounted transform of the first hit of b for the
diffusion with generator L_alpha, reflected at L. After a hit, the process
spends exactly d time units refractory, then restarts at the absolute position
a. Consequently

\[
N_r(y)={h_r(y)\over1-s_rh_r(a)}
 =\mathbb E_y\sum_{n\ge1}e^{-rT_n}
\tag{G12}
\]

for its actual sequence of firing times. The fixed-boundary value and expected
discounted spike count therefore use precisely the same drift, reset and delay.

The compiler and its sensitivity are

\[
K_b=-A_b\Delta_r<0,\qquad
{\partial b\over\partial K}={1\over K_b},\qquad
{dU_{b(K)}(y)\over dK}=-N_r(y).
\tag{G13}
\]

The implementation's partial derivatives in b or alpha follow the family
K=K(b,alpha). If the intervention cost is instead held fixed while alpha varies,
the implicit boundary derivative is b_alpha|K=-K_alpha/K_b, and its contribution
must be chained into the value. One cannot silently identify these two choices.

### 2.2 Which compiled costs are admissible?

For the positive-cost intervention model retain only K(b,alpha)>0. For fixed
alpha, K is continuous and strictly decreasing on (ell,a), so its positive set
is an interval starting at the left endpoint, possibly empty or the full
interval. No universal positivity follows merely from (G2).

There is a simple sufficient condition for the prospective example: c>L.
The elliptic maximum principle gives U_b<= (L-c)/r<0. Since U_b(a)>U_b(b),

\[
K=(U_b(a)-U_b(b))+(s_r-1)U_b(a)>0.
\tag{G14}
\]

Thus the experiment's fixed c=2,L=1 has positive cost on the whole admitted
threshold interval, not just at the three checked alpha values. The program
still tests the positive-cost condition instead of assuming it for arbitrary c.

### 2.3 QVI verification includes all admissible policies

To define the comparison control problem, use the diffusion on the bounded
physical interval [ell,L], reflected at both fixed endpoints while active.
Intervention is allowed only while active; it pays K immediately, has no running
reward during the mandatory refractory time d, and then resets to a. Policies
are nonanticipating sequences of active stopping times. The positive d prevents
accumulation of intervention times. This full-domain definition matters:
under the proposed threshold policy b>ell, the lower reflector is never reached
before firing, but other candidate policies must still have specified dynamics.

Extend V(y)=U_b(b) on [ell,b] and V(y)=U_b(y) on [b,L]. It is C1 at b, bounded,
and has zero derivative at both reflecting endpoints. Above b,
(L_alpha-r)V+g=0 and V>s_rV(a)-K=U_b(b). Below b,

\[
(\mathcal L_\alpha-r)V+g
 =y-c-rU_b(b)
 \le b-c-rU_b(b)=-D U''_b(b)<0,
\tag{G15}
\]

while the intervention value equals V. Thus
max{(L_alpha-r)V+g, s_rV(a)-K-V}=0.

For a complete verification, augment the state by refractory age v. Its value
there is W(v)=exp[-r(d-v)]V(a), so W'-rW=0 and W(d)=V(a). Ito's formula on active
intervals has no local-time contribution at ell or L, and the C1 smooth fit
removes a local-time contribution at b. The QVI gives a discounted supermartingale
upper bound for every admitted intervention policy, including the delayed
time cost. Equality holds for first hitting b followed by refractory d and reset
to a. Bounded state/reward/value, r>0, and d>0 justify the infinite-horizon
limit: the discounted terminal value vanishes and the discounted event count
is bounded by a geometric series. This proves optimality in this bounded
comparison problem; a grid residual alone would not prove it.

### 2.4 Exact zero-drift limit

At alpha=0, H=1, mu=0, k=sqrt(r/D), B=1/(rk), and

\[
A=-{\tanh(k(L-b)/2)\over rk}.
\tag{G16}
\]

Equations (G7)-(G13) reduce exactly to the previously frozen
`dual_channel_closed_form` linear-reward formulas. The small numerical check
compares the two implementations without editing the earlier source.

## 3. Actual first-passage mean, stationary law and rate

For the diffusion killed at b and reflected at L, the mean first-passage time
T(y;b) solves L_alpha T=-1, T(b)=0, T'(L)=0. An integrating factor gives

\[
T(a;b)={1\over D}\int_b^a H(z)^{-2}\int_z^L H(y)^2\,dy\,dz.
\tag{G17}
\]

Put Z=L-b and Z_a=L-a. This integral is elementary:

\[
T_\alpha(a;b)=
\begin{cases}
\dfrac{Z\tanh(\sqrt\alpha Z)-Z_a\tanh(\sqrt\alpha Z_a)}{2D\sqrt\alpha},&\alpha>0,\\[4pt]
\dfrac{Z^2-Z_a^2}{2D},&\alpha=0,\\[4pt]
\dfrac{Z\tan(\sqrt{-\alpha}Z)-Z_a\tan(\sqrt{-\alpha}Z_a)}{2D\sqrt{-\alpha}},&\alpha<0.
\end{cases}
\tag{G18}
\]

The common entire expression is the difference of z S_alpha(z)/H_alpha(L-z)
at Z and Z_a, divided by 2D. Indeed, the derivative of this primitive is
twice H^{-2} integral_0^z H^2. Let R_alpha(z)=S_alpha(z)/H_alpha(L-z).
Then R_alpha'=1-alpha R_alpha^2, and

\[
T_b=-{R_\alpha(Z)+Z[1-\alpha R_\alpha(Z)^2]\over2D}<0,
\quad \Phi_\alpha(b)={1\over d+T_\alpha(a;b)},
\quad \Phi_\alpha'(b)=-\Phi_\alpha(b)^2T_b>0.
\tag{G19}
\]

The stationary density and age density are

\[
p_\alpha^*(y)={\Phi_\alpha\over D}H(y)^2
 \int_b^{\min(y,a)}H(z)^{-2}\,dz,
\qquad \rho^*(v)=\Phi_\alpha\quad(0<v<d).
\tag{G20}
\]

The physical probability current mu p-Dp' is -Phi below a and zero above a;
the derivative jump supplies the reset source. Fubini in (G17) gives active
mass Phi T, hence active plus refractory mass Phi(T+d)=1. The stationary
rate is an actual renewal rate, not a surrogate defined from a value channel.
These expressions do not imply a pointwise transient bound J(t)<=1/d.

## 4. Forward gauge, including its boundary conditions and flux

Keep alpha fixed in time. Consider the actual moving-boundary equation

\[
p_t=Dp_{yy}-(\mu p)_y+\widetilde J(t-d)\delta_a,
\quad p(t,b(t))=0,\quad p_y(t,L)=0,
\quad J(t)=Dp_y(t,b(t)+).
\tag{G21}
\]

The reflecting condition has this form because mu(L)=0. At the absorbing end
the drift contribution to the physical current vanishes because p=0.
With

\[
w(t,y)={e^{\lambda t}p(t,y)\over H(y)},\qquad
\omega(t)={e^{\lambda t}J(t)\over H(b(t))},
\tag{G22}
\]

direct substitution yields

\[
w_t=Dw_{yy}+{e^{\lambda t}\widetilde J(t-d)\over H(a)}\delta_a,
\quad w(t,b(t))=0,\quad w_y(t,L)=0,\quad
\omega(t)=Dw_y(t,b(t)+).
\tag{G23}
\]

There is no omitted drift flux at b, since the term H' w there is zero. The
upper transformed boundary is Neumann because H'(L)=0. No condition on a
gauge transform at the unused lower physical reflector ell is needed for the
killed population. If one transformed the full reflected comparison process
on [ell,L], its lower boundary would generally be Robin, not Neumann.

Let N_D(t;y,z)=G_D(t,y-z)+G_D(t,y+z-2L) be the reflected heat kernel from
`transmission_delayed_guard`. It is not itself the killed kernel. Its heat
single-layer construction gives w=A-S[omega] and the flux Volterra equation.
Multiplying it by H(b(t))exp(-lambda t) gives the physical equation

\[
J(t)=g_{\alpha,b}(t)+\int_0^t K_{\alpha,b}(t,s)J(s)\,ds,
\]

\[
K_{\alpha,b}(t,s)=
{H(b(t))\over H(b(s))}e^{-\lambda(t-s)}
[-2D N_y(t-s;b(t),b(s))],
\tag{G24}
\]

where, in initial reference-mass coordinates
z_0(x)=b(0)+(L-b(0))x and R^0(x)=(L-b(0))p^0(z_0(x)),

\[
\begin{aligned}
g_{\alpha,b}(t)={}&2DH(b(t))e^{-\lambda t}
 \int_0^1N_y(t;b(t),z_0(x)){R^0(x)\over H(z_0(x))}\,dx\\
&+{2DH(b(t))\over H(a)}\int_0^t e^{-\lambda(t-s)}
 N_y(t-s;b(t),a)\widetilde J(s-d)\,ds.
\end{aligned}
\tag{G25}
\]

The boundary shape, reset source, initial-law weights, and physical flux
normalization all change together. Keeping only the factor exp(-lambda t)
would not describe this diffusion.

For negative alpha, H need not be positive on the auxiliary half-line
(-infinity,L]. This is not assumed: the auxiliary heat construction gives
w=0 on the exterior y<b(t), while the reconstruction is used only on the
physical [ell,L], where H is positive. There is no assertion of a positive
Doob function on an entire unbounded half-line in the cosine case.

## 5. Global positive-delay population: an extension with checked hypotheses

For finitely many populations, each with its own admitted alpha_i, use the guard
b_i=ell_i+(u_i-ell_i)sigmoid(q_i) and

\[
\tau_i q_i'=\beta_i+\sum_jB_{ij}b_j+
 \sum_jW_{ij}\widetilde J_j(t-\delta)-b_i+f_i(t),
\qquad \tau_i>0,\quad\delta>0.
\tag{G26}
\]

Both delays and all geometry are fixed, d_i>0, the matrices are finite with
arbitrary signs, and f is continuous on each finite time interval. Initial
conditions are exactly the physical compatible conditions used before: finite
q_i(0); nonnegative initial mass profiles R_i^0 that are continuous across
every point of a fixed finite partition and C1 on each piece (with bounded
one-sided derivatives), with R_i^0(0)=0 and (R_i^0)'(1)=0; continuous nonnegative histories
eta_i on [-max(delta,d_1,...,d_n),0]; and

\[
\eta_i(0)={D_i(R_i^0)'(0)\over (L_i-b_i(0))^2},\qquad
\int_0^1R_i^0(x)dx+\int_{-d_i}^0\eta_i(s)ds=1.
\tag{G27}
\]

The history gives the initial refractory age density eta_i(-v). More general
initial Lipschitz densities with a continuous derivative near the absorbing
endpoint are sufficient for existence alone, as in the earlier linear lemma.

**Theorem.** This model has a unique global solution in the same declared class:
q,b are C1 on every finite time interval, J is continuous and finite there, p
is nonnegative with a finite essential W1-infinity bound on every finite moving
strip and solves the physical equation classically away from the delta reset
source, and the age density obeys transport with boundary J. No uniform-in-time
bound is asserted.

**Proof.** Use slabs of the fixed positive length
min(delta,d_1,...,d_n). On a slab the delayed controller inputs and reset
sources are known bounded continuous functions. The guarded q ODE is globally
Lipschitz in q, so b is prescribed C1 with a finite speed bound. Multiplication
by H or 1/H preserves the required initial Lipschitz regularity. The initial
heat density is p^0/H; its upper derivative is zero, and its absorbing flux
half-trace is eta(0)/H(b(0)). The heat source in (G23) is bounded on a finite
slab. Thus the proved reflected heat-potential lemma applies to w.

Equivalently, if |K_0(t,s)|<=c/sqrt(t-s) is its earlier kernel bound, then

\[
|K_{\alpha,b}(t,s)|\le
{H_{\max}\over H_{\min}}e^{|\lambda|T}
 {c\over\sqrt{t-s}}.
\tag{G28}
\]

The Volterra Neumann series is bounded by the same Mittag-Leffler expression
with this finite modified constant. The previous bound on w_y, together with
p_y=e^{-lambda t}(H'w+Hw_y), supplies a finite W1-infinity bound for the next
slab. Positivity follows from positive initial/source heat data and H>0.
Uniqueness follows by the invertible gauge and the ODE method of steps. Endpoint
compatibility makes the flux continuous across joins. There are only finitely
many slabs before each finite T, so there is no shrinking-step continuation gap.

Integrating the physical FP equation and the age equation shows active plus
refractory mass remains one. The drift flux is zero at L, and the moving-domain
term vanishes at b. Therefore the same cumulative bound
integral_0^T J<=1+T/d and the finite-time logarithmic guard separation follow.
This uses the actual continuous flux after existence is proved; it does not
apply to an arbitrary discrete old-flux quadrature.

The argument also works locally for signed profiles/histories when absolute
norms replace positivity bounds. That signed extension is used only to define
Frechet derivatives on an open chart. The physical solution retains positivity
and mass normalization. Nothing here passes to delta=0; the known zero-delay
obstruction already lies in this family at alpha=0.

## 6. Continuous Frechet derivative, including alpha and initial compatibility

Fix finite T and fixed D,r,c,ell,u,a,L,d,delta. Regard
q^0, compatible initial R^0 and history, f, beta,B,W,tau and the finite vector
of time-independent alphas as inputs. On local compact parameter subsets with
tau>0 and (G2), the solution map is continuously Frechet differentiable into

\[
q,b\in C^1([0,T]),\quad J\in C([0,T]),\quad
\widetilde p\in C([0,T];L^1([\ell,L])),\quad
\rho\in C([0,T]\times[0,d]).
\tag{G29}
\]

The tilde on p denotes zero extension below the physical absorbing boundary.
Use the same compatible signed chart and fixed-partition piecewise C1 norm as
in `continuous_frechet/THEORY.md`. In particular the independent history chart
has zero value at 0 and the physical trace in (G27) is added back. The physical
nonnegative, normalized class is a relative subset, not an open Banach ball.

Here is an explicit proof of the additional alpha terms. Write zeta=delta b,
dot-alpha for the scalar parameter direction, and

\[
\varrho_\alpha(y)=\partial_\alpha\log H_\alpha(y),\qquad
\partial_\alpha H={zS_\alpha(z)\over2},\quad
\partial_\alpha H'=-{S_\alpha(z)+zH\over2}.
\tag{G30}
\]

These identities hold through alpha=0; there varrho=z^2/2 and
partial_alpha mu=-2D z. All multipliers and their first two derivatives are
bounded on the local compact admitted set.

### 6.1 Initial map and the time-zero cancellation

The heat reference mass is S^0(x)=R^0(x)/H(z_0(x)). If k(x)=delta R^0(x), then

\[
\delta S^0(x)={1\over H(z_0(x))}
\left[k(x)-R^0(x)
 \{\varrho(z_0(x))\dot\alpha+a_H(z_0(x))\zeta(0)(1-x)\}\right].
\tag{G31}
\]

This is a C1 map in the required piecewise C1 norm, with S^0(0)=0 and
(S^0)'(1)=0. The upper assertion uses H'(L)=0 and the fact that z_0(1)=L
does not move. The heat initial flux equals
omega(0)=D(R^0)'(0)/[Z_0^2 H(b(0))]. Its alpha and boundary multiplier terms
cancel when J(0)=H(b(0))omega(0) is differentiated. Explicitly,

\[
\delta\eta(0)={D k'(0)\over Z_0^2}
              +{2D(R^0)'(0)\zeta(0)\over Z_0^3},
\qquad Z_0=L-b(0).
\tag{G32}
\]

There is no alpha term in this physical trace when R^0 and b(0) are held fixed.
It would be incorrect to estimate the transformed initial shape and the moving
evaluation trace separately and then ignore a spurious t^(-1/2) divergence.
After (G31), the previously proved heat initial-shape cancellation applies:
zeta(t)-zeta(0)(1-x)=[zeta(t)-zeta(0)]+zeta(0)x, with S^0(x)=O(x).
The first bracket is O(t). Gaussian moment estimates bound their sum uniformly
at t=0. Thus the existing C[0,T] flux derivative result, including its uniform
remainder, genuinely applies to these transformed data.

### 6.2 Kernel derivative and its singularity

Put v=t-s and R_ts=H(b(t))/H(b(s))*exp(-D alpha v). Then

\[
\delta\log R_{ts}=a_H(b(t))\zeta(t)-a_H(b(s))\zeta(s)
 +\dot\alpha[\varrho(b(t))-\varrho(b(s))-Dv].
\tag{G33}
\]

Each time difference is O(v) for C1 b and zeta. Consequently the extra term
R_ts (delta log R_ts) K_0 is O(sqrt(v)), not a new nonintegrable singularity.
The remaining term is R_ts DK_0[zeta]. In the direct Gaussian part its shape
increment is zeta(t)-zeta(s)=O(v), canceling the v^(-3/2) derivative down to
v^(-1/2); the reflected part stays separated by the upper gap. The first and
second local remainder bounds from the earlier proof persist after multiplying
by the smooth R_ts. This proves differentiability in operator norm, not merely
pointwise differentiation away from the diagonal.

### 6.3 Complete heat-source, flux and density tangent

Let j=delta J and v_w=delta w. The transformed reset source F and its tangent
are

\[
F(t)={e^{\lambda t}\widetilde J(t-d)\over H(a)},\qquad
\delta F(t)={e^{\lambda t}\over H(a)}
 \left[\widetilde j(t-d)+(Dt-\varrho(a))\dot\alpha
                              \widetilde J(t-d)\right].
\tag{G34}
\]

Apply the full heat tangent to boundary zeta, initial data (G31), and source
(G34), retaining both direct and reflected shape terms. If dot-omega denotes
its heat-flux output, the physical outputs are

\[
j(t)=H(b(t))e^{-\lambda t}
 \left[\dot\omega(t)+
  \{a_H(b(t))\zeta(t)+(\varrho(b(t))-Dt)\dot\alpha\}\omega(t)\right],
\]

\[
\delta\widetilde p(t,y)=H(y)e^{-\lambda t}
 \left[v_w(t,y)+(\varrho(y)-Dt)\dot\alpha\,w(t,y)\right].
\tag{G35}
\]

The physical density statement is in C_t L1, precisely the norm in which the
earlier moving-boundary derivative was proved. It is not a uniform spatial
derivative or a W1-infinity tangent. Multiplication by a bounded smooth gauge
preserves its little-o remainder; the initial trace cancellation was separately
checked above. The age tangent is delta rho(t,v)=tilde j(t-v).

Finally, the controller tangent is the earlier complete variational ODE,
including dW*Jdel+W*jdel, dB*b+B*zeta, d beta, d f and -d tau*q'. Alpha has
no direct term in that ODE because the controller is parameterized separately;
its effect enters through the full flux tangent (G35), then both delayed paths.
On each fixed positive method-of-steps slab these are known history terms.
The existing finite composition proof therefore yields (G29) and a finite
local derivative norm. A global-in-time norm bound, a uniform delta->0 limit,
and differentiating the delays themselves are not claimed.

For a smooth frozen readout phi(y,b,alpha), its population derivative is
integral[phi*delta p+(phi_b*zeta+phi_alpha*dot-alpha)*p]dy. In ALE sites
y=b+(L-b)x, the total b derivative is phi_b+(1-x)phi_y. These terms are provided
by the prototype. For the U/C family, the distinction between fixed cost and
recompiled cost in (G13) still applies.

If alpha is allowed to vary in time, this proof is not unchanged. Even with
the integrating factor exp(integral_0^t D alpha(s)ds), the transformed PDE
acquires -partial_t log H_alpha(t)(y) times w. The previously used pure heat
kernel and Volterra equation would then be incomplete. The trained alpha here
is a fixed coefficient of each population's generator during a rollout.

## 7. Actual transient response for this same nonlinear generator

This section is an analytic derivation, without an additional numerical spectrum
search. Fix a stationary b and its normalized stationary rate J=Phi_alpha(b).
Let a boundary perturbation be beta_hat exp(st), and write the Eulerian density
perturbation as u(y)exp(st). Linearization gives

\[
u(b)=-\widehat\beta J/D,\qquad u'(L)=0,
\quad su=\mathcal L_\alpha^*u+e^{-sd}\widehat j\delta_a.
\tag{G36}
\]

At the absorbing endpoint, the stationary equation gives
p_*''(b)=mu(b)J/D^2. Thus the *moving* physical flux tangent is

\[
\widehat j=Du'(b)+\widehat\beta\mu(b)J/D.
\tag{G37}
\]

Dropping its second term would give the wrong response whenever alpha is nonzero.
Write u=H v. Then Dv''-(s+lambda)v=-e^{-sd}j_hat delta_a/H(a),
v(b)=-beta_hat J/[D H(b)], v'(L)=0, and (G37) becomes
j_hat=D H(b)v'(b)+beta_hat J a_H(b).

Define, using entire functions or analytic continuation,

\[
k_s^2=s/D+\alpha,\qquad
h_s(a)={H(b)\cosh(k_s(L-a))\over H(a)\cosh(k_s(L-b))}.
\]

The boundary-forced homogeneous solution and the source Green function give

\[
\boxed{\displaystyle
\chi_\alpha(s):={\widehat j\over\widehat\beta}
 =J\,{k_s\tanh(k_s Z)+a_H(b)\over1-e^{-sd}h_s(a)}.}
\tag{G38}
\]

This is a response of the full linearized active-density plus age-delay system,
not the two-dimensional Jacobian of a stationary-rate controller.

There is no physical square-root branch singularity: cosh(sqrt(z) x) and
sqrt(z)tanh(sqrt(z) x) are single-valued analytic functions away from the
usual denominator zeros. In the closed right half-plane the killed heat
denominators are nonzero. Indeed their real eigenvalue locations would be
s=-D alpha-D[(n+1/2)pi/Z]^2<0 under (G2) and b>ell.

For Re(s)>=0, h_s(a) is the Laplace transform of the actual first-passage time.
Therefore 1-exp(-sd)h_s(a) has no zero in Re(s)>0; on the imaginary axis its
only zero is s=0, since the nondegenerate diffusion hitting time has a
nonlattice continuous distribution. At zero both numerator and denominator in
(G38) vanish. Their derivatives are

\[
\left.\partial_s[k_s\tanh(k_sZ)+a_H(b)]\right|_{s=0}=-T_b,
\qquad
\left.\partial_s[1-e^{-sd}h_s(a)]\right|_{s=0}=d+T.
\]

Hence the singularity is removable and

\[
\chi_\alpha(0)=-J^2T_b=\Phi_\alpha'(b).
\tag{G39}
\]

As before, multiplying a characteristic equation by the raw renewal denominator
creates a mass-direction zero at s=0. It must be removed before counting roots.
At a genuine fold, 1-w chi_alpha(0)=0 is retained as a real feedback zero.
For alpha=0, (G38) becomes exactly the previous zero-drift susceptibility.

## 8. A single family can have nonlinear drift, global delayed flow and three equilibria

The previous numerical spectral certificate cannot be copied numerically to
alpha=-.05 or .05. Nevertheless it gives a rigorous *open-neighborhood*
consequence when combined with (G38), which avoids combining incompatible
models.

Use the previously proved zero-drift stationary example

\[
D=L=1,\quad a=9/10,\quad d=351/200,\quad
\ell=-2,\quad u=4/5,\quad
w=45/8,\quad\beta_{\rm control}=-5/2,\quad\tau=50.
\tag{G40}
\]

For the present value readouts choose the same fixed r=.3,c=2; any fixed
transmission delay delta>0 is allowed. At alpha=0, the equation
F(b,alpha)=beta_control+w Phi_alpha(b)-b=0 has the exact roots
b=-1,0,1/2. Its b derivatives at the two outer roots equal -1/5, and at the
middle root equal 1/9. The analytic implicit-function theorem therefore gives
three distinct analytic branches b_-(alpha), b_0(alpha), b_+(alpha) for all
sufficiently small |alpha|. Their guard and reset gaps remain positive. The
middle static feedback gain remains >1, while the two outer gains remain <1.
This proves persistence of bistability in the *stationary-response ODE*.

For the actual delayed population, its normalized-mass scalar characteristic
equation is

\[
1+\tau^{\rm eff}s-w e^{-s\delta}\chi_\alpha(s)=0,
\qquad \tau^{\rm eff}=\tau/m(b^*),\quad
m(b)={(b-\ell)(u-b)\over u-\ell}.
\tag{G41}
\]

At alpha=0 the independently checked full-right-half-plane small-gain bounds
at controller time 50 are less than 878371/10^6 and 937242/10^6 for the two
outer roots, respectively (`regenerative/verify_transient.py`, function
`certified_small_gain`, and its independent review). Here m<=.7, so tau_eff>=50. For Re(s)>=0, increasing tau_eff
can only increase |1+tau_eff s|; also |exp(-s delta)|<=1. Thus these strict
bounds apply to (G41) at alpha=0.

To justify persistence over the *entire* right half-plane, not merely a finite
frequency grid, use the following uniform tail bound. On a small compact
neighborhood of the three admitted branches, H(b)/H(a), |a_H(b)|, J and the
positive gap a-b are uniformly bounded, with the last gap bounded below. For
large |s| in Re(s)>=0, put x=Re(k_s). If |alpha|<=A, then for |s|>=4DA,
x>=sqrt(|s|/(4D)). Consequently

\[
|h_s(a)|\le {H(b)\over H(a)}
 {2e^{-x(a-b)}\over1-e^{-2xZ}},\qquad
|\tanh(k_sZ)|\le\coth(xZ).
\tag{G42}
\]

Uniformly on the neighborhood, the first bound tends to zero and
chi_alpha(s)=O(sqrt(|s|)). The loop in (G41) therefore has a uniform
O(|s|^(-1/2)) tail. On any compact right-half-plane disk, (G38)-(G39) give
continuous dependence on alpha and the branch b(alpha), including s=0.
Choose a tail radius first, then use compact uniform continuity and the strict
alpha=0 margin. It follows that there exists epsilon>0 for which the two outer
branches have no characteristic root in Re(s)>=0 for every |alpha|<epsilon,
including nonzero alpha. This epsilon is not numerically quantified here.

The middle branch remains spectrally unstable. Its characteristic expression
is negative at s=0 because w chi_alpha(0)>1. It is real and continuous for
s>=0 and tends to positive infinity as s grows, so it has a positive real
root for every tau_eff>0 and every delta>=0.

Thus one admitted, genuinely nonlinear-drift family contains the elementary
same-generator frozen channels, the positive-delay global/Frechet solution,
three stationary branches, and actual-population outer-branch spectral
exclusion/middle-branch instability. The neighborhood assertion is stronger
than a comparison of unrelated models, but weaker than a certified numerical
alpha interval. It does not establish global attraction, nonlinear asymptotic
stability, a Hopf normal form, a stable limit cycle, or a favorable learning
condition number. A finite-time Frechet derivative also does not remove the
stationary fold's implicit-gradient singularity.

## 9. Scope that must remain explicit

1. U,C,h,N are exact static objects for the stated fixed generator and fixed b.
   Under a changing b(t) they are frozen-parameter analytic readouts. The true
   nonstationary future value has a time derivative and a future reset value
   at t+d; it is not (G7) evaluated at the current b.
2. C/h are not independent mechanical forces in this construction. Altering
   their force gains, the drift, D, or the boundary law without rederiving the
   value equation invalidates the advertised same-generator identity.
3. Alpha is an actual generator parameter and is constant in time per rollout.
   The entire expansion supports learning through zero on a locally admitted
   domain. There is no theorem about arbitrary rough or time-varying alpha.
4. The full population retains the active law and age/history. An elementary
   stationary rate and a scalar Volterra equation do not constitute an exact
   finite-dimensional state closure.
5. Positive transmission delay is an explicit modification. This theorem does
   not repair the instantaneous-feedback model or claim a uniform delay-zero
   limit. Old numerical spectra transfer only at alpha=0; Section 8 gives an
   unquantified open-neighborhood result, not certificates at the checked
   alpha=-.05 and .05 values.
6. The implementation uses finite floating-point elementary functions. It
   rejects nonfinite/domain-invalid inputs and unresolved positive denominators
   or curvatures. This is not a uniform relative-error guarantee near every
   arithmetic or parameter boundary. No scientific parameter was selected after
   looking at the prospective experiment's outputs.

## Referenced project proofs and primary sources

- `../transmission_delayed_guard/THEORY.md`: reflected single-layer jump,
  exterior-energy Dirichlet proof, W1-infinity propagation, and fixed-length
  positive-delay continuation. The present extension checks each gauge-dependent
  hypothesis rather than assuming an arbitrary drift is covered there.
- `../continuous_frechet/THEORY.md`: initial shape/trace cancellation, kernel
  operator-norm derivative, C_t L1 density remainder and method-of-steps tangent.
- `../regenerative/TRANSIENT_THEORY.md`, its certified small-gain result and
  `INDEPENDENT_REVIEW.md`: the strict alpha=0 certificates used only in Section 8.
- Jimyeong Lee, *First Passage Time Densities through Holder curves*, ALEA 15
  (2018), 837-849, [publisher PDF](https://alea.math.cnrs.fr/articles/v15/15-31.pdf),
  Lemma 2.5 equation (2.4), supplies the local heat single-layer jump identity.
- Vincent Liang and Konstantin Borovkov, *On time-dependent boundary crossing
  probabilities of diffusion processes as differentiable functionals of the
  boundary*, [author manuscript](https://arxiv.org/pdf/2401.16787), especially
  Proposition 1, Theorems 3-4, and Example 3 equation (6.7). Those results concern
  different outputs and function spaces; they are cited as prior work, not as
  an unverified theorem for this coupled model.
