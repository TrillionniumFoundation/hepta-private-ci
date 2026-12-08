# Local nonlinear stability from an eventual differentiable state map

## Status and scope

This is a completed proof with independent in-session mathematical review, recorded in [LOCAL_NONLINEAR_REVIEW.md](LOCAL_NONLINEAR_REVIEW.md). It is a new extension and is not included in the frozen v4 publication manifest. The review is not external peer review.

The model is the **autonomous single-neuron half-line** reset-QVI system with the canonical physical coefficients, Call/Risk fields, gains .7 and 14.5, relaxation 1.5, no self-link, and constant drive −4.185. It keeps the complete active density and refractory age density. The two equilibria are those enclosed by the stationary brackets in [RENEWAL_SPECTRUM_AND_MARGIN.md](RENEWAL_SPECTRUM_AND_MARGIN.md).

The proof establishes a local nonlinear conclusion in the same weighted state space as [FULL_LAW_LINEAR_STABILITY.md](FULL_LAW_LINEAR_STABILITY.md), while respecting the short-time differentiability obstruction in [NONLINEAR_STATE_TOPOLOGY.md](NONLINEAR_STATE_TOPOLOGY.md). The decisive distinction is that the full state map is proved differentiable at a **fixed time greater than the refractory delay**. Short-time observation maps are used to solve the boundary feedback; short-time state maps are not assumed C1.

## 1. Statement

Set \(v=.5,D=.03125,\tau=.1\), physical reset \(a=.2\), and weight exponent \(a_*=v/(2D)=8\). Let

\[
 \mathcal X=L^1((0,\infty),e^{a_*y}\,dy)\oplus L^1(0,\tau),
 \qquad\mathcal X_0=\{(p,q):\int p+\int q=0\}.
\]

An initial state is a complete probability density \(P_0=(p_0,q_0)\) together with a boundary \(b_0\). The active density is specified in the relative coordinate \(y=x-b_0>0\), and the refractory coordinate is remaining time \(0<\xi<\tau\).

The initial data are mild density data. No trace condition such as \(p_0(0)=0\) or an age-inflow/initial-flux matching condition is imposed; such traces need not exist for L1 data. The event density is allowed to be unbounded near time zero, and §3 proves the required integrable bounds. A change in \(b_0\) keeps the supplied relative density fixed and shifts its physical initial positions by the same amount. Holding an arbitrary physical density fixed while sweeping the initial wall would be a different initial-data map and is not silently substituted here.

For either certified equilibrium \((\pi_*,b_*)\), and for every \(0<\omega<.05\), there are constants \(r>0,C<\infty\) such that every nonnegative normalized initial density satisfying

\[
 \|P_0-\pi_*\|_{\mathcal X}+|b_0-b_*|<r
\]

generates a solution for all \(t\geq0\) with

\[
 \|P(t)-\pi_*\|_{\mathcal X}+|b(t)-b_*|
 \leq C e^{-\omega t}
       (\|P_0-\pi_*\|_{\mathcal X}+|b_0-b_*|). \tag{1}
\]

The radius and transient constant are existence bounds obtained below; no numerical basin radius is asserted. The conclusion is local nonlinear stability of each of two distinct equilibria, hence local bistability for this particular scalar half-line model. It does not establish a global basin decomposition, stability for arbitrary neuron links, or an infinite-time equilibrium for the finite permanent-escape solver.

## 2. Prescribed walls and an arbitrary initial full law

Fix a finite horizon \(T\). Work locally in Lipschitz paths \(b\in W^{1,\infty}(0,T)\) with bounded norm and a common positive reset gap

\[
 a-b(t)\geq g_0>0.
\]

The wall values also lie in a fixed compact interval. Let

\[
 \gamma_u(z)=(4\pi Du)^{-1/2}e^{-z^2/(4Du)},\qquad u>0.
\]

For a birth at physical point \(x\) at time \(r\), write the half-line Durbin source and wall kernel as

