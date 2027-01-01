# Finite-horizon derivatives of the coupled reflected network

This note proves statements about the **exact analytic fields** coupled to the
fixed finite-volume/FIFO grid. The native implementation evaluates those fields
numerically, including a finite Taylor approximation described in section 7.
Its reverse code uses analytic field derivatives along the computed primal.
The two mathematical objects are distinguished explicitly; the literal
piecewise Taylor program is not claimed to be globally C2.

The frozen field equations are derived in
[REFLECTING_UPPER_PROFILE.md](../../../research/hcsn_audit_20261221/REFLECTING_UPPER_PROFILE.md).
Sources reviewed here are network.rs, reverse.rs, reverse_law.rs and
reverse_phase.rs. No physical constant is a trainable parameter. A 166-number
initializer defines a new model profile, not an equivalent old checkpoint.

## 1. Model, invariants and finite-horizon differentiability

Use M=40 active bins, A=8 remaining-age bins, eight cells, dx=.05,
dt=.0125, L=2, D=.03125, mu=-.5, r=.5, Q=1, tau=.1 and R_reset=.2.
The nominal real constants obey L=M dx, tau=A dt and
S=b_hi-b_lo=.4, with b_lo=-.45 and b_hi=-.05.
Floating representations of these identities are numerical approximations.

For one cell write its state as (b,p,a), where p is an M-vector of active
probabilities and a an A-vector of refractory probabilities. Escape is fixed
zero and has no tangent degree of freedom. Let

\[
s_i=2(b_i-b_{\rm lo})/S-1,\qquad
d_i=\beta_i-g_{C,i}F_{C,i}+g_{R,i}F_{R,i}+w_i s_i
 +\begin{cases}\sum_j U_{ij}x_j,&i<4,\\
                 \sum_{\ell<4}W_{i\ell}s_\ell,&i\ge4,\end{cases}
\]

where both gains are softplus of their raw parameters. Every controller
reads the same old state. With sigma denoting the logistic function,

\[
t_i=b_{\rm lo}+S\sigma(d_i),\quad
v_i=\rho(t_i-b_i),\quad b_i^+=b_i+dt\,v_i,\qquad \rho=1.5.
\tag{1}
\]

Initialization uses b_i=b_lo+S sigma(theta_init,i), p_i=w(b_i), a_i=0,
where w is the normalized cardinal cubic B3 reset deposit.

### Proposition 1: invariant domain

Assume rho dt<=1, the B3 support remains inside the active grid, both
interior rates

\[
r_+=D/dx^2+(\mu-v)/(2dx),\qquad
r_-=D/dx^2-(\mu-v)/(2dx)
\tag{2}
\]

are nonnegative, and each reflected outgoing probability is at most one.
Then boundaries stay in [b_lo,b_hi], each probability law stays nonnegative
with mass one, and |v|<=rho S.

**Proof.** Equation (1) is a convex combination of b and t in that interval.
Each interior active column transfers dt r_+ to its right neighbor and
dt r_- to its left neighbor. At the bottom, dt k p_0, with k=2D/dx²,
enters the last age slot. At the top there is no outward transfer.
Each age slot shifts toward zero; released a_0 is deposited with weights
summing to one. Thus the active-plus-age transition is column-stochastic.
The convex boundary update and nonnegative transition prove the claim. ∎

For the present constants, the reset gap is [.25,.65], safely inside
(2dx,L-2dx). Velocity is bounded by .6, relative drift lies in [-1.1,.1],
r_+ in [1.5,13.5] and r_- in [11.5,23.5].
The exact reflected outgoing rates are at most 38.5 at the bottom, 25 in
the interior and 23.5 at the top. Its minimum stay probability is .51875.
The native wrapper first invokes the old absorbing transition, so its
additional admission check still uses the old maximum outgoing rate 48.5
and minimum stay probability .39375. Both conditions hold here.

### Proposition 2: exact analytic finite-grid model is C2

Fix a finite step count N and the nominal physical/grid constants.
The real-arithmetic map from the 166 parameters and the 5N input values to
features, logits and cross-entropy is C2. Its Jacobian is bounded on every
compact parameter/input set. This is a finite-horizon statement, not a
uniform-in-N or uniform-in-grid theorem.

