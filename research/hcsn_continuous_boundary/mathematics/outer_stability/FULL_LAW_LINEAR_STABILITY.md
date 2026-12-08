# Weighted stability of the complete linearized single-neuron law

## 1. The additional theorem

This note supplies the extra argument needed to pass from the scalar boundary transfer certificate to a state-space result. It is restricted to the canonical **single-neuron half-line** model at either of the two stationary outer branches certified in [RENEWAL_SPECTRUM_AND_MARGIN.md](RENEWAL_SPECTRUM_AND_MARGIN.md), with gains .7 and 14.5, relaxation 1.5, no self-link and drive −4.185.

Let \(\eta(t)\) be a zero-total-mass perturbation of the complete active and refractory probability law, and \(z(t)\) the boundary perturbation. Define

\[
 a_* =\frac v{2D}=8,\qquad
 \mathcal X=L^1((0,\infty),e^{a_*y}\,dy)\oplus L^1(0,\tau),
\]

with the sum norm, and let \(\mathcal X_0\) denote its zero-mass subspace. The complete **linearized** system satisfies

\[
 \|\eta(t)\|_{\mathcal X}+|z(t)|
 \leq C e^{-.05t}
   \bigl(\|\eta(0)\|_{\mathcal X}+|z(0)|\bigr),\qquad t\geq0, \tag{1}
\]

for a finite branch-dependent constant \(C\). The proof below gives a constructive expression for a sufficient constant in terms of finite explicitly defined integrals. It does not report a numerically optimized transient-amplification constant.

