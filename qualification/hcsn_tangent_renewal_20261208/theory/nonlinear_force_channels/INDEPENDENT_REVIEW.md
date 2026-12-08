# Independent review of the nonlinear value/risk/force construction

## Verdict and review boundaries

For the stated fixed-generator, positive-cost impulse-control problem, I found
no blocking mathematical error after independently deriving the generator
identities, the free-boundary family, the global QVI verification, the renewal
operator, and the force decomposition. The conclusion is an internally
consistent **engineered example**, with the interpretation restrictions already
stated by the author. It does not establish independently trainable competing
force channels, a new phase transition, or a continuum network theorem.

Two implementation defects were identified during review and corrected by the
author: missing physical/model input-domain checks, and silent nonfinite output
at extreme but finite mathematical inputs. The current physical APIs reject
these cases explicitly. The original source and original numerical result are
retained. The source identities, the limited independent API rechecks, and the
comparison of original/current scientific receipts are in the adjacent JSON.

The reviewer did not modify the author's implementation, protocol, verifier,
or numerical results, did not launch a fit, and did not access any learning or
evaluation dataset. The BVP and Howard receipts were inspected, not rerun and
then relabeled as independent experiments. The independent work here consists
of the mathematical derivation, source review, and the explicitly recorded API
counterexamples/rechecks.

## 1. One generator really does support both elementary functions

Write u=tanh(kappa(y-beta)/2), H=1-u, and let F be as in equation (N1) of
`README.md`. Independently differentiating gives

\[
F'=u,\qquad F''={\kappa\over2}(1-u^2),\qquad
H'=-{\kappa\over2}(1-u^2),\qquad
H''={\kappa^2\over2}u(1-u^2).
\]

With the **fixed** drift

\[
\mu=D\kappa u-{2r\over\kappa(1+u)},
\]

the terms proportional to D cancel in LH, leaving

\[
\mathcal LH
=r{1-u^2\over1+u}=rH.
\]

Similarly,

\[
\mathcal LF={D\kappa\over2}(1+u^2)
             -{2r\over\kappa}{u\over1+u}.
\]

This verifies the exact reward formula g=rF-LF and hence the continuation
equation for U_b=F+A(b)H. No drift term is inserted after solving a different
generator's value problem. This addresses the original generator-consistency
objection for this specific inverse-designed reward.

It does not make g an observed neural reward or an unchanged financial cash
flow. Moreover, r is part of the engineered drift as well as the discount.
Holding this generator fixed, the displayed H/H(b) is a first-passage
transform at this particular r. Substituting a new Laplace variable s for r
inside the drift would change the generator; it does not give the original
generator's whole transient resolvent or frequency response.

## 2. Smooth fit, monotonicity, and the scalar compiler

Put u_b=tanh(kappa(b-beta)/2). Then

\[
\kappa A(b)={2u_b\over1-u_b^2},\qquad
U_b'(y)=u-{u_b(1-u^2)\over1-u_b^2}
       ={(u-u_b)(1+uu_b)\over1-u_b^2}.
\]

For every finite ell<b<a this is zero at b and positive for y>b. The second
derivative at the boundary is kappa(1+u_b^2)/2>0. These statements also hold
when b is below beta; the stronger b>=beta restriction belongs to the
nonnegative-force interpretation, not to smooth fit itself.

Differentiating K(b)=sU_b(a)-U_b(b), with s=exp(-rd), requires the derivative
of both the value family and its lower evaluation point. The evaluation-point
term is U_b'(b)=0. Thus

\[
K'(b)=A'(b)[sH(a)-H(b)]
     =-\cosh(\kappa(b-\beta))[H(b)-sH(a)]<0.
\]

The denominator is strictly positive because b<a, H decreases, and 0<s<1.
Every target threshold in an interval with K(b)>0 therefore has a unique
matching positive cost on that interval. This does not say that every b<a
has positive cost or that every positive cost has an interior solution in an
arbitrarily chosen compiler bracket. The implementation and README retain
those restrictions.

At fixed physical y in the continuation region,

\[
{dU_{b(K)}(y)\over dK}
={A'(b)H(y)\over K'(b)}
=-{H(y)\over H(b)-sH(a)},
\]

and differentiating C=U_b(y)-U_b(b) gives exactly (N14). No moving-coordinate
term or independently trainable physical-parameter derivative is supplied by
this identity. It is a scalar cost-to-threshold compiler and an envelope
identity, not a general replacement for network training.

## 3. The QVI signs are global on the reflected half-line

The proposed control value is U_b in the continuation region and the constant
U_b(b) below b. Its first derivative is continuous at b and is zero at ell.
The function is piecewise C2 and has at most linear growth at infinity.

An independent calculation gives

\[
g'=r{1+u^2\over1+u}
       -{D\kappa^2\over2}u(1-u^2).
\]

For u<0 both contributions are positive. For 0<=u<1, the elementary bounds
used in the README already prove strict positivity under r>=D*kappa^2.
Consequently, for every ell<=y<=b,

\[
g(y)-rU_b(b)\le g(b)-rU_b(b)=-D U_b''(b)<0.
\]

