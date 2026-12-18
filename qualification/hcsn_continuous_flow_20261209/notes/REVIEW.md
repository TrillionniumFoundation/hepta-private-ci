# Independent review of the HX control, cost-boundary and editing proofs

Reviewer: `/root/editing_literature`. Review date: 2026-12-10 UTC. This is a
read-only mathematical review of five research notes. No new fit, model
forward, numerical oracle, parameter search or qualification was performed
for this review. Source identities are recorded in `REVIEW_SOURCE_MANIFEST.json`.

**Conclusion:** the matched-reset verification theorem, local external-cost
corollary, smooth sufficient-domain parameterization, full positive-cost phase
classification and compact-domain feedback/edit construction are mathematically
consistent under their stated contracts. They supply a constructive, conditional
route to differentiable boundary messages. They do not establish that both value
and exact event-count channels share smooth fit, that arbitrary streaming input
has a stationary closed form, or that a full trainable encoder has been built.

The review found one explicit domain clarification in the editing note: finite
logit targets require **strictly interior** target costs. The author corrected
that text before this review was finalized. No frozen experiment was changed.

## 1. Objects reviewed and status

| Note | Independent conclusion | Evidence type |
|---|---|---|
| `hx_matched_reset_global_optimality.md` | Approved within its conservative domain and fixed-control contract | Analytical verification |
| `hx_external_cost_boundary_corollary.md` | Approved; stationary and current-only cost derivatives differ as stated | Analytical verification |
| `hx_domain_preserving_parameterization.md` | Approved as a sufficient smooth family, not the whole admissible domain | Algebra and strict inequalities |
| `hx_global_external_cost_phase.md` | Approved; the finite-threshold/no-intervention transition and asymptotic constants are correct | Analytical verification |
| `hcsn_cost_feedback_and_direct_edit.md` | Approved after strict-interior target clarification; only compact stationary domains and supplied internal targets are covered | Analytical architecture construction |

All statements below concern the original financial boundary `b0`, the complete
finite-maturity debt price and the entire running source `f_b0` held fixed.
Moving the neural control threshold is not financial repricing. The reset log
location `a>0`, delay `tau>0`, discount `r>0`, payout `delta>0` and diffusion
`sigma>0` also remain fixed when differentiating with respect to external cost.

## 2. Matched reset: global verification is supported

Let `D=sigma^2/2`, `nu=r-delta-D`, with positive roots `eta>1`, `gamma>0`
such that

\[
D\eta\gamma=r,\qquad D(\gamma-\eta)=\nu,
\qquad D(\eta-1)(\gamma+1)=\delta.
\]

The sufficient recovery condition
`0 <= R < min(p,c_coupon/q)` makes the first-passage debt payoff nondecreasing:
before maturity its derivative is `exp(-qt)(c_coupon-qR)>0`, and its maturity
jump is `exp(-qm)(p-R)>0`. Coupling first-passage times on the same Brownian
path then gives monotone debt. Adding `delta*b0*exp(x)` makes the running source
strictly increasing. Its explicit negative-side extension freezes recovery at
`R`, and is not an economic statement about post-default cash flows in He–Xiong.

The zero smooth-fit moment and strict source monotonicity imply `f(0)<0` and

\[
S(x)=\int_0^x e^{-\eta y}f(y)\,dy<0\quad(x>0).
\]

Factoring the equity ODE gives

