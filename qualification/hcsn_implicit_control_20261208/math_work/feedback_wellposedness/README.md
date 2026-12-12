# Global law well-posedness of the continuous boundary-feedback model

## Result and exact scope

For the stated Brownian **half-line** model, positive deterministic delay,
compact continuous boundaries, finite feedback weights, and a legal initial
law with finite active first moment, the coupled law/boundary system has a
unique global regenerative probability law and a unique absolutely
continuous boundary path. This result is proved below by a local contraction
whose constants are uniform over all restart laws. No small-weight condition
is required for existence/uniqueness; larger weights require a shorter proof
interval.

Here law uniqueness means each cell's complete phase/position marginal law
and the deterministic boundary vector. A joint network path law is also fixed
once its initial coupling and Brownian noise coupling are specified, for
example independent Brownian motions; arbitrary alternative noise couplings
are not claimed to give the same joint law.

`FINITE_CORRIDOR.md` separately extends the result to the continuous
finite-domain process with an upper escape state, under an interior-reset
and overlapping-corridor condition satisfied by the implementation. It
includes the extra exit-side estimate that a survival bound alone lacks.

The proof uses one published Brownian boundary-crossing estimate, stated
precisely in Section 4. It does **not** assume that the whole law is
Lipschitz in total variation when its injection point moves. It allows
atomic initial refractory ages, initial active atoms away from the wall,
and arbitrary near-wall active density at later restart times.

Strict delay excludes accumulation of infinitely many events in finite
time. Event-time laws have no atoms at positive times. With the additional
assumption that the **original** active initial law is supported a positive
distance above the original boundary, the firing flux is bounded on every
finite time interval. That stronger assumption is not imposed on the law at
subsequent proof restarts. Release flux may still have atoms inherited from
initial refractory ages.

This is not a proof that the finite grid converges to the half-line model,
that an artificial upper absorbing boundary has zero error, that all-time
gradients are bounded, or that the coupled feedback is globally QVI-optimal.
The finite-grid theorem is separately given in `SEMIDISCRETE.md`.

## 1. Model and assumptions

There are finitely many cells. Their external input paths are locally
bounded and piecewise continuous; locally bounded measurable inputs also
give the absolutely continuous formulation below. All learned parameters
are finite real numbers and fixed during a forward solve.

Each cell has an active physical state

\[
 dX_t=\mu\,dt+\sigma\,dW_t,\qquad X_t>b(t),\quad \sigma>0.
\]

Its first contact with the deterministic boundary is an event. It then
waits exactly \(\tau>0\) and restarts at the fixed physical point \(a\).
The boundary lies in \([B_-,B_+]\), where
\(a-B_+\geq\gamma>0\). Thus every release is into the active region.
The state consists of the active position or a refractory remaining time
in \((0,\tau]\). Initial refractory mass at remaining time zero is first
released at \(a\). Initial active mass on the wall is excluded or first
routed through an explicit time-zero event; it is not included in the
nonatomic-event conclusion.

The original active law has finite absolute first moment and is supported
strictly above \(b(0)\). It need not have a density or a uniform gap for
the existence/uniqueness theorem. Its coordinates are physical coordinates,
fixed when comparing two candidate boundaries with the same initial value.

For the current network,

\[
 (\mu,\sigma,r,q,a,\tau)=(-.5,.25,.5,1,.2,.1),\quad
 (B_-,B_+)=(-.45,-.05),\quad \alpha=1.5.
\]

Let \(w=B_+-B_-\), \(\widetilde b=2(b-B_-)/w-1\). The feedback is

\[
 \dot b_i=\alpha\{T_i(t,b,m)-b_i\},\qquad
 T_i=B_-+w\operatorname{sigmoid}
 \left(d_i(t)-g_{Ci}m_{Ci}+g_{Ri}m_{Ri}
                  +\sum_jL_{ij}\widetilde b_j\right),
\]

where \(g_{Ci},g_{Ri}\geq0\) are finite. The signs are not needed for
well-posedness; the same proof uses absolute values for signed gains.
Each \(m_i\) is the expectation of its own local active/age fields.
There is no direct input of the instantaneous firing density \(j_i(t)\)
into the boundary ODE and no jump rule for \(b\).

### Analytic fields on the half-line

Put \(\delta=e^{-r\tau}\), \(m_0=1-\delta\),
\(\kappa=(\mu+\sqrt{\mu^2+2r\sigma^2})/\sigma^2>0\),
\(I_b=q(b+\sigma^2\kappa/(2r))/r\), and choose a fixed positive Call
normalization \(S_C\). The implementation takes \(S_C=C(2)\).