\[
 G_b(t;r,x)=\left[\frac{x-b(t)}{t-r}+b'(t)\right]
                 \gamma_{t-r}(x-v(t-r)-b(t)),
\]

\[
 K_b(t,s)=\left[\frac{b(t)-b(s)}{t-s}-b'(t)\right]
                 \gamma_{t-s}(b(t)-b(s)+v(t-s)). \tag{2}
\]

These identities also hold almost everywhere for the stated W1-infinity walls; no norm-density of smooth walls in that space is assumed. Here is a direct measure-level justification. Let \(dF\) be one excursion's first-hit measure, before assuming a time density. It has no atom at a deterministic finite time \(t\): a first hit at exactly \(t\) requires \(X_t=b(t)\), whereas \(X_t\) has a Gaussian density. Strong Markov decomposition of the free physical Gaussian tail gives

\[
 \Phi\!\left(\frac{b(t)-x+v(t-r)}{\sqrt{2D(t-r)}}\right)
 =\int_{[r,t]}
 \Phi\!\left(\frac{b(t)-b(s)+v(t-s)}{\sqrt{2D(t-s)}}\right)\,dF(s).
\]

Here the right integral is with respect to \(dF(s)\); its diagonal kernel is assigned its continuous limit \(1/2\), which does not affect an atomless measure. The tail kernel is \(1/2+L(t,s)\), where \(|L(t,s)|\leq C\sqrt{t-s}\), \(L(s,s)=0\), and its time derivative exists at Lebesgue times of \(b'\), with \(|\partial_t L(t,s)|\leq C(t-s)^{-1/2}\). Writing \(L(t,s)=\int_s^t\partial_u L(u,s)du\) and applying Fubini shows that its convolution with the finite measure \(dF\) is absolutely continuous: the absolute double integral is at most \(2C\sqrt{T-r}\,F([r,T])\). The left Gaussian tail is absolutely continuous as well; its near-initial derivative is integrable because \(x>b(r)\). Thus the identity \(Q(t)=F([r,t])/2+\int L(t,s)dF(s)\) proves that \(F\) itself is absolutely continuous, with an L1 density \(f\). The tail identity consequently differentiates almost everywhere, with endpoint contribution \(f(t)/2\).

The boundary-density identity needs no assumed killed-density trace regularity. For any fixed \(z<b(t)\), the same strong Markov argument gives the exact sub-wall free-tail identity with \(b(t)\) replaced by \(z\) in both Gaussian tails. Differentiate that identity in \(z\); its fixed positive distance below the wall gives an exponentially integrable near-diagonal bound. Now let \(z\uparrow b(t)\). The derivative kernel is dominated by \(C(t-s)^{-1/2}\), and \(\int_r^t |f(s)|(t-s)^{-1/2}ds\) is finite for almost every \(t\) by Fubini. Dominated convergence therefore gives

\[
 \gamma_{t-r}(x-v(t-r)-b(t))
 =\int_r^t f(s)\gamma_{t-s}(b(t)-b(s)+v(t-s))\,ds
\]

almost everywhere. Subtract \(b'(t)+v\) times this density identity from twice the differentiated tail identity. The resulting equation is exactly \(f(t)=G_b(t;r,x)+\int_r^tK_b(t,s)f(s)ds\), with (2)'s signs. This derivation works at Lebesgue times and never differentiates a nonexistent classical wall acceleration.

Integrating the excursion identity against the initial active density and initial age release density, then using strong Markov regeneration, gives the complete event-density equation

\[
 j_b(t)=A_b(t)+\int_0^t H_b(t,s)j_b(s)\,ds, \tag{3}
\]

\[
 A_b(t)=\int_0^\infty p_0(x)G_b(t;0,b(0)+x)\,dx
       +\int_0^{\min(t,\tau)}q_0(r)G_b(t;r,a)\,dr,
\]

\[
 H_b(t,s)=K_b(t,s)+\mathbf1_{s+\tau<t}G_b(t;s+\tau,a).
\]

The physical initial position in the first integral is \(b(0)+x\), since \(p_0\) is specified in relative coordinates. This matters when differentiating \(b(0)\). The release density is

\[
 \nu_b(s)=q_0(s)\mathbf1_{0<s<\tau}
            +j_b(s-\tau)\mathbf1_{s>\tau}. \tag{4}
\]

For signed initial densities these formulas define the linear extension of the prescribed-wall law. This extension supplies an open neighborhood in the affine mass-one state space for differentiation. Nonnegative initial densities give the usual positive, mass-preserving physical law.

## 3. Event-density regularity does not require an initial boundary gap

All constants in this section are uniform on a fixed bounded wall neighborhood and finite horizon. The same-wall kernel satisfies

\[
 |K_b(t,s)|\leq C_T(t-s)^{-1/2}.
\]

A wall direction \(h\) enters through \(h(t)-h(s)=O(t-s)\), while the reset source and all its wall derivatives have a positive-gap Gaussian factor near \(t=s+\tau\). Consequently \(b\mapsto H_b\) is C1 in the weakly singular kernel norm

\[
 \|H\|_{\mathcal K_T}=\mathop{\rm ess\,sup}_{s<t}
                  \sqrt{t-s}\,|H(t,s)|.
\]

The Gaussian Taylor remainder proves this directly; the first and second variations are bounded by \(C_T\|h\|_{W^{1,\infty}}(t-s)^{-1/2}\) and the corresponding product of direction norms. The reset indicator has a fixed interface, and the positive-gap source and its derivatives extend by zero there.

The new issue is the arbitrary initial active density, which may approach the absorbing boundary. Put

\[
 \Delta b(t)=b(t)-b(0),\quad
 G_b^0(t,x)=\left[\frac{x-\Delta b(t)}t+b'(t)\right]
                \gamma_t(x-vt-\Delta b(t)).
\]

Since \(|\Delta b(t)|\leq Bt\), completion of the Gaussian square gives

\[
 |G_b^0(t,x)|\leq C_T(x/t+1)t^{-1/2}e^{-x^2/(C_Tt)},
 \quad \sup_{x\geq0}\int_0^T|G_b^0(t,x)|\,dt<\infty. \tag{5}
\]

The integral of \(x t^{-3/2}e^{-x^2/(C t)}\) is uniformly bounded in \(x\); the remaining \(t^{-1/2}\) term is integrable. For a wall direction, \(h(t)-h(0)=O(t)\). Differentiating the displayed source, not holding its physical initial position incorrectly fixed, yields

\[
 \sup_{x\geq0}|DG_b^0[h](t,x)|
      \leq C_T\|h'\|_\infty t^{-1/2}, \tag{6}
\]

and a second-variation bound \(C_T\|h_1'\|_\infty\|h_2'\|_\infty\) on \(0<t\leq T\). To see the powers, a first Gaussian variation contributes \(O(t\|h'\|)\) to its displacement; the resulting polynomial is bounded by \(1+x^2/t+O(x+t)\) times the Gaussian. A second variation has leading polynomial \(x^3/t\) times \(t^{-1/2}e^{-x^2/(Ct)}\), whose supremum is bounded. Thus (6) supplies an integrable, uniform operator derivative even without a gap for the initial density.

It follows that the first source in (3) is jointly C1 into \(L^1(0,T)\) in \((b,p_0)\). It is also C1 into \(L^\infty(\delta,T)\) for every fixed \(\delta>0\). The initial-age source is C1 into \(L^\infty(0,T)\) in \((b,q_0)\), since its births all have the positive physical reset gap and \(q_0\in L^1\).

The Volterra resolvent is controlled without a smallness hypothesis. If \(|H(t,s)|\leq M(t-s)^{-1/2}\), its iterated kernels satisfy

\[
 |H^{(*n)}(t,s)|\leq
 \frac{M^n\Gamma(1/2)^n(t-s)^{n/2-1}}{\Gamma(n/2)}.
\]

The sum \(R_H=\sum_{n\geq1}H^{(*n)}\) converges and satisfies
\(|R_H(t,s)|\leq C_T(t-s)^{-1/2}\). The differentiated series converges uniformly in the same weighted kernel norm on bounded neighborhoods; equivalently its terms are the convergent insertions of \(DH\) between resolvents. Therefore

\[
 j_b=A_b+R_{H_b}A_b
\]

is jointly C1 into \(L^1(0,T)\). It is C1 into \(L^\infty(\delta,T)\) as well. An explicit estimate for the latter is obtained by splitting each convolution at \(s=t/2\):

\[
 \|R_H A\|_{L^\infty(\delta,T)}
 \leq C_T\left[\delta^{-1/2}\|A\|_1
              +\sqrt T\|A\|_{L^\infty(\delta/2,T)}\right]. \tag{7}
\]

The same estimate applies to the differentiated kernel. This avoids assuming beforehand that the event density is bounded near time zero.

## 4. The complete state map is jointly C1 when T exceeds the delay

The exact active density in relative coordinates is the heat-layer representation

\[
 \begin{aligned}
 p_b(t,y)={}&\int_0^\infty
 \gamma_t(y+b(t)-b(0)-x+vt)p_0(x)\,dx\\
 &+\int_0^t\nu_b(s)\gamma_{t-s}(y+b(t)-a+v(t-s))\,ds\\
 &-\int_0^t j_b(s)\gamma_{t-s}(y+b(t)-b(s)+v(t-s))\,ds,
 \qquad y>0. \tag{8}
 \end{aligned}
\]

The age density is

\[
 q_b(t,\xi)=q_0(\xi+t)\mathbf1_{\xi+t<\tau}
       +j_b(t-\tau+\xi)\mathbf1_{t-\tau+\xi>0}. \tag{9}
\]

The full birth-density derivative is retained through (4); differentiating the source location while freezing the delayed event density would not differentiate (8).

Weighted Gaussian derivative estimates, obtained by completing the square, give for \(k=0,1,2\)

\[
 \int_0^\infty e^{a_*y}|\partial_z^k\gamma_u(y-z)|\,dy
 \leq C_T u^{-k/2}e^{a_*z},\qquad0<u\leq T, \tag{10}
\]

where the constant absorbs the fixed weight and finite-time exponential factors. For initial centers this factor is bounded by \(C_Te^{a_*x}\); for reset and wall centers it is bounded by \(C_T\).

The first line of (8), at a fixed positive terminal time, is a C1 family of bounded operators from the weighted initial-density space to itself. In the wall layer, a direction changes the Gaussian center by \(h(s)-h(T)\), bounded by \((T-s)\|h'\|_\infty\). Its first and second kernel derivative norms are consequently bounded by

\[
 C_T\sqrt{T-s}\|h'\|_\infty,
 \qquad C_T(T-s)\|h_1'\|_\infty\|h_2'\|_\infty.
\]

Thus the wall layer is a C1 operator family on \(L^1\) event densities, including arbitrarily recent hits.

Only the birth layer has an unsuppressed center variation \(-h(T)\), with derivative norm \(C_T(T-s)^{-1/2}|h(T)|\). Now use **T>tau**. Set \(\delta=(T-\tau)/2>0\). Initial refractory mass is supported in release times \(s\leq\tau=T-2\delta\). On the final strip \([T-\delta,T]\), (4) instead reads \(\nu_b(s)=j_b(s-\tau)\), whose time argument is at least \(\delta\). By §3, the map into

\[
 \mathcal V_T=L^1(0,T)\cap L^\infty(T-\delta,T)
\]

is jointly C1.

The birth potential is C1, in operator norm, from \(\mathcal V_T\) to the weighted active L1 space. Its derivative is bounded on the old portion by \(C_T\delta^{-1/2}\|\nu\|_1\), and on the final strip by

\[
 C_T\|\nu\|_\infty\int_0^\delta u^{-1/2}\,du
       =2C_T\sqrt\delta\|\nu\|_\infty.
\]

For derivative continuity, first remove the last strip \(0<T-s<\varepsilon\); its derivative operator norm is at most \(C_T\sqrt\varepsilon\). On the remaining interval the Gaussian derivative is uniformly continuous in the center in weighted L1, or can be bounded using its second derivative. Let the center perturbation tend to zero and then \(\varepsilon\) tend to zero. This proves operator-norm continuity of the first derivative. No integrable global second-derivative bound is asserted: its naive \(u^{-1}\) estimate would fail here.

Finally, at \(T>\tau\), (9) is just the restriction and translation of \(j_b\), a bounded linear map from \(L^1(0,T)\) into the age L1 space. Combining these operator statements with §3 proves

\[
 (b,P_0)\longmapsto P_b(T)
 \quad\text{is jointly C1 from }W^{1,\infty}\times\mathcal X
       \text{ to }\mathcal X,\qquad T>\tau. \tag{11}
\]

The inequality \(T>\tau\) is essential to this proof and is consistent with the retained short-time counterexample.

## 5. Smooth observations before a full delay

The actual active Call/Risk fields and their first two spatial/boundary derivatives have at most linear growth in \(y\), uniformly on compact boundary intervals. Their age fields have bounded first two boundary derivatives on \([0,\tau]\). These properties follow directly from their exponential and affine formulas. Release value matching holds for both channels; no firing-entry value matching is assumed.

For an active observation field \(f_A\), define

\[
 Q_f(t,s,x)=\int_0^\infty f_A(y;b(t))
       \gamma_{t-s}(y+b(t)-x+v(t-s))\,dy.
\]

Pair (8) with \(f_A\) and (9) with its age field. This expresses the complete observation as initial, birth, wall and age integrals against \(p_0,q_0,j_b,\nu_b\).

At reset centers \(x=a\), integration by parts moves a center derivative onto \(\partial_y f_A\), with a boundary term \(f_A(0;b)\gamma_u(a-b(t)-vu)\). The reset gap makes this term, and its next derivative, uniformly bounded down to \(u=0\). Thus \(Q_f(t,s,a)\) and its first two wall variations are uniformly bounded. The birth observation therefore requires only \(\nu\in L^1\), even at short times.

At a wall center, the potentially singular boundary term has order \(u^{-1/2}\), but a geometric variation has factor \(h(t)-h(s)=O(u)\). At an initial active center, its corresponding factor is \(h(t)-h(0)=O(t)\). The current-boundary derivatives of the field itself are bounded in the weighted dual norm. These facts give uniform operator bounds and C1 continuity for the initial and wall observation integrals. The age integrals have bounded kernels and fixed time endpoints. Together with §3, this proves

\[
 (b,P_0)\longmapsto (C_b,R_b)
 \quad\text{is jointly C1 into }L^\infty(0,T)^2. \tag{12}
\]

This is an observation statement, not the false assertion that the full state map is jointly C1 at every short time.

## 6. Close feedback on the whole velocity history

For the fixed autonomous controller, let

\[
 F(b,C,R)=\alpha\{b_-+\mathrm{span}\,\operatorname{sigmoid}
                  (d-g_CC+g_RR)-b\}.
\]

Write the wall path as \(b=b_0+Jv_b\), where \((Jv_b)(t)=\int_0^t v_b(s)\,ds\), and form the causal map

\[
 \Gamma_T(v_b;b_0,P_0)(t)
 =F\bigl(b(t),C_b(t),R_b(t)\bigr).
\]

By (12), this map is C1 on the velocity space \(L^\infty(0,T)\) and the initial-state parameters. At the equilibrium, \(v_b=0\) is its fixed point.

To invert \(I-D_v\Gamma_T\), use causality and a genuinely small suffix bound. Fix the past to time \(s\), and perturb velocity only on a following window of length \(H<\tau\). The wall direction then satisfies \(h(s)=0\), \(\|h\|_\infty\leq H\|\delta v\|_\infty\). No new hit on that window can release before its end. The initial active source estimate (6) gives an \(L^1\) event-density variation bounded by \(C\sqrt H\|\delta v\|\|P_s\|_{\mathcal X}\). The initial-age reset source gives \(CH\|\delta v\|\|P_s\|\), and the wall Volterra derivative has \(L^1\)-operator norm \(C\sqrt H\|\delta v\|\). Its short-window inverse is uniformly bounded for small enough \(H\).

More explicitly, write \(U=\|\delta v\|_\infty\), \(M_s=\|P_s\|_{\mathcal X}\), and choose a fixed window ceiling \(H_0\leq\min(\tau,1)\). The preceding Gaussian bounds give constants \(C_K,C_D,C_A\), independent of the actual \(H\leq H_0\) and of window placement, with

\[
 \|K\|_{L^1\to L^1}\leq2C_K\sqrt H,\quad
 \|DK\|_{L^1\to L^1}\leq2C_D\sqrt H\,U,\quad
 \|DA\|_1\leq C_A(\sqrt H+H)M_sU.
\]

The event measure on a window shorter than \(\tau\) has \(\|j\|_1\leq M_s\): each trajectory starting in either phase can fire at most once, and the signed-law bound follows by total variation. If \(2C_K\sqrt H\leq1/2\), differentiating \((I-K)j=A\) gives

\[
 \|Dj\|_1\leq
 \frac{C_A(\sqrt H+H)+2C_D\sqrt H}{1-2C_K\sqrt H}\,M_sU.
\]

This displays the vanishing suffix bound and its uniform denominator; it does not appeal to an unquantified small-history assumption.

The observation kernels in §5 then give

\[
 \|D_v(C,R)\|_{L^\infty(s,s+H)}
 \leq C\sqrt H\,\|P_s\|_{\mathcal X}\|\delta v\|_\infty,
\]

and hence

\[
 \|D_v\Gamma_T\|_{\text{suffix block}}
 \leq C(H+\sqrt H\|P_s\|_{\mathcal X}). \tag{13}
\]

For the displayed sigmoid controller, one may take the direct term \(\alpha H\) plus an observation term bounded by
\((\alpha\,\mathrm{span}/4)(g_C+g_R)C_{\rm obs}\sqrt H\,M_s\), with \(C_{\rm obs}\) supplied by the just-established source and observation estimates. The fixed physical coefficients, reset gap and compact wall interval determine these constants.

At the stationary reference \(P_s=\pi_*\), choose a fixed small \(H\) making every diagonal block norm less than one. Partition \([0,T]\) into finitely many such blocks. The derivative is lower triangular by causality. Solve \((I-D_v\Gamma_T)u=f\) successively on these blocks: each diagonal block has a Neumann inverse, and each preceding-block contribution is bounded because the full derivative is bounded. Finite forward substitution gives a bounded inverse on the whole \(L^\infty(0,T)\) space.

The Banach implicit function theorem therefore yields a C1 solution map

\[
 (b_0,P_0)\longmapsto v_b\in L^\infty(0,T),
 \quad (b_0,P_0)\longmapsto b\in W^{1,\infty}(0,T), \tag{14}
\]

on a neighborhood of the equilibrium, for every fixed finite \(T\). The neighborhood may shrink with \(T\). Causal short-window uniqueness identifies this solution with the physical feedback dynamics. Positivity and mass preservation hold for nonnegative normalized initial laws.

For such a solution, the sigmoid target stays in \([b_-,b_+]\). Variation of constants in \(b'=\alpha(\mathrm{target}-b)\) therefore preserves that boundary interval when the initial boundary lies inside it, and gives \(|b'|\leq\alpha\,\mathrm{span}\). The physical reset gap consequently remains positive. This does not require an additional unproved trajectory admissibility assumption.

Crucially, block inversion is performed only on the **velocity-history derivative**. It does not differentiate an intervening full state at each short block boundary. Composing nonexistent short-time C1 state maps would conflict with the counterexample and is not used here.

For \(T>\tau\), combine (14) with (11). The autonomous full-state map

\[
 \Phi_T:(P_0,b_0)\longmapsto(P(T),b(T))
\]

is jointly C1 on an open neighborhood in the affine mass-one space \((\pi_*+\mathcal X_0)\times\mathbb R\).

## 7. The nonlinear transport and reset terms have not been omitted

The exact moving-coordinate equation is \(P'=A_bP+b'CP\), where \(C\) differentiates the active density. With the exact, moving stationary center \(w=P-\pi_b\), it is

\[
 w'=A_bw+b'Cw+S_b b',\qquad
 S_b=C\pi_b-\partial_b\pi_b=(j_{\rm stat}(b)/v)(\chi-\pi_b),
 \quad j_{\rm stat}(b)=(\tau+(a-b)/v)^{-1}. \tag{15}
\]

The unbounded term \(Cw\) is not treated as a bounded vector field on \(\mathcal X\), and the reset operator is not frozen. Instead, (2)–(11) prove the required differentiability through their full Gaussian potentials and event-density dependence. In particular the recent-release gradient is controlled by its integrable \(u^{-1/2}\) norm only **after** deriving the needed release-density bound away from initial time.

Differentiating the now-proved fixed-time map at the stationary point agrees with the complete weak linearization. One can identify this derivative along each fixed direction: the prescribed-wall transition is strongly continuous in the wall for a fixed initial L1 density, the baseline stationary law has the stronger short-time regularity in §8, and differentiation of the heat potentials against smooth test functions gives (15)'s linearization. The initial-density/wall mixed increment is then \(o(\varepsilon)\) for that fixed direction. This identification does not assert a uniform short-time Fréchet remainder over arbitrary varying initial-density directions; that is precisely the property the short-time counterexample refutes. At \(T>\tau\), the separately proved Fréchet derivative agrees with these directional derivatives.

The bounded tangent-coordinate form and its uniqueness are established in [FULL_LAW_LINEAR_STABILITY.md](FULL_LAW_LINEAR_STABILITY.md); no independent alternative linear model is introduced. Therefore its derivative is the complete linearized solution operator \(L(T)\), and the prior theorem gives

\[
 \|D\Phi_T(\pi_*,b_*)\|\leq C_{\rm lin}e^{-.05T},\qquad T>\tau. \tag{16}
\]

## 8. Uniform intermediate-time control without joint C1 of the state path

One still needs to control times between the long steps. The heat representation, the L1 event-density bound and the finite-time Gaussian moment estimate give

\[
 \sup_{0\leq t\leq T}\|P_b(t)\|_{\mathcal X\to\mathcal X}\leq C_T
\]

uniformly over a bounded admissible wall neighborhood, where \(P_b(t)\) here denotes the prescribed-wall linear transition operator.

For the particular baseline initial law \(\pi_*\), its active density is \(O(y)\) at the absorbing wall and its initial age density is bounded. Integrating the source in (5) against this \(O(y)\) density makes the source bounded even at time zero; the same Gaussian calculation applies to its first wall variation. Thus the full event and release densities for baseline initial law are C1 into \(L^\infty(0,T)\) on a wall neighborhood. The recent-birth derivative in (8) is now bounded uniformly in terminal time by \(C\int_0^t u^{-1/2}du\). The other potentials have the bounds already proved. Consequently

\[
 \sup_{0\leq t\leq T}
 \|P_b(t)\pi_*-P_{b_*}(t)\pi_*\|_{\mathcal X}
 \leq C_T\|b-b_*\|_{W^{1,\infty}(0,T)}. \tag{17}
\]

For a nearby arbitrary initial density, split exactly

\[
 P_b(t)P_0-\pi_*
 =P_b(t)(P_0-\pi_*)+
   [P_b(t)\pi_*-P_{b_*}(t)\pi_*].
\]

Using the bounded transition operator, (17), and (14) gives a finite uniform local bound

\[
 \sup_{0\leq t\leq T}
 [\|P(t)-\pi_*\|_{\mathcal X}+|b(t)-b_*|]
 \leq L_T[\|P_0-\pi_*\|_{\mathcal X}+|b_0-b_*|]. \tag{18}
\]

This estimate is a local Lipschitz bound relative to the equilibrium. It does not assert the invalid joint C1 property of the entire short-time state path.

## 9. Long-step contraction proves the nonlinear theorem

Fix \(0<\omega<.05\). Choose \(T_*>\tau\) so large that

\[
 C_{\rm lin}e^{-.05T_*}<\tfrac12e^{-\omega T_*}.
\]

By C1 continuity of \(\Phi_{T_*}\), shrink an open ball around the equilibrium so that its derivative norm everywhere on the ball is at most \(q=e^{-\omega T_*}<1\). The ball is taken in the affine mass-one space, with its boundary coordinate strictly inside the admissible interval. The Banach-space mean-value estimate shows that \(\Phi_{T_*}\) maps the ball into itself and contracts distance to the equilibrium by \(q\).

The full law, including remaining age, is the Markov state; the controller is autonomous. Hence these local solutions concatenate consistently and have the semigroup property. At multiples of \(T_*\), the distance is at most \(q^n\) times its initial value. For \(t=nT_*+s\), \(0\leq s<T_*\), apply (18) to the state at \(nT_*\). This gives (1) with \(C=L_{T_*}e^{\omega T_*}\).

The same argument applies to each of the two distinct equilibria. Their attraction neighborhoods can be chosen disjoint. The proof establishes two local attracting full-law states for this specified half-line neuron, while leaving their quantitative basin sizes, intervening global dynamics, finite-corridor long-time behavior and linked-network stability as separate questions.

The initial-state neighborhood is in weighted L1 around a stationary density. It does not assert that the model's point-reset initialization lies in that neighborhood, or that every such initialization eventually enters it. Positive-time smoothing and basin membership are distinct statements.

## 10. Actual-scheme qualification and retained limitations

[EVENTUAL_SMOOTHING_QUALIFICATION.md](EVENTUAL_SMOOTHING_QUALIFICATION.md) qualifies the key early/late reset-smoothing mechanism with the actual centered FV, cubic B-spline deposition, and full refractory FIFO. It retains every state and derivative array. The before-delay strong tangent grows exactly as \(1.5/h\) for a mesh-concentrating initial age packet released on the last tick. After the delay the corresponding norms settle under refinement, including a case with another delayed release. Complete-state finite differences check the implementation's derivative.

These runs use a prescribed constant wall. They illustrate the mechanism and test the implemented full-renewal tangent; they are not an independent numerical proof of closed-loop attraction. The nonlinear conclusion follows from §§2–9 and the prior certified linear theorem. Its remaining limits are explicit: a scalar half-line neuron, normalized weighted-L1 density data, a local and nonquantified attraction neighborhood, and the specified physical coefficients and gains. There is no claim of a computed basin, attraction of point-reset initialization, arbitrary network stability, finite-permanent-escape stationarity, or training-performance advantage.