The additional ingredients, beyond the boundary certificate, are a weighted regenerative semigroup bound and an exact change of tangent coordinates that removes the apparent reset \(\delta'_g\) forcing. Equation (1) does not establish nonlinear local stability, unweighted uniform decay for arbitrary far-tail perturbations, stability for arbitrary inter-neuron links, or a stationary law for the finite permanent-escape implementation.

## 2. The fixed-boundary complete regenerative process

Fix \(b\), \(g=a-b>0\). During the active phase the relative position obeys

\[
 dY=-v\,dt+\sqrt{2D}\,dW,
\]

until it hits zero. It then spends exactly \(\tau\) in a refractory phase whose remaining time decreases at unit speed, and releases at \(g\). Regeneration occurs at each release. Let \(T_y\) be the active hitting time from \(y>0\). A complete cycle from release has duration \(T_g+\tau\).

The expected occupation density of its active part is

\[
 G_g(y)=\begin{cases}
 (1-e^{-vy/D})/v,&0<y\leq g,\\
 (e^{vg/D}-1)e^{-vy/D}/v,&y>g.
 \end{cases}
\]

The normalized invariant law is

\[
 \pi_b=(jG_g(y),j),\qquad j=(\tau+g/v)^{-1}. \tag{2}
\]

Here the second entry is the constant density in remaining age \(0<\xi<\tau\). Its total mass is one. Its weighted norm is finite and explicit:

\[
 P_*:=\|\pi_b\|_{\mathcal X}
 =j\left[\frac{e^{a_*g}-1}{\beta_*}+\tau\right],
 \qquad\beta_*:=va_*-Da_*^2=2. \tag{3}
\]

Let \(T(t)\) be the complete fixed-boundary transition semigroup. It acts on signed densities in \(\mathcal X\) and preserves total mass. The weighted heat estimate below, together with the release decomposition, bounds it on finite time intervals. Strong continuity follows from strong continuity of the killed heat semigroup and age translation, since the \(L^1\) mass released or absorbed in an interval shrinking to zero also tends to zero. This gives the usual strongly continuous realization on \(\mathcal X\); the point-start kernels used in the proof may also be viewed as finite measures.

## 3. Renewal density has an exponential remainder

Let \(k(t)\) be the density of a full cycle time and \(u(t)=\sum_{n\geq1}k^{*n}(t)\) the release renewal density. Since \(\tau>0\), only finitely many terms can contribute at each fixed time. Its Laplace transform for \(\Re s>0\) is

\[
 U(s)=\frac{K(s)}{1-K(s)},\qquad
 K(s)=e^{-\tau s-g\kappa_s},\quad
 \kappa_s=\frac{\sqrt{v^2+4Ds}-v}{2D}. \tag{4}
\]

By the explicit pole proof in the preceding note, \(1-K(s)\) has no nonzero root with \(\Re s>-2\), throughout the canonical boundary corridor. Its zero at the origin is simple, and the residue of \(U\) there is \(j\).

Fix any \(0<\beta<2\), for example \(\beta=1\). On \(\Re s=-\beta\), the denominator never vanishes. On every finite-width vertical strip with left endpoint greater than −2,

\[
 |K(x+i\omega)|\leq C_1 e^{-c_1\sqrt{|\omega|}}
 \quad\text{for sufficiently large }|\omega|,
\]

with positive constants depending on the fixed strip and gap. This follows directly from

\[
 \Re\sqrt{v^2+4D(x+i\omega)}
 =\sqrt{\bigl(|v^2+4D(x+i\omega)|+v^2+4Dx\bigr)/2}
\]

and \(|v^2+4D(x+i\omega)|\geq4D|\omega|\). For large frequency \(|K|\leq1/2\), so \(|U|\leq2|K|\). On the remaining compact segment continuity and the nonzero denominator give a finite bound. Hence

\[
 C_\beta:=\frac1{2\pi}\int_{-\infty}^{\infty}|U(-\beta+i\omega)|\,d\omega<\infty. \tag{5}
\]

Move the absolutely convergent Bromwich contour from \(\Re s=c>0\) to \(\Re s=-\beta\). The displayed high-frequency estimate is uniform over the intervening strip, so both horizontal segments tend to zero. The only crossed pole is the origin, of residue \(j\). Therefore

\[
 u(t)-j=\frac{e^{-\beta t}}{2\pi}
 \int_{-\infty}^{\infty}e^{i\omega t}U(-\beta+i\omega)\,d\omega,
 \qquad |u(t)-j|\leq C_\beta e^{-\beta t}. \tag{6}
\]

This contour argument concerns the ordinary renewal density, not the boundary susceptibility. It is the internal decay input missing from a boundary-only small-gain argument.

There is also a finite exact series for numerical checking at any fixed time. First-passage times add in the starting distance, so

\[
 u(t)=\sum_{1\leq n<t/\tau}
 \frac{ng}{\sqrt{4\pi D(t-n\tau)^3}}
 \exp\!\left[-\frac{(ng-v(t-n\tau))^2}{4D(t-n\tau)}\right].
\]

An endpoint term with \(t=n\tau\) is interpreted as zero. This follows from the transform \(K(s)^n=e^{-n\tau s-ng\kappa_s}\), so it is a full-renewal formula rather than a first-cycle approximation.

## 4. Weighted convergence of the complete fixed-boundary law

Use weight \(e^{a_*y}\) in the active phase and weight one in the refractory phase. For an active start \(y\), positivity and the unconstrained Gaussian exponential moment give

\[
 \mathbb E_y[e^{a_*Y_t};T_y>t]
 \leq e^{a_*y}e^{-\beta_*t},\qquad\beta_*=2. \tag{7}
\]

Let \(\Psi_t^x\) be the subprobability law before the first release, starting from phase-state \(x\). The refractory contribution can occur only if \(T_y\in[(t-\tau)_+,t]\). Its mass is bounded by \(e^{a_*y}e^{\beta_*\tau}e^{-\beta_*t}\), with the same inequality valid when \(t<\tau\). An initial refractory state with remaining time at most \(\tau\) satisfies that bound as well. Thus, with \(W(x)=e^{a_*y}\) for an active point and \(W(x)=1\) for a refractory point,

\[
 \|\Psi_t^x\|_W\leq C_0 W(x)e^{-2t},\qquad C_0=1+e^{2\tau}. \tag{8}
\]

For a fresh reset at \(g\), abbreviate \(\Psi_t=\Psi_t^g\), and set \(C_g=C_0e^{a_*g}\). The renewal representation and occupation formula give

\[
 P_t(g)=\Psi_t+\int_0^t u(s)\Psi_{t-s}\,ds,
 \qquad\pi_b=j\int_0^\infty\Psi_s\,ds.
\]

Subtract them and use (6) and (8). All integrals converge in weighted measure norm. One obtains

\[
 \|P_t(g)-\pi_b\|_W\leq K_g e^{-\beta t},\quad
 K_g=C_g\left(1+\frac j2+\frac{C_\beta}{2-\beta}\right). \tag{9}
\]

For a general phase-state \(x\), let \(F_x\) be the distribution of its first release time \(A_x\). Its exponential moment satisfies

\[
 \mathbb E_x e^{\beta A_x}\leq e^{\beta\tau}W(x). \tag{10}
\]

For an active start this follows from
\(\mathbb E_y e^{\beta T_y}=e^{r_\beta y}\), where
\(r_\beta=(v-\sqrt{v^2-4D\beta})/(2D)<a_*\); for a refractory start it is immediate. Also
\(\mathbb P_x(A_x>t)\leq e^{2\tau}W(x)e^{-2t}\).

The first-release decomposition yields

\[
 P_t(x)-\pi_b=
 \Psi_t^x-\pi_b\,\mathbb P_x(A_x>t)
 +\int_{[0,t]}\bigl(P_{t-s}(g)-\pi_b\bigr)F_x(ds).
\]

Combining (8)–(10) gives

\[
 \|P_t(x)-\pi_b\|_W\leq M_\beta W(x)e^{-\beta t},\quad
 M_\beta=C_0+P_*e^{2\tau}+K_ge^{\beta\tau}. \tag{11}
\]

For any zero-mass signed density \(w\in\mathcal X_0\), integrate \(P_t(x)-\pi_b\) against \(w\). The invariant-law term vanishes by zero total mass. Consequently

\[
 \|T(t)w\|_{\mathcal X}\leq M_\beta e^{-\beta t}\|w\|_{\mathcal X},
 \qquad 0<\beta<2. \tag{12}
\]

This is a genuine operator-norm bound for the complete active-plus-age law. It uses an exponential weight on the active tail. Removing that weight invalidates the stated uniform rate for arbitrary far-away active initial states.

## 5. A tangent coordinate change removes the reset distribution derivative

Let \(A_b\) be the fixed-boundary generator of the complete regenerative law and let \(C\rho=\partial_y\rho\) on the active component, zero on age. The moving-coordinate law has formal form

\[
 \dot P=A_bP+\dot b\,CP.
\]

Its stationary family satisfies \(A_b\pi_b=0\). Differentiating this identity in distributions gives
\(A_b\partial_b\pi_b+(\partial_bA_b)\pi_b=0\); the latter term contains the reset \(j\delta'_g\). Linearizing at a stationary point gives

\[
 \dot\eta=A_b\eta+z(\partial_bA_b)\pi_b+\dot z\,C\pi_b.
\]

Define \(w=\eta-z\partial_b\pi_b\). Then exactly

\[
 \dot w=A_bw+S_b\dot z,
 \qquad S_b=C\pi_b-\partial_b\pi_b. \tag{13}
\]

Both \(\partial_b\pi_b\) and \(S_b\) belong to \(\mathcal X_0\). Although the derivative of the reset source is a distribution, the derivative of the stationary density is an ordinary weighted-integrable function. Since \(\partial_bj=j^2/v\),

\[
 \partial_b\pi_b=\bigl((j^2/v)G_g-j\partial_gG_g,\ j^2/v\bigr).
\]

The elementary identity

\[
 \partial_yG_g+\partial_gG_g=D^{-1}e^{-vy/D}
\]

holds away from \(y=g\), hence almost everywhere. The density itself is continuous there, so this identity has no omitted Dirac mass. It follows that

\[
 S_b=\frac jv(\chi-\pi_b),\qquad
 \chi=( (v/D)e^{-vy/D},\ 0). \tag{14}
\]

The law \(\chi\) is an active exponential probability density, with \(\|\chi\|_{\mathcal X}=2\). Thus \(\|S_b\|\leq(j/v)(2+P_*)<\infty\). The transformed linear dynamics have a bounded input vector. This is stronger than simply writing an unresolved \(\delta'_g\) control term.

A sufficient explicit bound on the stationary derivative is
\(\|\partial_b\pi_b\|\leq(j/v)P_*+2j e^{a_*g}/v\), obtained by integrating
\(\partial_gG_g=D^{-1}e^{-v(y-g)/D}\mathbf1_{y>g}\).

## 6. The controller and the known characteristic are the same system

Let \(f_C,f_R\) denote the active-plus-age observation fields at the equilibrium, \(m_C^*(b),m_R^*(b)\) their stationary means, and

\[
 c=\alpha\,\mathrm{span}\,u(1-u),\qquad
 \ell w=c[-g_C\langle f_C,w\rangle+g_R\langle f_R,w\rangle],
\]

\[
 \lambda=c[-g_C(m_C^*)'+g_R(m_R^*)']-\alpha.
\]

The functional \(\ell\) is bounded on \(\mathcal X\): Call grows at most linearly in the active coordinate, Risk is bounded, and both age fields are bounded. The exact transformed controller linearization, including an additive forcing \(f\), is

\[
 \dot z=\lambda z+\ell w+f,\qquad
 \dot w=A_bw+S_b\dot z. \tag{15}
\]

With \(R(s)=(s-A_b)^{-1}\) on \(\mathcal X_0\), write \(K_\ell(s)=\ell R(s)S_b\). Its scalar characteristic is

\[
 F(s)=s-\lambda-sK_\ell(s). \tag{16}
\]

For a boundary amplitude \(z e^{st}\), equation (13) gives
\(\eta=z\partial_b\pi_b+sR(s)S_bz\). Therefore each complete observation susceptibility satisfies

\[
 M_f(s)=(m_f^*)'(b)+s\langle f,R(s)S_b\rangle. \tag{17}
\]

This includes the direct derivative of the observation fields in \((m_f^*)'\). Substitution into (16) gives precisely the certified \(F(s)=(s+\alpha)(1-B(s))\). It introduces neither a new controller nor a two-moment closure.

An independent check uses the event flux. For an initial active density \(\chi\), its first-hit transform is \(v/(v+D\kappa_s)\), so its total firing transform is that value divided by \(1-K(s)\). Applying (14) and (17) to event flux gives

\[
 \frac{j^2}v+rac{sj}v
 \left[\frac{v}{(v+D\kappa_s)(1-K(s))}-\frac js\right]
 =\frac{j\kappa_s}{1-K(s)},
\]

exactly the independently derived flow response.

[qualify_full_law_tangent.py](qualify_full_law_tangent.py) additionally constructs the complete Call/Risk resolvent from the initial exponential law \(\chi\), using explicit integrals of the killed backward resolvents. It then applies (17) and compares with the original susceptibility implementation at 16 complex frequencies, including the left-shifted line and the field resonance. All 48 complex components agreed with maximum discrepancy below \(2.43\times10^{-104}\) at 110-digit working precision. Zero-mass and pointwise tangent identities were independently checked, together with 12 finite inverse-Gaussian renewal sums. The complete values and source hashes are in [FULL_LAW_TANGENT_QUALIFICATION.json](FULL_LAW_TANGENT_QUALIFICATION.json). These checks test the algebra independently; they do not replace the semigroup or contour arguments above.

## 7. Complete linearized state estimate

Take \(\epsilon=.05\), \(q=.8\), and \(\beta=1\). By the shifted certificate,

\[
 H(s)=F(s)^{-1},\quad
 \|H\|_{H^\infty(\Re s> -\epsilon)}
 \leq[(\alpha-\epsilon)(1-q)]^{-1},
 \quad\|sH\|_{H^\infty}\leq(1-q)^{-1}. \tag{18}
\]

The last inequality uses \(|s|\leq|s+\alpha|\) on this half-plane. The causal impulse response \(h\) also satisfies, by Plancherel and the pointwise bound \(|H(-\epsilon+i\omega)|\leq[(1-q)|\alpha-\epsilon+i\omega|]^{-1}\),

\[
 \|e^{\epsilon t}h\|_2\leq h_*:=
 \frac1{(1-q)\sqrt{2(\alpha-\epsilon)}}. \tag{19}
\]

These causal multiplier bounds follow by the exponential change of variables and the analytic half-plane transfer identity. Finite-time Volterra uniqueness for (15), or its bounded-coupling semigroup construction, identifies the resulting causal response with the actual linearized solution; no stability assumption is being inserted through the choice of solution.

Let \(w_0=w(0),z_0=z(0)\), and \(g_0(t)=\ell T(t)w_0+f(t)\). Equation (12) gives

\[
 \|e^{\epsilon t}g_0\|_2\leq
 \frac{\|\ell\|M_\beta\|w_0\|}{\sqrt{2(\beta-\epsilon)}}
 +\|e^{\epsilon t}f\|_2=:G_*.
\]

Laplace transforming (15) gives

\[
 Z=H[(1-K_\ell)z_0+\widehat g_0],\qquad
 \widehat{\dot z}=\lambda H z_0+sH\widehat g_0. \tag{20}
\]

The second identity uses \(s(1-K_\ell)H-1=\lambda H\); it explicitly handles the initial boundary value without incorrectly treating a Dirac impulse as an \(L^2\) forcing. Hence

\[
 Y_*:=\|e^{\epsilon t}\dot z\|_2
 \leq |\lambda|h_*|z_0|+(1-q)^{-1}G_*.
\]

The mild form of (13), followed by Cauchy–Schwarz, now gives the pointwise bound

\[
 \sup_{t\geq0}e^{\epsilon t}\|w(t)\|
 \leq M_\beta\|w_0\|
 +\frac{M_\beta\|S_b\|}{\sqrt{2(\beta-\epsilon)}}Y_*=:W_* . \tag{21}
\]

Since \(\lambda=\alpha(B(0)-1)<-\alpha(1-q)=-.3< -\epsilon\), solve the scalar equation in (15) with its stable coefficient \(\lambda\). Young/Cauchy–Schwarz estimates yield

\[
 \sup_{t\geq0}e^{\epsilon t}|z(t)|
 \leq |z_0|+\frac{\|\ell\|W_*}{-\lambda-\epsilon}
 +\frac{\|e^{\epsilon t}f\|_2}{\sqrt{2(-\lambda-\epsilon)}}. \tag{22}
\]

For \(f=0\), every quantity on the right of (21)–(22) is bounded by a fixed constant times \(\|w_0\|+|z_0|\). Returning through
\(\eta=w+z\partial_b\pi_b\), with
\(\|w_0\|\leq\|\eta_0\|+|z_0|\|\partial_b\pi_b\|\), proves (1).

## 8. Limits of this closure

The proof establishes exponentially stable **linearized full-law dynamics** for two specific stationary scalar-neuron branches in the indicated weighted space. It does not use a finite observation vector as a closed state. It explicitly keeps the active distribution, complete refractory state and their reset coupling.

The nonlinear equation still contains the state-dependent reset operator and the bilinear transport term \(\dot b\,Cw\). A nonlinear stability theorem must control those terms in an appropriate state topology; the bounded linear vector in (14) does not automatically bound their nonlinear remainders. Likewise, a shifted Dirac initialization is not a small perturbation in weighted total variation merely because its location changes slightly. Those questions remain distinct from the finite-horizon parameter differentiability established elsewhere. This theorem should not be relabeled a nonlinear bistability proof or a general network stability theorem.