\[
 C(y)=\frac q{r\kappa}(\kappa y+e^{-\kappa y}-1),\qquad
 \phi_C(x,b)=C(x-b)/S_C,
\]

\[
 \psi(y)=2e^{-\kappa y}-e^{-2\kappa y},\quad
 D_R(b)=1-\delta\psi(a-b),\quad
 \phi_R(x,b)=m_0\psi(x-b)/D_R(b).
\]

The age fields at remaining time \(s\) are

\[
 A_C(s,b)=\{e^{-rs}[I_b+C(a-b)]-I_b\}/S_C,
 \qquad
 A_R(s,b)=m_0e^{-rs}\psi(a-b)/D_R(b).
\]

On the half-line, \(\phi_C\) is **not bounded by one**. It has linear
growth, \(\phi_C(b,b)=0\), and spatial Lipschitz constant
\(\ell_C=q/(rS_C)\). The risk field remains in \([0,1]\).
All age fields and their first derivatives in \(s,b\) are bounded on the
compact age/boundary domain. These are the properties actually used below.
The same fields interpreted on a finite interval have the separate bounds
already proved in `../qvi_temporal_network/THEORY.md`.

## 2. Candidate-wall process, moments, and nonexplosion

For any deterministic Lipschitz wall in the interval, concatenate killed
Brownian excursions and deterministic waits. Consecutive events on each
sample path are separated by at least \(\tau\). Thus, on \([0,T]\),

\[
 N(T)\leq1+\lfloor T/\tau\rfloor.
\]

This directly constructs the prescribed-wall law without a circular flux
equation. It preserves probability. No event can occur at a deterministic
positive time with positive probability: within any excursion a hit at
exactly that time implies that a nondegenerate Gaussian position equals
the deterministic wall. Mixtures over birth times preserve this absence of
atoms, and release has positive gap. A time-zero convention is separate.

A Brownian motion can continue on the same probability space while a cell
is refractory. If active at time \(t\), its last starting point was its
original active state or \(a\). Therefore, on any finite horizon,

\[
 |X_t|\mathbf1_{\rm active}
 \leq |X_0|\mathbf1_{\rm initially\ active}+|a|+|\mu|T
             +2\sigma\sup_{s\leq T}|W_s|.
\]

The right side has finite expectation. The Call expectation is consequently
well-defined at all finite times, without a global boundedness assertion
for the Call field. Its field difference estimates below do not depend on
the size of this first moment.

## 3. Why one delay window has a fixed birth measure

Restart the proof at any time with a specified full physical law and
boundary value. Take a window \([0,h]\) with \(h<\tau\). New hits in
this window cannot release again within the window.

The active cohorts are exactly: the initially active law at time zero,
and the initial refractory mass released at its pre-existing remaining
times, always at the same physical point \(a\). Denote their joint birth
measure in time and starting position by \(\Lambda(ds,dz)\). It is the
same for every candidate boundary and has total mass at most one. Some
original refractory mass may not release during the window; its observation
is a direct smooth function of the current boundary.

This reasoning allows atoms in the release measure. It does not assume
bounded release density or a positive gap for the initially active law at
restart. The latter law can have mass arbitrarily close to the wall.

## 4. External Brownian lemma, with its exact use

We use Theorem 1 of Borovkov and Novikov's author-hosted 2004 working paper,
subsequently published in *Journal of Applied Probability* 42 (2005), 82–92.
For standard Brownian motion and Lipschitz upper boundaries of constant
\(K\), it bounds the difference of survival probabilities over duration
\(u\) by

\[
 (2.5K+2u^{-1/2})\|g-\widetilde g\|_\infty.
\]