There is no unexamined low-state region where continuing is better. Meanwhile
the intervention operator is constant in the active state,

\[
\mathcal MV=sV(a)-K=U_b(b),
\]

and U_b is strictly increasing above b. Hence MV-V is zero throughout the
action interval and negative in the continuation interval. These identities
give the stated maximizing QVI on the whole physical half-line, not only its
value-matching and smooth-pasting equations.

The call-like C is a surplus relative to U_b(b). Its differential equation has
the shifted running source g-rU_b(b). It is not a new claim that the zero-boundary
surplus and the unshifted value share an identical running payoff. Both use the
same physical generator, which is the relevant consistency statement here.

## 4. Global diffusion, arbitrary policies, and transversality

The finite lower reflector is essential. On [ell,infinity), the chosen drift
and its derivative are bounded. In fact

\[
\mu'(y)={D\kappa^2\over2}(1-u^2)+r e^{-\kappa(y-\beta)}>0,
\qquad
\mu(y)<-c,\quad c=r/\kappa-D\kappa>0.
\]

The one-dimensional reflected SDE is therefore globally defined. One direct
construction applies the Lipschitz Skorokhod reflection map at ell to the
integrated drift and Brownian path. Picard iteration contracts on a fixed
short time interval because the drift is globally Lipschitz; concatenation
gives the global reflected process. There is no finite-time escape toward
negative infinity because ell is a finite reflecting endpoint, and no
explosion toward positive infinity with bounded drift and constant diffusion.

For an admissible policy, interventions occur only while active. They pay K
immediately, halt both active diffusion and running reward for d, and reset
to a only when that full interval has elapsed. Thus successive intervention
times satisfy T_(n+1)>=T_n+d. In particular

\[
N(T)\le1+T/d,\qquad
\sum_n e^{-rT_n}|K|\le {|K|\over1-e^{-rd}}.
\]

There are only finitely many interventions on every finite horizon. The
construction and verification therefore apply to arbitrary nonanticipating
active-state stopping rules, including nonthreshold and history-dependent
rules; a Markov or stationary policy restriction is not needed for the upper
bound.

Here is an explicit bound behind the README's transversality paragraph. Put
z0=y-ell>=0, R=a-ell>0, and M=sup_{z>=ell}|mu(z)|. During refractory periods,
use a proxy coordinate held at a; this only defines a growth majorant and
does not add inactive running reward. Each upward reset of this proxy is at
most R. Compare it with a reflected process with upward drift M, the same
active Brownian martingale, and a positive jump R at every intervention.
That process dominates the proxy, by one-dimensional comparison between
successive interventions and at their jumps. Its reflection regulator is
bounded by the running negative excursion of its Brownian martingale, since
its deterministic drift and added jumps are nonnegative.

If M_t=sqrt(2D) integral_0^t 1_active dW, then its quadratic variation is at
most 2Dt. Doob's L2 inequality gives E sup_{s<=T}|M_s|<=2sqrt(2DT). Therefore

\[
\sup_{\text{admissible policies}}
\mathbb E(Y_T-\ell)
\le z_0+MT+R(1+T/d)+4\sqrt{2DT}.
\tag{R1}
\]

This intentionally loose polynomial bound is enough. Since both V and g have
at most linear growth on the physical half-line, the discounted terminal
absolute value tends to zero uniformly over these policies, and the
discounted absolute running reward is integrable.

The correct terminal value during refractoriness is the augmented value

\[
W(v)=e^{-r(d-v)}V(a),\qquad 0\le v\le d.
\]

It satisfies W'(v)-rW(v)=0, has W(0)=sV(a), and matches V(a) at return to the
active state. This accounts for discounting through an intervention that
straddles a finite stopping horizon. There is no second cost at the return
time and no reward accrual during the delay.

Apply discounted generalized Ito to V on active intervals and to W along the
age flow. Reflection at ell contributes nothing because V'(ell)=0. There is
no local-time term at b because its derivative has no jump. In the active
region the QVI bounds the drift of discounted value plus accumulated reward
by zero. At an intervention, the same total process has jump

\[
e^{-rT_n}[sV(a)-K-V(Y_{T_n-})]\le0.
\]

Localization, (R1), and absolute integrability now give the infinite-horizon
upper bound for every admissible policy. Under first entry into [ell,b], the
active generator equality and intervention equality both hold. The terminal
term vanishes, so this policy attains V. This proves actual optimality, rather
than merely exhibiting a smooth-fit solution of an ODE.

The finite lower reflector, positive refractory time, and linear-growth class
are not dispensable details of this argument. Removing them would require a
new nonexplosion or transversality proof.

## 5. First-passage and renewal interpretation

Before first hitting b>ell, the lower reflector is never reached. Stopping the
negative-drift process at t wedge tau_b yields

\[
b\le\mathbb E Y_{t\wedge\tau_b}
\le y-c\,\mathbb E(t\wedge\tau_b),
\]