**Proof.** Logistic and softplus are smooth. Boundary invariance keeps the
reset gap away from the endpoints. The reflected fields are analytic on
this gap interval, C(L)>0, and their risk denominator is at least
1-exp(-r tau)>0. The B3 partition is C2 across integer shift knots:
adjacent cubic pieces agree through their second derivatives; a coefficient
entering or leaving the support has zero value and first two derivatives.
Its partition sum is exactly one in real arithmetic. The floor used to
enumerate four weights does not destroy this globally C2 function.
The law and controller are finite sums/products/compositions of these
functions. Induction over N and the affine readout prove C2. Compactness
then bounds the Jacobian. The log-sum-exp cross-entropy is smooth.
Classification argmax and correct counts are not included in this claim. ∎

The proof uses the exact nominal boundary map in (1). The native two-end
evaluation, LOW+SPAN*s for s<=.5 and HIGH-SPAN*(1-s) otherwise, is a stable
evaluation of that map when HIGH=LOW+SPAN as real constants. Its purpose
is endpoint accuracy without clipping. It does not give derivatives to
rounding or imply exact identities between independently rounded constants.

## 2. Exact phase partial derivatives

Let H(y) be the reflected discounted hit transform, psi=2H-H²,
g=R_reset-b, delta=exp(-r tau), m=1-delta, and

\[
\mathcal D=1-\delta\psi(g)=m+\delta[1-H(g)]^2,\quad
\mathcal A=m/\mathcal D,\quad S_C=C(L).
\]

Define I=(Qb+D C''(0))/r and V_reset=I+C(g). Spatial primes below mean
derivatives with respect to y, evaluated at g when indicated. Then

\[
I_b=Q/r,\qquad (V_{\rm reset})_b=Q/r-C'(g),
\]

