# Contractive stationary feedback across the no-intervention phase

This is a fixed-physical-parameter extension of the reviewed local feedback
construction. It uses the global-cost and phase-regular communication notes.
It is a mathematical construction, not an executed global Torch network or
a temporal population result. It explicitly changes the risk feedback when
the original count is not C1 at the phase.

## 1. Global state domain and channels

Retain a financially admissible fixed HX cash flow, b0>0, reset a>0 and
tau>0. Use the same negative-side cash-flow extension as the global-cost
theorem. Fix the log observation x>a. Since every finite optimal threshold
c(K) is below a, this observation stays active for every 0<K<Kmax.

Choose constants 0<Kl<Kmax<Kh. Define on [Kl,Kh]

\[
 A(K)=U^*(K,x)-F(x),\qquad R_p(K)=N(K,x)^p,
 \qquad p\gamma>1,
\]

with A=R_p=N=0 on K>=Kmax. Here A is the continuation excess over the
never-intervene value; F(x) is fixed as K varies. Both A and R_p are C1
through Kmax, with A_K=-N and R_{p,K}=0 at the phase. Their derivatives
also vanish on the open inactive phase. Choosing p=1 preserves the original
event count when gamma>1. For gamma<=1 a power with p gamma>1 changes the
risk encoding and is necessary for this particular C1 construction.

## 2. An explicit global bound for the risk derivative

Write D=sigma^2/2 and let f be the frozen cash flow on the whole log line.
On x>0 the sufficient recovery domain implies that debt value d(x,m)
is increasing. Indeed, with F_t the first-hit CDF and
G=e^{-qm}F_m+q integral_0^m e^{-qt}F_t dt,

\[
 d_x=e^{-qm}(R-p_{debt})\partial_x F_m
    +q(R-c_{coupon}/q)\int_0^m e^{-qt}\partial_xF_t\,dt>0.
\]

Both coefficients are negative and the CDF derivatives are negative.
Consequently `f'(x)>=delta*b0*exp(x)` almost everywhere on the whole line;
the negative extension has equality. The cash flow is continuous at zero.

The smooth-fit moment and the pricing ODE imply for every finite c

\[
 Q(c)=E_{ext}''(c)+\gamma E_{ext}'(c)
 =\frac{e^{\eta c}}D\int_c^\infty e^{-\eta y}f'(y)\,dy
 \ge b_0(\gamma+1)e^c>0.
\]

The last equality uses `delta=D(eta-1)(gamma+1)`. This bound is analytic,
not inferred from a numerical grid.

Let cl=c(Kl), rho_l=1-exp(-r*tau-gamma*(a-cl))>0. For any active K>=Kl,
c<=cl and rho(c)>=rho_l. Thus

\[
 N_{max}=\frac{e^{-\gamma(x-c_l)}}{\rho_l}
\]

is a valid global count bound. The exact derivative of the transformed risk
is `R_{p,K}=-p gamma^2 N^p/(rho^2 Q)`. Combining the preceding inequalities
gives

\[
 |R_{p,K}|\le M_p:={p\gamma^2
 e^{-p\gamma x+(p\gamma-1)c_l}\over
 b_0(\gamma+1)\rho_l^{p+2}}<\infty.
\]

The strict exponent condition p gamma>1 makes this bound uniform as the
finite threshold tends to minus infinity; the inactive derivative is zero.
It also shows why the analogous uniform C1 claim fails for untransformed
risk with gamma<=1.

For the communicated normalized squared physical boundary
`m_B=(b0 exp(c)/Bscale)^2`, zero on the inactive phase, one similarly has

\[
 |\partial_K m_B|\le
 {2\gamma b_0 e^{c_l}\over
 B_{scale}^2(\gamma+1)\rho_l}=:M_B.
\]

Its derivative at the phase is zero. Neither bound declares the raw physical
boundary differentiable at Kmax.

## 3. A C1 implicit dual-channel neuron with an actual phase crossing

Let kappa(z)=Kl+(Kh-Kl)sigmoid(z), with Lipschitz constant L=(Kh-Kl)/4,
and define

\[
 K=\kappa\big(z+g_E A(K)-g_N R_p(K)\big),\qquad g_E,g_N\ge0.
\]

If `L(g_E Nmax+g_N M_p)<=q<1`, this maps the complete interval [Kl,Kh]
into itself and is a contraction there. It therefore has a unique fixed
point for every z, including a fixed point at Kmax. Since both channels are
C1 across the phase, the implicit-function theorem gives

\[
 K_z={\kappa'\over 1-G_K},\quad
 K_{g_E}={\kappa' A\over1-G_K},\quad
 K_{g_N}={-\kappa' R_p\over1-G_K},
\qquad
 G_K=\kappa'(-g_E N-g_N R_{p,K}),
\]

with `1-G_K>=1-q>0`. At K=Kmax, G_K=0; the state derivative is well defined,
while the phase-regular boundary-message derivative is zero.

A sufficient trainable gain parameterization is

\[
 (s_0,s_E,s_N)=\operatorname{softmax}(0,l_E,l_N),\quad
 g_E={q_{max}s_E\over L N_{max}},\quad
 g_N={q_{max}s_N\over L M_p},\qquad0<q_{max}<1.
\]

It enforces q<=q_max(s_E+s_N)<q_max. The physical state, exponent p and
constants defining these bounds remain fixed. Ordinary finite feedforward
composition through m_B is C1, including a cost-phase crossing. A stationary
recurrent composition can use the earlier weighted-row contraction budgets
with `D_i=M_Bi L_i/(1-q_i)`.

This is a reproof for the specified feedback channels and gain bounds.
Smoothing only the output B while retaining arbitrary raw-N feedback for
gamma<1 would not prove it: that feedback derivative can diverge.

## 4. Direct editing and interpretation

For supplied strictly interior target costs, the controller equation is
again linear in its affine weights and normalized gains when evaluated at
the target. Use target A and -R_p as the two design columns. Positive ridge
and the finite gain triangle retain the preceding convex-QP construction.
Active target boundaries determine unique costs through K(c). An inactive
boundary B=0 alone does not identify a unique cost; a compatible target
cost in [Kmax,Kh) must also be selected if the edit constrains that record.

This construction proves existence of a globally C1 stationary-cost neural
block under explicit conditions. It does not make finite-time individual
spike paths everywhere differentiable, cover initial stopping-state atoms,
prove joint financial-parameter gradients, or guarantee good optimization.
An exact inactive output is locally flat: ordinary task gradients through
that message can vanish. Target-conditioned direct edits can move its cost,
but obtaining those targets and measuring their total learning cost remain
substantive tasks. The local Torch qualification and the global scalar
phase reference retain their separate execution scopes.