\[
E'+\gamma E=-e^{\eta x}S(x)/D>0,
\qquad
E(x)=e^{-\gamma x}\int_0^x e^{\gamma z}(E'(z)+\gamma E(z))\,dz>0.
\]

This establishes positivity without assuming it from a positive algebraic root.
The stated `O(1+exp(x))` bound excludes the growing `exp(eta*x)` mode and
identifies this solution with the original complete killed equity resolvent.
The argument for `E'>0` correctly also uses monotonicity of the factored source;
positivity of `E'+gamma E` alone would not suffice.

For fixed `K0=exp(-r*tau) E(a)`, the intervention operator on the proposed
value is zero. Extending `E` by zero below the threshold gives a C1 value,
with the correct continuation and intervention inequalities. Remaining waiting
time has value `exp(-r*u)E(a)`, so its discounted transport equation and
release condition have the stated signs. The intervention cost is not charged
again inside that waiting value.

The all-policy transversality argument is substantive and valid. Successive
release times obey `release_n >= n*tau`; strong Markov conditioning at release
and dropping a nonnegative survival indicator give

\[
\mathbb E[e^{-rT}e^{X_T}\mathbf1_{\rm active}]
\le e^x e^{-\delta T}
+e^a\lfloor T/\tau\rfloor e^{-\min(r,\delta)T}\longrightarrow0.
\]

This is uniform over the allowed nonanticipating controls, including paths
that never hit when drift is positive. The same episode bound establishes
absolute integrability of running rewards and the positive delay bounds all
discounted intervention costs. C1 matching removes the threshold local-time
term in generalized Itô; finite-horizon exponential moments justify taking
expectations. The displayed nonnegative loss identity therefore verifies global
optimality against the whole stated policy class, not just constant thresholds.

The theorem is conditional on an exact positive smooth-fit root and the strict
sufficient recovery domain. It does not certify every positive floating-point
root, optimize reset/delay, or allow control over debt repricing. It is a model
specific application of standard verification theory, not a new general theorem.

## 3. Local external cost: the two cost semantics must remain separate

The ODE extension `Eext` through zero solves the continuing-state ODE on the
negative side; it is not the zero stopped-value extension. For `c<a`, define

\[
U_c(x)=\mathcal E(x)+\frac{\mathcal E'(c)}{\gamma}e^{-\gamma(x-c)},
\quad B(c)=\mathcal E(c)+\mathcal E'(c)/\gamma,
\quad \rho_c=1-se^{-\gamma(a-c)}.
\]

The identity

\[
B(c)=\frac1{D\gamma}\int_0^\infty e^{-\eta z}f(c+z)\,dz
\]

follows by backward integration from the controlled far-field growth, and it
holds even though `Eext` itself may grow at negative infinity. It gives the
shifted zero moment for `f(c+z)-rB(c)`. The original sign argument then proves
the actual obstacle gap `U_c(x)-B(c)>0` above `c`, and the generator inequality
below `c`. Smooth fit and value matching alone would not establish this gap;
the note does supply the missing argument.

Strict payout gives a positive derivative lower bound, so

\[
Q(c)=\mathcal E''(c)+\gamma\mathcal E'(c)=\gamma B'(c)>0.
\]

Differentiating the cost matching condition gives

\[
K'(c)=-\rho_c Q(c)/\gamma<0,
\qquad c_K=-\gamma/(\rho_c Q(c)).
\]

The derivative of `rho_c` has a minus sign. All occurrences of that sign and
the inverse derivative in the note are correct. For each fixed finite `c`,
the actual phase value is constant `B(c)` below the threshold and has an
absolute `O(1+exp(x))` growth bound. Thus the preceding uniform tail proof
also applies when `B(c)<0`. The absence of free permanent abandonment is
essential: adding a zero-payoff abandonment option would change that problem.

The distinctions needed by an implementer are:

| Cost semantics | Threshold cost derivative | Value cost derivative at fixed state |
|---|---|---|
| Same external `K` in every future episode | `-gamma/(rho_c Q(c))` | `-exp(-gamma*(x-c)_+)/rho_c` |
| Only current episode cost changes; future `Q_next` is fixed | `-gamma/Q(c)` | `-exp(-gamma*(x-c)_+)` |
| Only future `Q_next` changes in that one stopping problem | `s*gamma/Q(c)` | First-hit discount multiplied by `s` |

The stationary denominator is the renewal contribution of every future event.
It cannot be included in a current-only derivative unless the future
continuation is differentiated self-consistently. Nor can a derivative along a
matched family, where `b`, source and `K0` all change, be replaced by `-N`.
The local corollary makes these distinctions accurately. Its neighborhood
exists by the inverse function theorem; it provides no measured numerical
width and does not retroactively qualify a cost solver.

## 4. Smooth sufficient-domain parameterization

Expanding the original boundary numerator independently gives

\[
N=(P/m)J+C\left[(1-\pi)/\eta+(I_G-J)/(mq)\right].
\]

This follows by grouping the `p-c_coupon/q` terms in the original complete
finite-maturity formula. It is not an approximation to perpetual debt. Both
integrals and `J` are positive, and the denominator
`A0+alpha*I_G/m` is positive. For

\[
P=\frac mJ\left[\zeta+\frac C2(\sqrt{n_C^2+\epsilon^2}-n_C)\right]
\]

with positive `zeta,epsilon`, substitution gives
`N=zeta+C(sqrt(n_C^2+epsilon^2)+n_C)/2>0`, and `P>0` separately.
The cancellation-avoiding identities given for both signs of `n_C` are
mathematically equivalent, rather than clipping the result.

The harmonic bound `M_h=p(c_coupon/q)/(p+c_coupon/q)` is strictly between
zero and both positive factors. Writing `H=m*A0*M_h` and
`alpha=sigmoid(z_alpha)*H/(N+H)` yields `0<alpha<1` and

\[
0<R=\frac{\alpha N}{mA_0+\alpha I_G}
<\frac{\alpha N}{mA_0}<M_h\frac N{N+H}<M_h.
\]

Therefore the recovery bound is strictly maintained for every finite exact-real
coordinate in this constructed family. It is deliberately conservative and
couples `P` and `alpha` to the other coordinates. Gradients must include those
dependencies. This proof is not a floating-point certification or a measured
conditioning envelope, and does not relabel the prior seven admissibility cases.

## 5. Global cost phase and the actual regularity limitations

The negative-side particular extension coefficients satisfy both zero initial
conditions. With `f_-=R-[(1-tax)C+p]<0`, removing its `A_-exp(-gamma*x)`
mode gives the whole-line no-intervention value `F`. The note's inequality
`0<A_-<-f_-/r` follows from `f(0)<0` and the characteristic-root identities.
The resulting `F` is C2, has the required absolute growth bound, is the
absolutely integrable no-intervention resolvent, and increases strictly from
the infimum `f_-/r`.

The positive derivative of `B` and negative derivative of `K` hold for every
finite `c<a`. The endpoints are

\[
K(-\infty)=K_{\max}=sF(a)-f_-/r>K_0>0,
\qquad K(a-) =-(1-s)B(a)<0.
\]

Thus the positive finite-threshold branch is exactly `0<K<Kmax`, with one
threshold for each such cost. For `K>=Kmax`,
`-K+sF(a) <= f_-/r < F(x)` for every finite state. This is a valid
no-intervention QVI, and the uniform absolute tail bound still verifies it
against all allowed strategies even where `F` is negative. A free abandon
action would again change the conclusion.

The leading expansion

\[
K_{\max}-K(c)\sim b_0(\gamma+1)e^c/\gamma
\]

is correct: `eta>1` and `gamma>0` make all remaining displayed exponential
terms smaller. It gives

\[
b_{\rm neural}\sim\frac\gamma{\gamma+1}(K_{\max}-K),
\quad (b_{\rm neural})_K\to-\frac\gamma{\gamma+1}.
\]

The physical input in the value asymptotic is `V=b0*exp(x)`, which cancels
the corresponding power of `b0`. The reviewed coefficient is therefore

\[
U_K^*(x)-F(x)\sim
\frac{\gamma^\gamma}{(\gamma+1)^{\gamma+1}V^\gamma}
(K_{\max}-K)^{\gamma+1}.
\]

The optimized value is C1 across `Kmax`. The physical boundary, defined as
zero in the no-intervention phase, is continuous but has a derivative jump.
The logarithmic boundary diverges. Risk has leading order
`(Kmax-K)^gamma`, so a bounded first cost derivative is not assured when
`gamma<1`.

A separate limitation holds even away from that parameter transition:

\[
N_c(x)=\frac{e^{-\gamma(x-c)_+}}{\rho_c}
\]

has left state derivative zero and right state derivative `-gamma/rho_c`
at `x=c`. The exact event-count channel has renewal matching, **not equity
smooth fit**. Therefore two exact channels with the same state smooth-pasting
condition have not been constructed. Smoothing that count changes the output
semantics; it must be presented as an architecture choice, not an identity.

## 6. Stationary feedback, implicit BP and supplied-target direct editing

On a compact cost interval inside `(0,Kmax)` with observations uniformly above
the largest threshold, all derivatives are bounded. At fixed active state,
`dN/dc=gamma*N/rho_c`, hence

\[
N_K=-\gamma^2N/(\rho_c^2Q)<0.
\]

For `G(K)=kappa(w^T h+beta+g_E U-g_N N)`, the reviewed gain signs and
implicit derivatives are correct. The bound
`q*=DeltaK*(g_E*Nmax+g_N*max|N_K|)/4<1` ensures an invariant contraction
on the declared interval. Banach and the implicit function theorem then
justify one stationary fixed point and derivatives divided by `1-G_K`.
The risk feedback has positive feedback sign, while the value feedback has
negative sign; these signs alone do not prove a multistability regime outside
the contraction domain.

The time-domain renewal formula uses initial distance `x-c` and reset distance
`a-c`. Differentiating the nth generation therefore needs the factor `n+1`.
The displayed cost derivative correctly includes all those distances, not
just the initial event. Strictly positive distances and delay justify the
smooth onset extension. At or below the threshold an immediate event atom
would require an additional interface. This is still a stationary-input cell;
arbitrary streaming feedback needs a separate nonstationary formulation.

For supplied valid internal targets, converting `c*` to `K*` and subtracting
the exact target feedback terms makes the controller equation linear in
`(w,beta)`. The displayed ridge solve penalizes the intercept as well, unlike
the actual CE head protocol; the note now says so explicitly. Exact compatible
interpolation plus contraction realizes the supplied target fixed point.
For a logit residual `e`, the sigmoid Lipschitz bound and contraction residual
bound give

\[
|K_\theta-K^*|\le\frac{\Delta K}{4(1-q_*)}|e|,
\qquad
|b_\theta-b^*|\le L_b\frac{\Delta K}{4(1-q_*)}|e|.
\]

**Review correction retained:** the initial text only said that target costs
lie in the declared interval. The reviewer required `K_l<K*<K_h`, since
the sigmoid does not reach endpoints at finite coordinates and endpoint
logits diverge. The author added this condition and noted that a positive
endpoint margin is needed for a uniform inverse-logit conditioning bound.

This is a precise direct-edit problem once meaningful internal boundary
targets and compatible features are supplied. It does not derive those
targets from task labels, preserve prior task behavior automatically, make
an arbitrary recurrent weight edit contractive, or demonstrate a total-cost
training improvement. Linear controller coefficients are not all nonlinear
physical parameters of an encoder.

## 7. Integration decision

These notes can be cited as **conditionally proved analytical developments**.
They should remain separate from the fixed-head CE empirical result, the
finite-roster numerical qualifications, and the pending local cost-boundary
implementation. No global cost-range numerical qualification, coupled-network
training, GPU throughput result or full BP replacement follows from this review.

The five original proof notes are the sources for this review; their exact
reviewed bytes are hashed in the adjacent manifest. Earlier numerical results
and their limitations are summarized independently in `AUDIT_SUMMARY.md`.