\[
\mathcal D_b=\delta\psi'(g),\qquad
\mathcal A_b=-\mathcal A\,\frac{\delta\psi'(g)}{\mathcal D}.
\tag{3}
\]

Here psi'<=0, so A_b>=0. All physical parameters and L are fixed:

\[
\partial_b S_C=0,\qquad \partial_{\theta_j}S_C=0
\quad\text{for all 166 trainable coordinates.}
\tag{4}
\]

This does not apply to future learning of r, sigma, L or another physical
parameter. Such an extension must include the quotient term
d(C/S_C)=dC/S_C-C dS_C/S_C² and all other physical dependencies.

For grid positions y_j=(j+.5)dx and remaining ages u_k=(k+.5)dt, put
z_k=exp(-r u_k). The phase coefficients and their b derivatives are:

| Coefficient | Value | b derivative |
| --- | --- | --- |
| c_j, active Call | C(y_j)/S_C | 0 |
| q_j, active Risk | A psi(y_j) | A_b psi(y_j) |
| c^a_k, age Call | [z_k V_reset-I]/S_C | [z_k(Q/r-C'(g))-Q/r]/S_C |
| q^a_k, age Risk | z_k A psi(g) | z_k[A_b psi(g)-A psi'(g)] |

The age-Risk derivative also equals

\[
(q^a_k)_b=-z_k\mathcal A\,\psi'(g)/\mathcal D.
\tag{5}
\]

That equality is a useful independent sign/normalization check.
The active Call coefficient has no direct b derivative because y-grid
positions are fixed in the moving frame. The law's dependence on boundary
motion is handled by the probability-state derivative, not by inserting
an additional -C'(y_j) here.

Writing F_C=sum p_j c_j+sum a_k c^a_k and
F_R=sum p_j q_j+sum a_k q^a_k gives

\[
(F_C)_b=\sum_k a_k(c^a_k)_b,\qquad
(F_R)_b=\sum_jp_j(q_j)_b+\sum_ka_k(q^a_k)_b.
\tag{6}
\]

The partials with respect to active and age masses are exactly the
corresponding coefficient vectors in the table. Hence the phase JVP is

\[
\dot F_C=(F_C)_b\dot b+c^T\dot p+(c^a)^T\dot a,
\quad
\dot F_R=(F_R)_b\dot b+q^T\dot p+(q^a)^T\dot a.
\tag{7}
\]

For output cotangents xi_C,xi_R, its VJP adds
xi_C(F_C)_b+xi_R(F_R)_b to bar_b,
xi_C c+xi_R q to bar_p, and
xi_C c^a+xi_R q^a to bar_a.

For completeness, second boundary derivatives exist explicitly:

\[
(V_{\rm reset})_{bb}=C''(g),\quad
\mathcal A_{bb}=\mathcal A\left[
 2\delta^2\frac{\psi'(g)^2}{\mathcal D^2}
 +\delta\frac{\psi''(g)}{\mathcal D}\right].
\]

Thus (c^a_k)_bb=z_k C''(g)/S_C and
(q^a_k)_bb=z_k[A_bb psi(g)-2 A_b psi'(g)+A psi''(g)].
Mass dependence is linear; mixed b/mass derivatives are the table's
coefficient derivatives. These expressions also show why smooth pasting
at a spatial endpoint does not erase the reset-boundary derivatives.

## 3. Reflected law JVP and VJP

For one cell let T(v) be the active transition matrix without release.
Its column j has diagonal

\[
s_j=1-dt\{1_{j<M-1}r_++1_{j>0}r_-+1_{j=0}k\},
\qquad k=2D/dx^2,
\]

right-neighbor entry dt r_+ when j<M-1, and left-neighbor entry dt r_-
when j>0. Its bottom-column missing mass enters the age queue. The step is

\[
b^+=b+dt\,v,\quad p^+=T(v)p+a_0w(b^+),\quad
a_k^+=a_{k+1}\ (k<A-1),\quad a_{A-1}^+=dt\,k\,p_0.
\tag{8}
\]

Velocity is an independent input to this law substep. Holding all physical
constants fixed,

\[
\dot r_+=-\dot v/(2dx),\quad
\dot r_-=\dot v/(2dx),\quad
\dot b^+=\dot b+dt\,\dot v,
\]

\[
\dot p^+=T(v)\dot p+\dot T(v)p+
 \dot a_0w(b^+)+a_0 w_b(b^+)\dot b^+.
\tag{9}
\]

The age JVP shifts dot_a in the same way and has final entry dt k dot_p_0.
The lower-event JVP is dt k dot_p_0. The returned-upper diagnostic has JVP
dt k dot_p_(M-1); it is a bookkeeping quantity of the wrapper, not an
additional physical spike or an escape-state degree of freedom.

For a VJP, let z,eta,beta be cotangents of p^+,a^+,b^+. Define

\[
\widetilde\beta=\beta+a_0\sum_jz_j w_{b,j}(b^+).
\]

The complete law pullback is

\[
\bar b\mathrel{+}=\widetilde\beta,\qquad
\bar a_0\mathrel{+}=\sum_jz_j w_j(b^+),\qquad
\bar a_k\mathrel{+}=\eta_{k-1}\quad(k\ge1),
\]

\[
\bar p_j\mathrel{+}=s_jz_j+
 1_{j<M-1}dt\,r_+z_{j+1}+
 1_{j>0}dt\,r_-z_{j-1}+
 1_{j=0}dt\,k\,\eta_{A-1},
\tag{10}
\]

\[
\bar v\mathrel{+}=dt\,\widetilde\beta+
\frac{dt}{2dx}\left[
 \sum_{j>0}p_j(z_{j-1}-z_j)
 -\sum_{j<M-1}p_j(z_{j+1}-z_j)\right].
\tag{11}
\]

The negative right-neighbor sign follows from relative drift mu-v.
The new-frame reset sends its boundary derivative to both old b and v:
the latter has the extra factor dt. Both killing rates are constant in v.
If an objective separately seeds lower events with xi_e or returned upper
with xi_u, add dt k xi_e to bar_p_0 or dt k xi_u to bar_p_(M-1).
The implemented network VJP seeds logits only, so these extra terms are zero.

Equivalently, the implementation may transpose the old absorbing step,
using the new top-active cotangent as the old escape-output cotangent.
Returning that mass adds dt k z_(M-1) to the old top-input cotangent,
exactly cancelling its old outgoing-kill term. Input escape stays fixed
zero. This explains the explicit top-return term in reverse_law.rs.

The B3 derivative must include the deposit's partition normalization:
if unnormalized weights are u_j and U=sum u_j, then

\[
w_{b,j}=(u_{b,j}U-u_j U_b)/U^2.
\tag{12}
\]

For the exact cardinal partition U=1 and U_b=0. Keeping (12) also follows
the native normalization algebra and preserves its explicit dependency.
At B3 knots the first and second derivatives match; no surrogate derivative
of a floor or a threshold step is required.

## 4. Controller, readout and initial-state credit assignment

After the law pullback, v=rho(t-b) adds -rho bar_v to old bar_b and gives

\[
\bar d_i=\rho S\,\sigma'(d_i)\bar v_i.
\tag{13}
\]

The controller then adds:

- bar_d_i to the bias gradient;
- x_j bar_d_i to lower input-weight gradients and U_ij bar_d_i to inputs;
- s_i bar_d_i to self-weight gradients and (2/S)w_i bar_d_i to bar_b_i;
- s_l bar_d_i to upper cross-weight gradients and
  (2/S)W_il bar_d_i to each old lower bar_b_l;
- -g_C bar_d_i and +g_R bar_d_i as the two phase cotangents;
- -sigma(raw_g_C) F_C bar_d_i and
  +sigma(raw_g_R) F_R bar_d_i to the two raw-gain gradients.

Apply the phase VJP (7) to complete the old-state cotangent.
Cross-layer cotangents go to the same old boundary vector. Sending them
through a newly updated lower boundary would differentiate another network.

Let N be the number of steps. Features 0..3 are means of post-step normalized
upper boundaries, and features 4..7 are the final normalized upper boundaries.
For a logit seed lambda and readout l=W_head^T f+c_head:

\[
\bar W_{{\rm head},jk}=f_j\lambda_k,\quad
\bar c_{{\rm head},k}=\lambda_k,\quad
\bar f_j=\sum_k W_{{\rm head},jk}\lambda_k.
\tag{14}
\]

Each reverse step adds (2/S) bar_f_j/N to its post-step upper boundary
cotangent. The final state additionally receives (2/S) bar_f_(j+4).
This specifies the readout timing, including the last step's two contributions.

Initialization is another reset deposit, so its complete pullback is

\[
\bar\theta_{{\rm init},i}
=S\sigma'(\theta_{{\rm init},i})
\left[\bar b_{i,0}+\sum_j\bar p_{i,j,0}w_{b,j}(b_{i,0})\right].
\tag{15}
\]

The initial age and escape states are fixed zero. Omitting the second term
in (15) would lose the initial probability law's boundary dependence.
The retained-primal Linearization binds the same immutable network and
input slice, and pulls every one of the 166 parameters and all 5N input
coordinates back in one reverse sweep. For fixed dimensions the work and
retained trace storage are linear in N. This is full backpropagation through
the discrete recurrence, not a replacement for it.

## 5. A computable finite-horizon Jacobian bound

The following bounds concern the exact analytic model. They give a finite
number from actual parameters and inputs without assuming contraction.

### Uniform local phase constants

Put kappa=-k_minus>0, g_min=.25, g_max=.65,
z=exp(-kappa g_max), D_min=1-delta psi(g_min), and
A_max=(1-delta)/D_min. Reflection gives
H(y)>=exp(-kappa y) and -H'(y)<=kappa H(y).
Since z>.5 on the reset interval,

\[
|\psi'(g)|\le P_\psi=2\kappa z(1-z).
\]

For the current constants,

\[
D_{\min}=.09082893660339917,\quad
\mathcal A_{\max}=.5369497576773436,\quad
P_\psi=.4689142723020519.
\]

Every Call mass coefficient has absolute value at most one, and every Risk
mass coefficient at most A_max. For age Call, this can be verified without
scanning states: V_reset is increasing in b; its endpoint values have
absolute value below .454, while |I|<.782 and C(L)>2.102, so the age
coefficient's absolute value is below .589. Active Call lies in [0,1].
Moreover (6) and (5) imply

\[
|(F_C)_b|\le
B_C=\frac{Q}{rS_C}[1-\delta z]<.461507,
\]

\[
|(F_R)_b|\le
B_R=\mathcal A_{\max}P_\psi/D_{\min}<2.772062.
\tag{16}
\]

For the second bound, an active derivative coefficient is at most
A_max delta P_psi/D_min; an age derivative coefficient is at most
A_max P_psi/D_min. Taking their maximum, rather than summing independent
mass-one bounds, gives (16).

### Transition and feedback comparison

Let B=max_i |dot_b_i| and
M_tan=max_i norm_1(dot_p_i,dot_a_i). A stochastic transition has induced
l1 norm one. Its velocity derivative has column l1 norm at most dt/dx.
The B3 derivative satisfies norm_1(w_b)<=3/(2dx). Thus

\[
\|\dot m_i^+\|_1\le\|\dot m_i\|_1+
(dt/dx)|\dot v_i|+[3a_{i,0}/(2dx)]|\dot b_i^+|.
\tag{17}
\]

Total probability tangent remains exactly zero when initially zero.
Define, using the actual self/cross weights and positive gains,

\[
L_b=\max_i\left\{\frac2S\left(|w_i|+
1_{i\ge4}\sum_l|W_{il}|\right)+g_{C,i}B_C+g_{R,i}B_R\right\},
\quad
L_m=\max_i\{g_{C,i}+\mathcal A_{\max}g_{R,i}\}.
\tag{18}
\]

Let F bound the infinity norm of body-parameter and input perturbations,
and X bound the input magnitudes over the prescribed sequence. One explicit
direct forcing bound is

\[
L_f=\max_i\left\{3+\mathcal A_{\max}
 +1_{i<4}\left(5X+\sum_j|U_{ij}|\right)+4\,1_{i\ge4}\right\}.
\tag{19}
\]

It uses |s|<=1, |F_C|<=1, |F_R|<=A_max and softplus'<=1.
Separate parameter/input norms can sharpen (19); no estimate is hidden in it.
Then |dot_d_i|<=L_b B+L_m M_tan+L_f F.

Set

\[
\alpha=1-\rho dt+\rho dt\,S L_b/4,\quad
\beta=\rho dt\,S L_m/4,\quad f=\rho dt\,S L_f/4,
\]

\[
u_b=\rho(1+S L_b/4),\quad u_m=\rho S L_m/4,\quad
u_f=\rho S L_f/4,\quad c_n=\frac3{2dx}\max_i a_{i,0,n}.
\]

Equations (1), (17)-(19) give the nonnegative comparison recurrence

\[
\binom{B_{n+1}}{M_{{\rm tan},n+1}}
\le
P_n\binom{B_n}{M_{{\rm tan},n}}+q_n F,\quad
P_n=\begin{pmatrix}
\alpha&\beta\\
(dt/dx)u_b+c_n\alpha&1+(dt/dx)u_m+c_n\beta
\end{pmatrix},
\quad
q_n=\binom f{(dt/dx)u_f+c_nf}.
\tag{20}
\]

Here rho dt=.01875, rho dt S/4=.001875, dt/dx=.25 and c_n<=30.
Initial bounds are B_0<=.1F and M_tan,0<=30 B_0<=3F.
Products of the explicit matrices P_n and the corresponding finite sums
of q_n bound the entire trajectory Jacobian. A recorded release mass can
be used for c_n, or 30 gives a trajectory-independent conservative bound.

If B_* bounds max_n B_n and H_head=max_k sum_j |W_head,jk|, then

\[
\|\dot l\|_\infty\le5H_{\rm head}B_*+9F
\tag{21}
\]

when F also bounds readout-parameter perturbations. There are eight readout
features of magnitude at most one and one bias. Cross-entropy has logit
gradient l1 norm at most two, so its directional derivative is bounded by
twice (21).

The matrices in (20) need not contract; their product can be very large.
Neither mass preservation nor bounded boundary velocity prevents a large
Jacobian. Also the reset constant 3/(2dx) diverges under refinement, so
(20) is not a continuum-gradient convergence theorem.

## 6. Full-network gradients are not stationary scalar sensitivities

For a single frozen boundary the profile has

\[
j_*(b)=\frac1{\tau+m(g)},\qquad
j_*'(b)=\frac{m'(g)}{[\tau+m(g)]^2},\qquad
K'(b)=-(1-\delta)Q/r-\delta C'(g).
\]

These describe a stationary, constant-boundary cell. The network objective
instead uses a finite trajectory, time-dependent boundaries, evolving
probability laws, lower-to-upper feedback and a learned readout.
Equations (7)-(15) propagate all those dependencies. Substituting j_*'(b)
for the law or controller reverse pass would differentiate a different
objective. It is valid only for an explicitly specified scalar objective
that depends on parameters solely through a frozen b.

## 7. Exact analytic fields versus the sealed Taylor approximation

The frozen field source evaluates E(z)=exp(z)-1-z with

\[
P_{24}(z)=\sum_{n=2}^{24}z^n/n!\quad (|z|\le1/2),
\]

and E(z) outside that interval. Its real-arithmetic branches do not meet
exactly at |z|=.5. This issue is separate from floating-point rounding.
For the fixed physical constants, the positive-root reset argument exceeds
.5 throughout g in [.25,.65]. The negative-root argument crosses -.5 at

\[
b_* = R_{\rm reset}+\frac1{2k_-}
     =-.05-\sqrt5/8
     \simeq-.3295084971874737.
\tag{22}
\]

This point is inside the allowed boundary interval. Therefore a global
C2 theorem about the literal Taylor/exp real program would be false.
On a neighborhood where every sampled reset argument stays off that switch,
the branch program is locally C2, including across B3 knots. Its derivative
still differs slightly from the analytic C' used by the reverse code.

### Explicit truncation bounds

For |z|<=a=.5 and j=0,1,2, the exponential Taylor remainder gives

\[
|E^{(j)}(z)-P_{24}^{(j)}(z)|
\le\epsilon_j=\frac{2a^{25-j}}{(25-j)!},
\tag{23}
\]

using exp(a)<2. Numerically, conservative bounds are

| j | epsilon_j |
| ---: | ---: |
| 0 | 3.842682e-33 |
| 1 | 1.921341e-31 |
| 2 | 9.222437e-30 |

Let A_+,A_- be the two Call exponential coefficients, with A_++A_-=1.
The stable Call expression is

\[
C(y)=-\frac Qr\left[
 A_+\frac{E(k_+y)}{k_+}+A_-\frac{E(k_-y)}{k_-}\right].
\]

Its uniform Taylor-only value error is at most

\[
\epsilon_C=\frac Qr
\left(\frac{A_+}{k_+}+\frac{A_-}{|k_-|}\right)\epsilon_0.
\tag{24}
\]

At y=L both arguments lie outside the Taylor branch, so this approximation
does not change S_C. At y=0 the second derivative is represented exactly
by the retained quadratic term, so it does not change I either.
Risk and MFPT have no occurrence of this Taylor helper.

For a reset on either open branch, its exact branch derivative differs
from the analytic reset derivative by at most
(Q/r) A_- epsilon_1; the second derivative difference is at most
(Q/r) A_- |k_-| epsilon_2. Consequently, for a probability law of mass one:

| Local comparison, isolating Taylor truncation | Conservative absolute bound |
| --- | ---: |
| Native-approximate Call observation versus analytic Call observation | 3.88e-33 |
| Analytic b partial versus the Taylor branch's b partial of Call observation | 1.83e-31 |
| Analytic bb partial versus the Taylor branch's bb partial of Call observation | 8.30e-30 |

The mass-coefficient value errors obey the first bound; mixed b/age-mass
partial errors obey the second. At b_* itself there need not be a derivative
of the branch program: (23)-(24) bound its one-sided value/derivative
discrepancies, not a nonexistent derivative at its jump.

These bounds compare mathematical expressions while evaluating all other
operations exactly. They do not include IEEE rounding, rounded constants,
libm error, or amplification by the full network. The native mass partials
use its computed phase coefficients; its boundary partial uses the analytic
C'. Thus its description is **analytic field derivatives evaluated
numerically along a retained primal**, with the stated approximation scope.
Finite-difference qualification measures numerical agreement and does not
turn this discrepancy into an exact zero.

For example, the value discrepancy in (24), divided by S_C and multiplied
by g_C, is a bounded extra controller-drive forcing between the analytic
and branch-approximate values at the same state. A finite comparison such
as (20), with constants valid along both paths, can propagate that forcing.
It does not supply a uniform small output or gradient error without those
actual amplification bounds.

A future separately versioned C2 blend could remove the real branch jump.
Its derivatives would have to include derivatives of the blending weight,
and it would require new numerical qualification. The sealed fields are
not changed in this work.

## 8. Implementation and qualification boundary

The source VJP correctly includes reflected top return, lower FIFO entry,
age shifting, the new-boundary reset, both phase derivatives, raw-gain
chain rules, all old-frame cross-layer paths, the mean/final readout and
the initial B3 deposit. These are first-order reverse equations, not a
stored full Jacobian or a basis-JVP enumeration.

This document proves the analytic equations and checks the source formulas.
It does not report a native experiment or a trained reflected model.
The independent qualification plan must still verify retained/omitted
primal consistency, nontrivial law and phase cotangents, all parameter
and selected input gradients, and mass/endpoint behavior with recorded
costs. Neither finite-horizon C2 nor (20) establishes global contraction,
infinite-horizon gradient stability, continuum convergence, or an advantage
in task quality or training time.
