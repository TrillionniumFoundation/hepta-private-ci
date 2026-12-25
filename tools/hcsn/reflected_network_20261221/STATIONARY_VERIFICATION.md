# Verification of a stationary reflected delayed-impulse problem

The proposed Call field does verify a stationary control problem under the
assumptions below. This is a continuous, single-cell theorem. It does not
assert optimality of the learned moving-boundary network or of the finite-grid
implementation. No experiment is needed for the proof.

The analytic fields are specified in
[REFLECTING_UPPER_PROFILE.md](../../../research/hcsn_audit_20261221/REFLECTING_UPPER_PROFILE.md).
This document adds verification to its continuation and matching identities,
with a precise set of admissible competitors.

## 1. Fixed environment and admissible interventions

Fix D>0, sigma=sqrt(2D), r>0, Q>0, tau>0 and mu in R. Choose a finite b,
L>0, an upper reflecting wall H=b+L, and a fixed reset point R_reset
strictly between b and H. Once chosen, H, b and all physical parameters
remain constant. The cost K is the compatible positive constant below.

An active particle starts at any finite x<=H. Between interventions,

\[
dX_t=\mu\,dt+\sigma\,dW_t-d\ell^H_t,\qquad X_t\le H,
\tag{1}
\]

where ell^H is the upper Skorokhod regulator, increasing only at X=H.
There is no lower reflection. An intervention at stopping time S_n pays
K immediately and starts a compulsory refractory interval of length tau.
No running payoff is earned during that interval. At S_n+tau the particle
restarts at R_reset.

Admissible policies are nonanticipating stopping sequences in a filtration
under which W is Brownian, with S_(n+1)>=S_n+tau, and interventions allowed
only while active. Stopping further interventions is represented by
S_n=infinity; S_1=0 is allowed. Controls cannot alter mu, sigma, H, the
reset point, the refractory duration or the payoff rule. Randomization
is allowed if it preserves these filtration assumptions.

Let A_t indicate the active state. The objective is

\[
J(\pi;x)=E_x\left[
\int_0^\infty e^{-rt}A_t QX_t\,dt
-\sum_{n:S_n<\infty}e^{-rS_n}K\right].
\tag{2}
\]

Both terms are integrable for every admissible policy, as proved in
section 3. The class does not hide an unproved transversality assumption.

## 2. Candidate and the stationary QVI

Let C be the reflected profile on [0,L] with q=C' solving

\[
(r-\mu\partial_y-D\partial_{yy})q=Q,\quad q(0)=q(L)=0,\quad
C(y)=\int_0^y q(z)\,dz.
\]

The explicit two-exponential expression in the profile note gives

\[
0<q(y)<Q/r\ (0<y<L),\quad C(0)=q(0)=q(L)=0,\quad C''(0)>0,
\]

\[
(r-\mu\partial_y-D\partial_{yy})C=Qy-D C''(0).
\tag{3}
\]

Define

\[
I=\frac{Qb+D C''(0)}r,\quad g=R_{\rm reset}-b,\quad
\delta=e^{-r\tau},\quad K=\delta[I+C(g)]-I>0.
\tag{4}
\]

The candidate active-state value is

\[
V(x)=\begin{cases}
I,&x\le b,\\
I+C(x-b),&b<x\le H.
\end{cases}
\tag{5}
\]

The delayed intervention operator is constant:

\[
\mathcal M V(x)=-K+\delta V(R_{\rm reset})=I.
\tag{6}
\]

Hence V>=M V, with equality exactly for x<=b. On b<x<H,
L V-rV+Qx=0, where L=mu d/dx+D d²/dx². On x<b the residual is

\[
Qx-rI=Q(x-b)-D C''(0)<0.
\tag{7}
\]

Away from b the candidate therefore satisfies

\[
\min\{rV-\mathcal LV-Qx,\ V-\mathcal MV\}=0,\qquad V'(H)=0.
\tag{8}
\]