and hence E_y tau_b <= (y-b)/c. In particular the hit is almost surely finite.
Alternatively, the bounded function H on [b,infinity) and discounted optional
stopping identify H(y)/H(b) directly as E_y exp(-r tau_b), with the terminal
discounted term vanishing.

With a fixed reset and fixed b, the strong Markov property after each complete
refractory interval produces identical independent subsequent cycles.
Summing their discounted event contributions gives

\[
N_r(y)={h_b(y)\over1-e^{-rd}h_b(a)}
      ={H(y)\over H(b)-e^{-rd}H(a)}.
\]

At y=b this includes the immediate event. N_r is a discounted repeated-event
count. It is not an undiscounted default probability or a European put payoff.
The renewal conclusion here is for a fixed boundary; it is not a substitute
for a complete time-varying population state.

## 6. The actual-force identity is correct, with a consequential cancellation

Since C_b'=U_b', direct substitution yields

\[
D\kappa C_b'-R_b(H)-r/\kappa
=D\kappa u-{r\over\kappa}{H\over2-H}-{r\over\kappa}
=D\kappa u-{2r\over\kappa(2-H)}=\mu.
\]

The two A(b)-dependent terms cancel identically. Thus these are algebraic
components of the actual fixed nonlinear drift, not force fields computed
under a different generator. Equally, their sum has **zero derivative with
respect to b**. Changing the threshold changes the intervention rule and the
displayed components, but does not tune the physical drift.

For b>=beta, y>=b, and A(b)<=r/(2D*kappa^3), H is in (0,1] and

\[
R_b'(H)\ge {r\over2\kappa}-D\kappa^2A(b)\ge0.
\]

Together with R_b(0)=0 this proves nonnegative monotone risk force. The
protocol range has strict margin. The call derivative is zero at b and
positive above it, so its contribution points toward increasing safety
margin. The net drift nevertheless stays negative everywhere. No stable
deterministic voltage equilibrium, bistability, or stable oscillation follows
from this decomposition.

Independently changing either displayed force gain generally changes mu and
invalidates both the value and risk equations used here. Recomputing the
running reward alone would not automatically restore the r-harmonic identity
for H. The README correctly retains this constraint.

## 7. Numerical evidence and resolved implementation defects

The independent two-domain BVP has an unknown b, solves physical-coordinate
derivative ODEs, imposes smooth fit plus the nonlocal reset relation, and
matches value and derivative at a. It uses the common initial guess 0.15;
the target b is not imposed as a boundary condition. Its far-field condition
U(R)=F(R) deliberately omits the decaying A(b)H(R) term. The separate risk BVP
uses the declared generator and h(R)=0. Thus the reported truncation errors
have an identifiable source rather than being silently interpreted as exact
half-line computations.

The CTMC Howard routine allows intervention at every nonterminal grid state,
including the reset point, and starts from all continuation. The threshold is
not supplied as a policy restriction. Its final upper node has the stated
approximate far-field value, and the QVI residual excludes that imposed
terminal row. Consequently its emerged action interval and refinement are
useful finite-domain numerical evidence, with the retained truncation floor
described by the author. They are not the global-control proof above.

The original physical-channel API admitted b below the reflector. With the
original default ell=-0.5, the choice b=-1,y=0 returns a positive H(0)/H(-1),
although that boundary is inaccessible to the reflected process and the
actual discounted hitting transform is zero. The original model also admitted
some nonfinite parameters. The author added explicit finite/model/physical
checks and preserved the first source and first result.

A further independent scalar probe, after the physical-domain fix, used only
finite mathematical inputs: `Model(reset=2000.)`, b=y=1000. The old finite-input
implementation returned three NaNs through overflowing sinh, an inf-times-zero
product, and a zero-over-zero risk ratio. The exact boundary identities require
C_b(b)=0 and h_b(b)=1. The author chose a minimal safe correction: physical
operators now raise `ArithmeticError` when their float64 formulas leave the
finite arithmetic domain. The force-domain check uses an inverse-sinh bound
before evaluating sinh. This rejects unsupported numerical inputs rather
than pretending to solve them accurately.

The finite mathematical admissibility domain and the implementation's finite
float64 arithmetic domain are therefore explicitly different. Low-level
algebraic helpers remain distinguished from the guarded physical APIs. The
reviewer rechecked the original unreachable-boundary case, a nonfinite model
parameter, the large finite-boundary arithmetic case, and a valid physical
boundary example after the correction; the exact outcomes are recorded in
`INDEPENDENT_REVIEW.json`.

The current scientific receipt is identical to the first receipt after
excluding source identities and elapsed time. The target thresholds, numerical
grids, tolerances, and gates were not changed to accommodate the fixes. No
additional quality or speed claim follows from those domain checks.

## What this review does not certify

This half-line nonzero-drift control problem is distinct from the earlier
finite-interval zero-drift population and its positive-transmission-delay
global theorem. This review does not combine their conclusions into a theorem
for an unspecified hybrid architecture. It does not supply a global continuum
network solution with the present nonlinear drift, an arbitrary-frequency
resolvent, trained physical-parameter derivatives, a finite exact population
closure, or evidence of multimodal-model quality or training-speed advantage.