This is a scalar crossing-probability estimate, not a total-variation
estimate for full paths or refractory phase laws. Source:
[author/UTS PDF, Theorem 1](https://www.uts.edu.au/sites/default/files/qfr-archive-02/QFR-rp115.pdf);
[journal metadata and DOI](https://doi.org/10.1239/jap/1110381372).

For physical lower walls \(b,\widehat b\) with speed bound \(M\), the
standard Brownian upper boundary for a birth at \((s,z)\) is
\(g(u)=[z+\mu u-b(s+u)]/\sigma\), using \(-W\) as Brownian motion.
It has Lipschitz constant \((|\mu|+M)/\sigma\). Thus, with
\(\varepsilon=\|b-\widehat b\|_\infty\), their first-hit CDFs obey

\[
 |F_b(u)-F_{\widehat b}(u)|
 \leq\varepsilon k(u),\qquad
 k(u)=A+B u^{-1/2},\quad
 A=\frac{2.5(|\mu|+M)}{\sigma^2},\quad B=\frac2\sigma.
 \tag{1}
\]

The constants are uniform in the starting position. With the current
parameters and \(M=.6\), \(A=44\), \(B=8\).

For a comparison of survival **indicators** on the same Brownian path,
use the envelope walls \(b^- =\min(b,\widehat b)\) and
\(b^+=\max(b,\widehat b)\). They have the same speed bound and differ
by at most \(\varepsilon\). Their survival events are nested, so (1)
also bounds the probability of the two original survival indicators
disagreeing. Comparing only two non-nested survival probabilities would
not by itself establish that stronger statement.

## 5. Call on the half-line: a first-moment estimate closes the gap

The bounded-risk estimate can use (1), but the unbounded Call cannot be
bounded by a survival probability times a uniform field maximum. Instead
use its zero boundary value and bounded spatial slope.

For the envelope walls, Call observations are pathwise ordered. On paths
surviving both walls at duration \(u\), their difference is at most
\(\ell_C\varepsilon\). If the higher wall is hit first, then at that
stopping time the process relative to the lower wall starts at a margin
\(y\leq\varepsilon\). Its subsequent relative drift is bounded above
by \(c=\max(\mu+M,0)\).

For Brownian motion with constant drift \(c\geq0\), volatility
\(\sigma\), initial point \(y\), and absorption at zero, its survival
probability satisfies

\[
 S_c(t,y)\leq y\left(\frac2{\sigma\sqrt{2\pi t}}
                              +\frac{2c}{\sigma^2}\right).
\]

This follows by differentiating the elementary reflected-Gaussian survival
formula in \(y\), using \(S_c(t,0)=0\). Stopping the first moment gives

\[
 \mathbb E_y[Z_t;T_0>t]
 =y+c\int_0^t S_c(v,y)\,dv
 \leq yK(t),\quad
 K(t)=1+\frac{4c\sqrt t}{\sigma\sqrt{2\pi}}
                   +\frac{2c^2t}{\sigma^2}.
 \tag{2}
\]

Pathwise comparison gives the same upper bound for the lower-wall relative
process. The strong Markov property at the higher-wall hit therefore yields
the cohort estimate

\[
 |\mathbb E[\phi_C(X_u,b(u));T_b>u]
   -\mathbb E[\phi_C(X_u,\widehat b(u));T_{\widehat b}>u]|
 \leq\ell_C[1+K(h)]\varepsilon,\qquad u\leq h.
 \tag{3}
\]

It holds uniformly even for active starting points arbitrarily near the
initial wall or arbitrarily far above it. Finite first moment is used only
to ensure the two original expectations exist. This is the step that avoids
a weaker square-root-in-\(\varepsilon\) bound.

## 6. Age observations need CDF control, not hit-time TV

For one active cohort, let \(F_b\) be its first-hit CDF and let
\(G(s,b)\) be either age field. At cohort duration \(u<h<\tau\), its
new refractory contribution is

\[
 \int_0^u G(\tau-u+v,b(t))\,dF_b(v).
\]

Let \(M_G\), \(L_{G,b}\), and \(L_{G,s}\) bound the field and its
two partial derivatives on the compact domain. Changing the boundary in
the integrand costs at most \(L_{G,b}\varepsilon\). Stieltjes
integration by parts for the remaining CDF difference gives

\[
 |\Delta\text{ age contribution}|
 \leq\varepsilon\left[
 L_{G,b}+M_G k(u)+L_{G,s}\int_0^u k(v)\,dv\right].
 \tag{4}
\]

No arbitrary bounded function of hitting time is used: these age fields
are differentiable in remaining time. This is why scalar CDF stability is
sufficient here. At a birth time itself, use the actual starting field;
the apparent \(u^{-1/2}\) bound need only hold for \(u>0\).

For risk, the active field is bounded by \(M_R=1\), with physical
boundary derivative bounded by a finite constant \(L_{R,b}\). Thus its
active contribution differs by at most
\(\varepsilon[L_{R,b}+k(u)]\). One convenient global bound is
\(L_{R,b}=\kappa/[2(1-\delta)]\), also valid for its age boundary
derivative. The positive compact reset gap allows smaller constants but is
not needed for finiteness of this bound.

## 7. Integrating the weakly singular kernel

Define

\[
 I_1(h)=\int_0^h k(u)\,du=Ah+2B\sqrt h,
\qquad
 I_2(h)=\int_0^h\int_0^u k(v)\,dv\,du
             =\frac A2h^2+\frac{4B}3h^{3/2}.
\]

Combine (3) or the active-risk bound with (4). Integrate in time and then
over the birth measure. Tonelli/Fubini applies since the bounds are
nonnegative and integrable. Its total mass is at most one, including
atomic releases. The still-refractory initial mass contributes a direct
\(L_{G,b}h\varepsilon\) term. It follows that

\[
 \int_0^h|m_C^b(t)-m_C^{\widehat b}(t)|\,dt
 \leq E_C(h)\varepsilon,
\]

\[
 E_C(h)=\{\ell_C[1+K(h)]+2L_{A_C,b}\}h
                 +M_{A_C}I_1(h)+L_{A_C,s}I_2(h),
 \tag{5}
\]

and

\[
 \int_0^h|m_R^b(t)-m_R^{\widehat b}(t)|\,dt
 \leq E_R(h)\varepsilon,
\]

\[
 E_R(h)=\{L_{R,b}+2L_{A_R,b}\}h
          +(1+M_{A_R})I_1(h)+L_{A_R,s}I_2(h).
 \tag{6}
\]

Both vanish as \(h\downarrow0\), at worst as \(O(\sqrt h)\). These
are **integrated-in-time moment bounds**. A uniform-in-time full-law TV
bound has not been asserted. In particular, an atom at a newly released
physical position corresponds to different moving-coordinate Dirac
measures under two walls, which cannot be close in TV.

For the current contract one may take
\(L_{A_C,b}=\ell_C\),
\(M_{A_C}=\max_{b}\max(C(a-b),c(b))/S_C\),
\(L_{A_C,s}=r\max_b|I_b+C(a-b)|/S_C\),
\(M_{A_R}=1\), \(L_{A_R,s}=r\), and
\(L_{A_R,b}=L_{R,b}\). All are finite and independent of restart law.

## 8. Local contraction that preserves the admissible wall class

Use the complete space of continuous paths beginning at the fixed boundary,
remaining in the boundary box, and Lipschitz with constant
\(M=\alpha w\). For a candidate path, construct its prescribed-wall law
as above. Define the map by solving the linear leak exactly:

\[
 (\Phi b)_i(t)=e^{-\alpha t}b_i(0)
       +\alpha\int_0^t e^{-\alpha(t-s)}
                         T_i(s,b,m^b)\,ds.
 \tag{7}
\]

Every target is in the boundary interval. Formula (7) is a convex average,
and its derivative is \(\alpha(T_i-(\Phi b)_i)\), bounded by
\(\alpha w\). Thus \(\Phi\) maps this complete space into itself.
The naive map \(b(0)+\int\alpha[T(b)-b]\) would not automatically have
this invariance; variation of constants is essential to this proof.

Using \(\operatorname{sigmoid}'\leq1/4\), (5), and (6), a sufficient
contraction coefficient in the maximum norm is

\[
 Q(h)=\alpha\max_i\left[
 \frac12\Big(\sum_j|L_{ij}|\Big)h
 +\frac w4\{g_{Ci}E_C(h)+g_{Ri}E_R(h)\}\right].
 \tag{8}
\]

For any fixed finite parameters, \(Q(h)\to0\). Choose
\(0<h<\tau\) with \(Q(h)<1\). Banach's theorem then gives a unique
boundary path and its unique full law on this window. This is a proof
interval, not a recommended numerical integration step or a performance
claim. The conservative constants can make it much smaller than the
empirically usable model step.

## 9. Global continuation and uniqueness

At the window end, pass the full physical law and boundary as initial data
for the next window. The law remains a probability law with finite first
moment. All constants in (5)–(8) depend on the fixed parameters and compact
field domain, not on that restart law. The same positive window length can
therefore be used repeatedly, covering any finite horizon in finitely many
steps.

Two global solutions agree on the first window by the contraction theorem;
their complete terminal laws then agree, so induction proves agreement on
every window. Thus the coupled deterministic boundary and regenerative law
are globally unique. This proof permits the usual near-wall density created
by preceding excursions and makes no false renewal-gap assumption about
that density.

The resulting law is the unique **mild/renewal solution** of the coupled
moving-boundary Fokker–Planck and remaining-age transport system. In physical
coordinates its formal equations are

\[
 \partial_t p=-\mu\partial_xp+D\partial_{xx}p+\ell\,\delta_a,
 \quad x>b(t),\quad p(b(t),t)=0,
\]

\[
 \partial_t h-\partial_s h=0,\qquad
 h(\tau,t)=j(t),\qquad \ell(t)=h(0,t).
\]

When traces exist, \(j=D\partial_xp(b(t)+,t)\); otherwise boundary
sources and initial ages are interpreted as measures. Under the coordinate
change \(y=x-b(t)\), the active drift is \(\mu-\dot b\) and release
is at \(a-b(t)\). The probabilistic construction supplies the mild
interpretation and mass conservation. It does not assert arbitrary
classical boundary regularity or uniqueness in an unspecified larger class
of distributional PDE solutions.

## 10. Stronger exclusion of a finite-time firing-rate blowup

The minimal hypotheses already exclude infinitely many events per path and
event-time atoms. A bounded **density** of events needs an additional
condition on the original active law; a finite first moment alone is not
that condition.

Assume now that the original active support lies at distance at least
\(\gamma_0>0\) above its original wall. Set
\(\gamma_* =\min(\gamma_0,\gamma)>0\). All original active cohorts
and later release cohorts start with this positive gap. This statement is
about their true birth times, not the near-wall active law at proof restarts.

A tangent-line comparison used in Lemma 1 of the cited author paper gives
the first-crossing density estimate for a standard Brownian upper boundary
\(g\) of Lipschitz constant \(K\):

\[
 f(u)\leq
 \frac{g(u)+Ku}{\sqrt{2\pi u^3}}
                    e^{-g(u)^2/(2u)}.
 \tag{9}
\]

For completeness, the comparison line is
\(g_u(s)=g(u)+K(u-s)\). It lies above the boundary for \(s<u\),
and below it for \(s>u\). A boundary first-hit in \((u,u+\eta)\)
therefore entails a line first-hit in that interval. The reflected-Gaussian
first-hit density for the line gives (9). This argument also establishes
absolute continuity locally away from time zero.

For every birth in the current model,
\(g(0)\geq\gamma_*/\sigma\) and
\(K=(|\mu|+M)/\sigma\). The right side of (9) has a finite common
supremum on \(0<u\leq T\): at small \(u\) the positive initial gap
gives exponential suppression; away from zero the Gaussian factor bounds
the supremum over all possible starting positions. Denote any such bound
by \(F_{\gamma_*}(T)<\infty\).

On \([0,T]\), the total active-birth measure, including the initial
active law, has mass at most \(1+\lfloor T/\tau\rfloor\). Integrating
the uniform cohort density bound over this measure yields

\[
 0\leq j(t)\leq F_{\gamma_*}(T)
                     [1+\lfloor T/\tau\rfloor]
 \quad\text{for almost every }t\in[0,T].
 \tag{10}
\]

Consequently the firing density is locally bounded: there is no finite-time
firing-rate blowup under this strengthened initialization. Initial age atoms
are allowed and can create atomic **release** times; they do not create
atomic firing times because release has a positive gap. The present
prototype's continuum initial atom at \(a\) satisfies this condition.

The mechanism differs from instantaneous firing-rate-driven or
spike-jump-driven mean-field models. Here a priori bounded wall velocity,
strict delay, and finite expectation feedback are assumptions used in the
proof; the result must not be transferred to those different equations.

## 11. Remaining numerical and modeling questions

1. **Finite grid and upper cap.** The theorem above is on a half-line.
   The implementation's upper absorbing exit and escape ledger define a
   different finite-domain process. `FINITE_CORRIDOR.md` proves that
   continuous process well-posed too, using an additional exit-side
   argument; it does not infer lower-hit CDF stability merely from a
   two-sided survival CDF bound.
2. **Convergence.** Global uniqueness identifies a candidate continuum
   limit, but the joint space/age/time/reset-deposition refinement still
   requires tightness and consistency at absorption, age transport, and
   reinjection. If targeting the half-line, upper-cap removal or a
   quantitative truncation estimate is also needed. Small numerical
   refinement differences are not a proof of these steps.
3. **Gradients.** The contraction coefficient is for a short-time forward
   law construction, not a uniform-in-time bound on parameter derivatives.
   Its repeated use may amplify perturbations, and existence/uniqueness
   does not establish continuum gradient convergence.
4. **Optimality and performance.** Frozen QVI fields remain local analytic
   observables. This theorem does not turn the learned future boundary into
   the optimal policy of one global objective, prove training superiority,
   or supply a task-level replacement for BP.

## Evidence and review status

The proof's external input is the explicitly cited crossing estimate and
its tangent-line density argument; the source-to-model scaling, Call
strong-Markov estimate, age-CDF calculation, cohort Fubini bound, and global
feedback construction are derived here. A second agent independently
checked this chain, including the near-wall restart and atomic-release
issues. `certificate.py` calculates the declared finite constants and a
sufficient proof-window certificate; its output is a check of algebra and
domains, not a numerical experiment offered as a proof.
