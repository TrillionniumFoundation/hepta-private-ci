# Conditional orbit, boundary-event and phase derivatives

## Scope and prior work

The frozen `fixed_upper_phase_20261222` already derives Hopf conditions and
gives a separate sufficient existence argument using boundedness, a unique
repelling equilibrium and the planar limit-set theorem. `phase_pulse` already
computes nine cycles and their transverse multipliers. Those are not new here.
This module connects one of its actual boundary-crossing cycles to independent
physical parameter derivatives and a normalized asymptotic phase covector.
It does not prove that a floating-point shooting root is an exact orbit.

The dynamics are the existing added recovery model, not the finance paper's
equity dynamics. Put/default terminology does not change the mathematical
identity of its borrowed stationary Call and renewal-Risk fields:

\[
F(z,p)=\binom{u-\kappa x-Ac(x;b)-BP(x;b)-v}{\epsilon(x-\gamma v)},
\quad z=(x,v),\quad p=(u,B,b).
\]

Here b is held. This is not the three-state moving-boundary discretization.
The original endpoint-constant fields are jointly C1 in (x,b), including x=b
and x=H; they are generally not C2. Existing shape derivatives give
c_b=c_K K_b and P_b=P_K K_b with fixed H and the varying Call normalization.
Outside the interval c_b=0; Risk retains its boundary-dependent endpoint
amplitude. Crossing b has continuous state/vector field and identity saltation.
There is no hard reset or refractory trajectory in this model.

## A conditional local theorem

Assume an exact nonconstant periodic orbit of this C1 flow, an upward section
crossing h(z,p)=x-b=0 with n.F>0, and an isolated full return on the chosen
downward-then-upward event branch. Use section coordinate q=v and initial
chart z0(q,p)=(b,q). Let the scalar return be R(q,p), its time T(q,p), and
let R(q*,p*)=q*. If 1-R_q !=0, the implicit function theorem gives locally
unique C1 continuations of this orbit branch, section coordinate and period.
This is local uniqueness of a branch, not uniqueness of all cycles or basins.

At fixed integration time, Phi_dot=F_z Phi, Phi(0)=I, and
S_dot=F_z S+F_p with S(0)=[(0,0),(0,0),(1,0)]. Explicit matrices are

\[
F_z=\begin{pmatrix}-\kappa-Ac_x-BP_x&-1\\\epsilon&-\epsilon\gamma\end{pmatrix},
\quad F_p=\begin{pmatrix}1&-P&-Ac_b-BP_b\\0&0&0\end{pmatrix}.
\]

At the actual return, let a=Phi e_v, f=F(z(T),p), and h_p=(0,0,-1).
Differentiating the event equation and then the returned recovery state gives

\[
T_q=-\frac{n^Ta}{n^Tf},\qquad T_p=-\frac{n^TS+h_p}{n^Tf},\qquad
R_q=e_v^T(a+fT_q),\qquad R_p=e_v^T(S+fT_p).
\]

Thus the complete periodic-orbit derivatives are

\[
q_p=\frac{R_p}{1-R_q},\qquad \mathcal T_p=T_p+T_q q_p.
\]

Both the moving section chart and h_p are required for b derivatives. Merely
reading the terminal ODE sensitivity misses the event-time terms. The path
derivative at fixed time is S(t)+Phi(t)e_v q_p. At normalized cycle position
s=t/T it additionally contains F(z(t),p)s T_p_total. These formulas apply to
the continuous flow, not differentiation of the adaptive solver's decisions.

These return operators can also compose a finite event sequence: q_next=R(q,p)
and t_next=t+T(q,p) imply q_next,p=R_q q_p+R_p and
t_next,p=t_p+T_q q_p+T_p. This supplies local event-time learning derivatives
as long as every traversed branch remains transverse; it is not evidence of a
trained network. For steady-cycle initialization these reduce to q_p above
and the kth event's parameter derivative k times the total period derivative.

## Stable phase and a finite-return identity

For an attracting planar orbit let M=Phi(T) and 0<mu=R_q<1. Autonomy gives
M F0=F0; Liouville's formula gives mu=det M=exp(integral trace(F_z) dt).
The simple unit multiplier is essential. The bordered system

\[
\begin{pmatrix}M^T-I&n\\F_0^T&0\end{pmatrix}
\binom{Z_0}{\lambda}=\binom0{1}
\]

is invertible: left-multiplying its first equation by F0 forces lambda=0,
and the remaining nullspace is one-dimensional. It sets Z0.F0=1, in units
of physical time per state, not radians. Evolve Z_dot=-F_z^T Z; then Z is
periodic and Z.F=1. This is the established adjoint phase method [1,2], not
a new optimization or phase-reduction algorithm. For a differentiated orbit
W, d(Z.W)/dt=Z.F_p; differentiating closure yields the independent identity

\[
\mathcal T_p=-\int_0^T Z(t)^T F_p(t)\,dt.
\]

Let t_k(z) denote the kth future upward crossing on the same local event
branch and E_k=-grad_z t_k at the cycle's section point. In two dimensions,

\[
E_k=\frac{(M^k)^Tn}{n^TF_0}
    =Z_0+\mu^k\left(\frac{n}{n^TF_0}-Z_0\right).
\]

Proof: E0.F0=Z0.F0=1, so E0-Z0 belongs to the one-dimensional transverse
left eigenspace of M. This exact linearized finite-k identity avoids confusing
a one-crossing timing response with the asymptotic phase response. Finite kicks
still have nonlinear remainder. It neither constructs global isochrons nor
removes the neutral phase direction, secular phase errors or long-horizon
learning difficulties. Nonautonomous drives and coupled networks need their
own variational equations; hard resets need the appropriate jump conditions [2].

## Conditioning and what the numerical evidence can establish

Small n.F amplifies event errors; small |1-R_q| amplifies orbit continuation
errors. The implementation explicitly rejects unresolved versions of both.
The adjoint phase API additionally requires a numerically attracting return.
As mu tends to one, finite-return convergence becomes slow even if all local
values remain finite. A no-return or finite Newton-budget failure is not a
proof that no periodic orbit exists.

For an exact scalar return mapping an invariant interval into itself with
sup|R'|<=rho<1, Banach's theorem bounds shooting error by |R(q)-q|/(1-rho).
Here the experiment does not enclose that supremum or the ODE truncation error;
its pointwise multiplier cannot be substituted for rho in a proved bound.
Three solver tolerances, two finite-difference steps, the separately integrated
adjoint identity, actual kick replays and explicit negative controls provide
numerical cross-checks. They are not interval existence/stability validation.
C1 contacts also preclude asserting global eighth-order error just from the
DOP853 method name. Binary64 and adaptive-event rounding remain limitations.

## Primary references

[1] H. Nakao, *Phase reduction approach to synchronization of nonlinear
oscillators*, Contemporary Physics 57, 188-214 (2016), author version
https://arxiv.org/pdf/1704.03293 . The introduction identifies the established
adjoint method; the review derives smooth-flow phase reduction.

[2] S. Shirasaka, W. Kurebayashi, H. Nakao, *Phase reduction theory for hybrid
nonlinear oscillators*, Physical Review E 95, 012212 (2017), DOI
10.1103/PhysRevE.95.012212, author-hosted PDF
https://www.k.sc.e.titech.ac.jp/members_personal/nakao/papers/PhysRevE.95.012212.pdf .
Page 1, introduction, states the C1 smooth-flow adjoint and normalization;
the later hybrid construction explains why actual jumps require extra treatment.