At b, V is C1 and piecewise C2. Equation (8) has its viscosity or
equivalent verification interpretation, rather than two classical second
derivatives assigned to the same point. Explicitly, a smooth test function
touching V from above at b has derivative zero and second derivative at
least C''(0); the first term in (8) is then nonpositive. A test function
touching from below has derivative zero and second derivative at most
zero, so the minimum in (8) is zero. These are the subsolution and
supersolution inequalities; the obstacle term is zero in both cases.

The candidate satisfies

\[
|V(x)|\le B_V=\max\{|I|,\ |I+C(L)|\},\qquad |V'(x)|\le Q/r.
\tag{9}
\]

Its derivative is Lipschitz: C'' is bounded on [0,L], V'=0 below b,
and the derivatives match at b.

## 3. Integrability for the entire admissible class

The refractory condition implies S_n>=(n-1)tau when S_n is finite.
Thus the discounted cost sum is bounded pathwise:

\[
\sum_n e^{-rS_n}K\le K/(1-\delta).
\tag{10}
\]

Consider the active episode containing time t. It began at u<=t from
z equal to either x or R_reset. Its upper-reflection solution is

\[
\xi_s=z+\mu(s-u)+\sigma(W_s-W_u),\qquad
X_t=\xi_t-\sup_{u\le s\le t}(\xi_s-H)^+.
\]

Writing Z_0=max(|x|,|R_reset|) and M_t=sup_(0<=s<=t)|W_s| gives the
policy-independent pathwise bound

\[
A_t|X_t|\le2Z_0+|H|+2|\mu|t+4\sigma M_t.
\tag{11}
\]

It remains valid for random release times, since M_t covers the full
interval [0,t]. Doob's L2 bound gives E M_t<=2 sqrt(t), hence

\[
\sup_\pi E\int_0^\infty e^{-rt}A_t|QX_t|\,dt
\le Q\left[
\frac{2Z_0+|H|}{r}+\frac{2|\mu|}{r^2}
+\frac{4\sigma\sqrt\pi}{r^{3/2}}\right]<\infty.
\tag{12}
\]

This proves absolute flow integrability even for policies that wait below
b or never intervene, and justifies the limiting expectations below.

## 4. Verification inequality, including delay and local time

Extend the candidate to a refractory state with remaining time s:

\[
U({\rm active},x)=V(x),\qquad
U({\rm refractory},s)=e^{-rs}V(R_{\rm reset}).
\tag{13}
\]

While refractory, s decreases at unit speed and -U_s-rU=0.
At release, U(ref,0)=V(R_reset), so there is no value jump.
If a release and another intervention coincide, take the release first;
X_pre below denotes the active state before that decision, namely R_reset
for such an immediate repeat. Each intervention's discounted change,
including its paid cost, is

\[
e^{-rS_n}\{U({\rm ref},\tau)-K-V(X_{S_n}^{\rm pre})\}
=e^{-rS_n}[I-V(X_{S_n}^{\rm pre})]\le0.
\tag{14}
\]

Apply generalized Itô on active episodes to the C1, piecewise-C2 function
V. It may be extended constantly above H solely for this formula; V'(H)=0
makes that extension C1 as well. At b its derivative has no jump, so the
Itô--Tanaka local-time coefficient [V'(b+)-V'(b-)]/2 is zero.
Nondegeneracy sigma>0 and the occupation-time formula give zero active
Lebesgue time at b. The second-derivative representative at that point
therefore does not affect the dt integral. Upper reflection contributes
-V'(H)dell^H=0.

Count a possible intervention at zero as an initial jump and define

\[
Z_t=e^{-rt}U_t+\int_0^t e^{-rs}A_sQX_s\,ds
       -\sum_{S_n\le t}e^{-rS_n}K.
\tag{15}
\]

On active intervals its finite-variation drift is
e^(-rt)[L V-rV+QX]<=0; on refractory intervals it is zero.
Every intervention jump is nonpositive by (14), and release jumps vanish.
The stochastic integral is a true square-integrable martingale, since

