# Incremental stability of a continuous free-boundary encoder

This package adds a stable encoder profile to the existing moving-phase
construction. It leaves the oscillatory profile and all earlier code unchanged.
The metric was selected during numerical exploration and is then checked by
exact inequalities; this is not an automatic completeness claim about all
possible metrics. No task labels, fitting, or performance comparison enter
these qualifications.

## 1. Actual nonlinear difference dynamics

Use the existing fixed physical wall, invariant boundary box, and C1 extended
Call/Risk fields. The phase equations are

$$
\dot x=u-\kappa x-Ac(x;b)-BP(x;b)-v,\qquad
\dot v=\epsilon(x-\gamma v),\qquad
\dot b=\lambda(t-b).
$$

Here t denotes the target boundary, not time. The positive field assumptions
and global derivative bounds are proved in
[the existing implicit-cell theory, section 2](../fixed_upper_moving_implicit_edit_20261222/THEORY.md).
Write those bounds as 0<=c_x<=Sc, -Sp<=P_x<=0,
|c_b|<=Scb, |P_b|<=Spb. They include both constant endpoint extensions.
The present code independently evaluates their closed-form endpoint bounds
with mpmath interval arithmetic and rounds each upper endpoint upward to an
exact decimal rational. The boundary-box endpoints are the actual stored
binary64 values, treated as exact inputs.

For two solutions with the same drive and the same prescribed boundary path,
the mean-value theorem gives a two-state difference equation with

$$
\dot z=J(a(s))z,\qquad
J(a)=\begin{pmatrix}a&-1\\\epsilon&-\epsilon\gamma\end{pmatrix},\qquad
a\in[-\kappa-A S_c,-\kappa+B S_P]=[a_-,a_+].
$$

This holds for every state, including contacts. It permits an arbitrary common
boundary path inside the box and locally integrable common drives. It does not
require small drive amplitudes or freezing the nonlinear Jacobian.

For a positive metric M, it suffices to check only the two endpoint inequalities

$$
J(a_\pm)^TM+MJ(a_\pm)+2\rho M\prec0.
$$

Affineness in a then gives ||z(s)||M <= exp(-rho s)||z(0)||M.
For distinct boundaries and drives, with g>=sqrt(M11) and
Fb=A Scb+B Spb, the differential comparison is

$$
D^+r\le-\rho r+g(|\Delta u|+F_b|\Delta b|),\qquad
D^+|\Delta b|\le-\lambda|\Delta b|+\lambda|\Delta t|.
$$

Thus N=r+s|Delta b| contracts at rate rho for equal drive/target signals
whenever lambda>rho and s>=g Fb/(lambda-rho). Different signals enter the
corresponding convolution bound, with gains g and s lambda. These are
incremental statements, not merely bounds on individual-state energy.

## 2. The discrete RK4 map needs its own proof

Let h be one RK4 substep and a1,...,a4 its four actual state slopes. Its
phase-state Jacobian is obtained by differentiating the existing four stages:

$$
K_1=J_1,\quad K_2=J_2(I+hK_1/2),\quad
K_3=J_3(I+hK_2/2),\quad K_4=J_4(I+hK_3),
$$
$$
D\Psi_h=I+h(K_1+2K_2+2K_3+K_4)/6.
$$

This matrix is separately affine in each ai. Hence it is a convex combination
of its 16 endpoint matrices. If every vertex satisfies
q^2 M - (D Psi)^T M (D Psi) positive definite, every possible nonlinear stage
combination has induced M norm at most q<1. Convexity of the induced norm
justifies the extension from vertices; checking eigenvalues only at a single
frozen slope would not justify it. Mean-value integration then proves global
contraction of the actual mathematical discrete map for a common boundary path.

The implementation checks the two principal minors with Fraction arithmetic.
No floating-point eigensolver decides these signs. Equal substep division must
be representable; otherwise assessment rejects, rather than silently mixing
dt/substeps with a different rational step. The qualified case uses dt=.1 and
two substeps, so the binary64 substep is exact division by two.

## 3. Boundary and input gains for the finite step

Suppose ||J(a)||M <= L throughout the slope interval; two endpoint rational
checks suffice by convexity. With g>=sqrt(M11), define

$$
G_u=g h[1+hL/2+h^2L^2/6+h^3L^3/24],\qquad G_b=F_bG_u.
$$

Bounding the four derivative stages gives these gains for a held drive and
for a boundary perturbation whose stage magnitude is at most one. Let qb be
an upper bound on exp(-lambda h), and let n be the number of substeps. Then

