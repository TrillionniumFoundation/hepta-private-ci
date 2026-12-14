# Independent review: stationary feedback across the cost phase

## Decision and frozen source

**The stated mathematical construction is valid under its fixed-generator,
admissible-cash-flow, positive-reset/delay, and strict exponent assumptions.**
This is a proof review. It does not qualify an implemented global Torch block,
joint financial-parameter training, a temporal population, or a task benchmark.

Reviewed source: `hcsn_global_phase_feedback.md`.
SHA-256: `ba686f8bb8bfa3c28cd28a391f5f60653d3ad942de9425a45bfc5eb7c797fd8a`.
The older five-proof manifest and all numerical protocols remain unchanged.

## 1. The internal risk channel must satisfy the same regularity claim

The source correctly repairs a genuine scope gap in a possible architecture:
making the communicated boundary squared does not by itself regularize a
feedback equation that still contains arbitrary untransformed event count.
For fixed positive observation gap, the original count scales as
`N ~ constant * (Kmax-K)^gamma`. With `gamma<1`, its cost derivative is
unbounded at the active side. Positive risk gain and a finite sigmoid slope
can therefore make the internal fixed-point derivative unbounded even when
the output is C1.

The new construction explicitly uses `A=U*-F` and `Rp=N^p`, extended by zero
on the inactive side, with **p*gamma>1**. It retains the original event count
only when `gamma>1` permits `p=1`. These are changes to the risk representation,
not a proof that raw count is always smooth-pasting. At `p*gamma=1`, a bounded
one-sided derivative alone would not remove its derivative jump, so the strict
inequality is necessary for the stated C1 argument.

## 2. The global derivative bound is analytic

Let `D=sigma^2/2`. The first-hit-CDF representation of debt gives the stated
positive debt derivative because both payoff differences
`R-p_debt` and `R-c_coupon/q` are negative, while each initial-distance CDF
derivative is negative. Therefore the fixed extended cash flow satisfies
`f'(y)>=delta*b0*exp(y)` almost everywhere. The negative-side extension has
equality and cash flow is continuous at zero.

For `Q=Eext''+gamma*Eext'`, differentiating the pricing equation gives
`Q'-eta Q=-f'/D`. Pricing growth excludes the growing homogeneous tail, so

\[
Q(c)=\frac{e^{\eta c}}D\int_c^\infty e^{-\eta y}f'(y)\,dy
\ge b_0(\gamma+1)e^c.
\]

The last step uses `eta>1` and
`delta=D*(eta-1)*(gamma+1)`. It holds for every finite `c`, on both sides of
zero. There is no numerical-grid substitution for this argument.

For `cl=c(Kl)`, all active costs `K>=Kl` have `c<=cl` and
`rho(c)>=rho_l>0`. Hence

\[
N\le N_{max}=e^{-\gamma(x-c_l)}/\rho_l,
\qquad
|R_{p,K}|=\frac{p\gamma^2N^p}{\rho^2Q}
\le\frac{p\gamma^2e^{-p\gamma x+(p\gamma-1)c_l}}
{b_0(\gamma+1)\rho_l^{p+2}}=M_p.
\]

The exponent sign is correct: `p*gamma-1>0` makes `c<=cl` give an upper
bound. The squared physical-boundary message similarly has

\[
|m_{B,K}|\le M_B=
\frac{2\gamma b_0e^{c_l}}{B_{scale}^2(\gamma+1)\rho_l}.
\]

The powers of `rho`, the factor `b0`, and the factor of two in this bound
are consistent with `c_K=-gamma/(rho*Q)`.

## 3. Contraction and implicit derivatives

For `0<Kl<Kmax<Kh`, the sigmoid controller maps the complete cost interval
into its interior. Its slope is at most `L=(Kh-Kl)/4`. Since `A_K=-N`,

\[
G_K=\kappa'(-g_E N-g_N R_{p,K}),\qquad
|G_K|\le L(g_EN_{max}+g_NM_p)\le q<1.
\]

Both terms have the signs stated in the source; the risk term may oppose
the value term, but the proof correctly uses their absolute upper bound.
Banach gives one fixed point on the whole interval. C1 channels plus
`1-G_K>=1-q>0` justify the implicit derivatives

\[
K_z=\frac{\kappa'}{1-G_K},\qquad
K_{g_E}=\frac{\kappa'A}{1-G_K},\qquad
K_{g_N}=-\frac{\kappa'R_p}{1-G_K}.
\]

The phase is actually reachable: at
`z=logit((Kmax-Kl)/(Kh-Kl))`, both feedback channels vanish and the unique
fixed point is `Kmax`. The logit is finite because that cost is strictly
interior. At the phase, `G_K=0`; the cost has a regular derivative while the
phase-regular message derivative is zero. Softmax allocation of gains gives
the claimed strict budget with physical parameters, exponent, and bounds held
fixed. The earlier weighted-row budgets can be applied with
`D_i=M_Bi*L_i/(1-q_i)` for stationary recurrence.

## 4. Direct editing and remaining distinctions

With compatible, strictly interior target costs supplied, the controller
equation evaluated at each target is linear in affine coefficients and the
two normalized gains. The target columns are `A` and `-Rp`. Positive ridge
and the finite gain triangle therefore preserve the earlier convex QP
construction. This statement concerns the specified regularization in
normalized gains, not an arbitrary penalty on raw softmax logits.

An active physical boundary identifies its finite threshold and cost.
The inactive boundary `B=0` does not identify a unique inactive cost. A
compatible target in `[Kmax,Kh)` must be chosen if an edit constrains that
record. Target acquisition is not supplied by this algebra. Neither the
implicit state derivative nor uniqueness of the regularized edit proves
that the QP solution is globally differentiable through active-set changes.

The construction supports a **conditional mathematical route to a C1
stationary-cost network with a real cost-phase crossing**. The exact inactive
message remains locally flat, so task gradients through it may vanish.
It does not make individual spike sample paths smooth, eliminate an initial
stopping-state atom, or qualify physical-parameter learning. The already
executed local Torch network and the separately executed scalar global-phase
reference retain their distinct scopes. No additional execution was performed
for this proof review.