\[
E\int_0^\infty e^{-2rt}A_t\sigma^2 V'(X_t)^2\,dt
\le\frac{\sigma^2(Q/r)^2}{2r}<\infty.
\tag{16}
\]

Left-continuous versions of the active indicator and pre-jump state may
be used for this integral; values at intervention instants do not change
it. Equations (10)-(12) give integrability of the finite-variation terms.
Discounted candidate-value jumps are integrable as well: each is bounded
by 2B_V+K and their discount factors form a geometrically bounded sum.
Thus E Z_t<=V(x).

The terminal term satisfies |e^(-rt)U_t|<=e^(-rt)B_V and converges uniformly
to zero. Taking t to infinity, using (10) and (12), proves

\[
J(\pi;x)\le V(x)\qquad\text{for every admissible }\pi.
\tag{17}
\]

The delay is essential to the accounting: replacing U(ref,tau) in (14)
by V(R_reset) without its discount changes the control problem.

## 5. Attainment by the threshold policy

Let pi_b intervene immediately when active X<=b, wait tau, reset to
R_reset, and repeat. Starting above b, its first intervention is the
lower hitting time of the diffusion reflected at H. Its mean from
y=x-b in (0,L] is finite:

\[
m(y)=-\frac y\mu+\frac D{\mu^2}
 [e^{\mu L/D}-e^{\mu(L-y)/D}]
\]

for mu nonzero, with limit (2Ly-y²)/(2D) when mu=0.
The bounded nonnegative solution of Lm=-1, m(0)=0, m'(L)=0 proves finite
mean and almost-sure hitting by stopped Itô and monotone convergence,
as detailed in the profile note.

Every later episode starts at g in (0,L) and has the same property.
The positive refractory time prevents finite-time accumulation of
interventions, so pi_b is admissible for every x<=H.
Under this policy, the active residual in section 4 vanishes almost
everywhere because active paths stay above b until a hit. At intervention
V=I, including an immediate initial intervention below b, so (14) is an
equality. All other terms in (15) were already martingale or zero terms.
Consequently E Z_t=V(x), and the same limiting argument gives

\[
J(\pi_b;x)=V(x)=\sup_\pi J(\pi;x).
\tag{18}
\]

This verifies the stated stationary delayed-impulse objective, beyond
satisfaction of value matching and smooth pasting alone.

## 6. Fixed environment and limits of the theorem

For each selected b the theorem fixes
(H,K)=(b+L,K(b)). It is an inverse calibration of a threshold-optimal
stationary model. Changing b while keeping L changes both the wall and
the compatible cost; it is not a comparison of thresholds in one
unchanged environment.

If H is fixed while b is varied, then L=H-b varies. Writing the cost
relation as K(b,L), the derivative is

\[
\frac d{db}K(b,H-b)=
\left.\partial_bK\right|_L-\left.\partial_LK\right|_b,
\]

\[
\left.\partial_LK\right|_b=
(\delta-1)\frac Dr\,\partial_L C''(0;L)
 +\delta\,\partial_L C(R_{\rm reset}-b;L).
\tag{19}
\]

The fixed-L derivative K_b=-(1-delta)Q/r-delta C'(g) is therefore
insufficient for fixed-H comparative statics.

A learned b(t) changes the fields over time, moves H(t)=b(t)+L and may
change the implied cost. Its verification needs the corresponding time
derivatives, enlarged state and control problem. Equation (18) does not
make that coupled sigmoid controller globally optimal. Nor does it
establish optimality for the discretized FV/FIFO transition, whose
sampled fields do not solve the discrete QVI exactly.

The value functions verified here are V and U. The neural Call observation
uses their centered, scaled versions, subtracting I and dividing by C(L).
That feature convention does not identify C alone with the value of the
unchanged payoff (2).

Only the Call objective (2) has been verified here. The Risk field remains
a separately specified source/cost observable unless its own control
problem is defined and verified. This is neither a vanilla-option payoff
claim nor a classification, training-speed or weight-editing result.
Earlier failed editing experiments retain their original interpretation.