$$
q_w=q^n,\quad q_B=q_b^n,\quad
G_{b,n}=G_b\sum_{j=0}^{n-1}q^{n-1-j}q_b^j,
$$
$$
G_{u,n}=G_u\sum_{j=0}^{n-1}q^j,\quad
G_{t,n}=F_bG_{u,n}.
$$

The target bound uses |partial b(stage)/partial target|<=1, so remains valid
for the exact relaxed boundary at every absolute stage time. Let alpha bound
1-exp(-lambda dt). For N=||Delta(x,v)||M+s|Delta b|,

$$
N^+\le q_{cell}N+G_{u,n}|\Delta u|
 +(G_{t,n}+s\alpha)|\Delta t|,\qquad
q_{cell}=\max(q_w,q_B+G_{b,n}/s).
$$

All gains and final inequalities are rational once exponential and field
bounds have been enclosed. This argument covers changing drives and targets
between macrosteps. The reference is still the original sample-and-hold clock.

## 4. A constrained trainable cascade

The margin/Risk message has infinity-norm gain
Lm=max(kx,1/s,Sp kx,Spb/s), where kx^2 >= (M^-1)11. A layer's affine
drive U and sigmoid boundary matrix V therefore have coupling bound

$$
C_l=L_m\max_i\left[G_{u,n}\sum_j|U_{ij}|
 +(G_{t,n}+s\alpha)\frac{b_+-b_-}{4}\sum_j|V_{ij}|\right].
$$

For the existing old-lower-state clock, max-over-cells/layers of N contracts
with factor qnet=qcell+max_l C_l when qnet<1. Biases and offsets can be finite
arbitrary constants; trained U and V must obey the stated budget. The first
layer has no state-coupling term when external inputs are shared.

The smooth parameterization row=budget*raw/(sqrt(d)*sqrt(1+||raw||2^2))
keeps its l1 norm at most budget by Cauchy--Schwarz, while permitting training
of raw weights. validate_configuration checks the actual resulting parameter
bytes and binds both network and parameter signatures; run_validated rejects
a stale receipt after changing either. A new update must be checked again.
This is a callable sufficient-condition interface, not a claim for arbitrary
recurrent topologies or unconstrained learned weights.

## 5. Selected stable profile and two necessary negative controls

Keep the existing physics and default cost box [0.2,0.8], set B=1, and choose
M=[[1/10,-3/50],[-3/50,1]], rho=1/50, q=999/1000, L=2, g=1/3, s=2/5.
The positive metric has determinant 241/2500. Its slope interval reaches
positive a (about .03169), so the common metric proves more than the diagonal
energy condition a<0. Exact endpoint/vertex checks establish the qualified
continuous and finite-step conditions, with macro qcell=.998001.

The old B=6.2594850859985565 profile at x=v=0,b=-.5 has positive trace and
positive determinant for a suitable constant drive. Its phase eigenvalues
have positive real part about .0007106. It cannot satisfy global strict
incremental contraction. This is consistent with its intended oscillatory
role; failure of a sufficient test alone would not have proved instability.

Even B=1 can fail after discretization. At x=v=1.5,b=-.3 with a drive holding
that equilibrium, choose dt=12 and two substeps. The continuous eigenvalues
are negative, while the actual RK4 macro multiplier exceeds 3.10. The old
linear-decomposition Schur test still passes. That old test proves bounded
forcing response, as its documentation states; it was never a contraction
test. The new validator rejects this clock. An independent interval evaluation
of the equilibrium eigenvalue and the RK4 polynomial retains the same witness.

## 6. Scientific and numerical interpretation

Uniform strict contraction suppresses nonconstant autonomous limit cycles.
The new profile is a stable encoder/memory subclass: input-driven threshold
responses remain possible, but it does not inherit autonomous spiking cycles.
The original oscillatory subclass remains available. Orbital stability and
phase-sensitive long-horizon training require separate analysis.

Contraction controls initial-state sensitivities and the dual-norm adjoint;
it also causes fading memory. It neither guarantees useful features nor
removes task credit assignment, parameter learning, or vanishing gradients.
The row budgets are sufficient and conservative; their quality/cost tradeoff
has not been measured on a real task.

The field enclosures rely on the installed mpmath interval backend, which is
part of the numerical trusted base. Subsequent rational matrix checks are
exact. The actual binary64 trajectories, stage functions, and VJPs have
rounding errors; finite trajectory/gradient checks are separate evidence,
not a formal verification of every floating-point operation. Source identities,
all negative controls, and the actual trajectories are retained.
