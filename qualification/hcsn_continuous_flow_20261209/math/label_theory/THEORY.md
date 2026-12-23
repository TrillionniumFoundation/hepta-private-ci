# Direct task labels for a stationary HX output cell

**Scope.** A task label can supervise a final scalar output, a bank of independent scalar outputs, or a new simplex-constrained bank. The features and observation states must be fixed during the update. The scalar result turns a prescribed interval for the *actual feedback root* into affine inequalities. Integrating the violations gives a jointly convex loss with an explicit local gradient. Neither construction tells a hidden neuron which state it ought to produce. A fixed observation can also make performance indistinguishable from a linear classifier, and joint optimization can force a misleading gain pattern.

The financial cell and derivative assumptions come from [the frozen cost construction](../hcsn_cost_feedback_and_direct_edit.md) and [the existing gain bounds](../hx_direct_gain_edit/THEORY.md). The general convex-duality framework is that of [Blondel, Martins and Niculae, JMLR 21(35), 2020](https://jmlr.org/papers/v21/19-021.html). The particular equilibrium loss, the moving gain parameters, the interval treatment and the counterexamples below are derivations for this controller. They are separate from the financial pricing equations.

## 1. A monotone residual even when the controller changes slope

Use a row \(h\) including an intercept, \(a=h^\top w\), and observation \(x\) held in the original log coordinate. Retain the stationary generator, reset, delay and financial parameters. Let \(\Delta=K_h-K_l>0\), \(K(v)=K_l+\Delta v\), \(\ell(v)=\log(v/(1-v))\) and \(\sigma=\ell^{-1}\). The two columns at a trial normalized cost \(v\) are

\[
B(v,x)=(\alpha_E U(K(v),x),-\alpha_N N(K(v),x)),\qquad
\alpha_E=\frac{4 q_{\max}}{\Delta N_{\max}},\quad
\alpha_N=\frac{4 q_{\max}}{\Delta M_N}.
\]

The physical gains are \(g_j=\alpha_j u_j\). Optimize normalized gains \(u\) in the closed triangle

\[
u_E,u_N\ge\epsilon,\qquad u_E+u_N\le1-\epsilon.
\]

In the registered baseline, \(\epsilon=1/16\), \(q_{\max}=3/4\), \(q=q_{\max}(1-\epsilon)=45/64\). The nominal cost window corresponds to log thresholds \([-0.016,-0.004]\) with bounds evaluated on a padded branch \([-0.018,-0.002]\). Active observations are in \([0.03,0.13]\). With \(Q=E''+\gamma E'>0\), \(\rho>0\), and \(b=b_0 e^c\), the required identities are

\[
U_K=-N,\quad 0<N\le N_{\max},\quad
-M_N\le N_K=-\frac{\gamma^2 N}{\rho^2Q}<0,\quad
c_K=-\frac{\gamma}{\rho Q}<0.
\]

Here \(N\) is a discounted event count. The controller uses that sign convention consistently. In particular \(B'_E<0\) and \(B'_N>0\), where primes on \(B\) are in \(v\). Both component magnitudes of \(B'\) are bounded by \(4q_{\max}\).

Suppress the fixed \(x\). Define

\[
T(v)=\sigma(a+u^\top B(v)),\qquad S(t)=a+u^\top B(t)-\ell(t).
\]

Since \(|u^\top B'|\le4q\), \(T\) maps \([0,1]\) into \((0,1)\) and is a contraction of constant at most \(q<1\). The unique fixed point \(r\) satisfies \(S(r)=0\). More directly,

\[
S'(t)\le4q-\frac1{t(1-t)}\le-4(1-q)<0,
\qquad S(0^+)=+\infty,\quad S(1^-)=-\infty.
\]

Thus the residual is strictly decreasing without requiring the two feedback channels to have the same sign of slope. In particular

\[
\boxed{r\ge t\ \Longleftrightarrow\ S(t)\ge0,\qquad
r\le t\ \Longleftrightarrow\ S(t)\le0.}
\]

Strict comparisons and equality also agree. The more general sufficient assumption for this sign test is strict increase of \(\ell-u^\top B\) with the indicated limits. Contraction supplies a computable stability bound too.

For \(d=|T(t)-t|\), subtract \(T(r)=r\) and apply the triangle inequality twice to obtain

\[
\frac{d}{1+q}\le |r-t|\le\frac{d}{1-q}.
\]

For a computed residual of size \(\delta\) and forward evaluation discrepancy at most \(e\), the root error is at most \((\delta+e)/(1-q)\). The latter must include financial inversion and parameter materialization if they are approximate. A sign comparison in floating point is certified only when the score error is smaller than the absolute score. The proofs concern the real-valued model.

**Readout direction matters.** Higher \(r\) means higher cost and a *lower* physical boundary, lower \(N\), and a larger \(x-c\) at the same \(x\). A class encoded by greater intervention pressure should use \(1-r\), or equivalently reverse inequalities. For a desired physical boundary interval first convert through \(c=\log(b/b_0)\) and \(v=(K(c)-K_l)/\Delta\), then reverse interval endpoints. The normalized cost is a modeled probability only after declaring a label link.

## 2. Task cuts, ordinal labels and ranking

For an observed interval \([L_i,R_i]\subseteq[0,1]\), compute the columns at its endpoints once. Membership of the actual root is equivalent to two linear inequalities in the unknown vector \((w,u)\),

\[
h_i^\top w+u^\top B_i(L_i)\ge\ell(L_i),\qquad
h_i^\top w+u^\top B_i(R_i)\le\ell(R_i).
\]

Omit the first when \(L_i=0\) and the second when \(R_i=1\). A singleton at 0 or 1 cannot be attained by a finite logit. For any chosen ordinal bins the same construction works. Ordered cuts must be supplied independently of the learned parameters. If cuts themselves move, the columns \(B_i(t)\) move too.

For an independent one-versus-rest bank, a positive head may require \(r\ge t_+\), a negative head \(r\le t_-\), with \(0<t_-<t_+<1\). Use sign \(s=+1\) or \(-1\) and the corresponding cut \(t_s\). For instance minimize a convex quadratic penalty plus \(C\sum_i \xi_i\) subject to

\[
s_i S_i(t_{s_i})\ge m-\xi_i,\qquad \xi_i\ge0,\qquad u\ \text{in the triangle}.
\]

For fixed residual margin \(m\ge0\) this is a convex quadratic program. Equivalently one may maximize the common \(m\) with a bounded parameter norm and a slack cost. A residual margin is in logit units. The guaranteed root gap at zero slack and separated cuts is at least \(t_+-t_-\). With a single cut and \(m>0\) the lower bound on distance from that cut follows from Section 1 using \(|\sigma(\ell(t)+s m)-t|\). Plain hinge values do not define calibrated probabilities.

The following distinctions affect which algorithms and ablations are valid.

* **Unique crossing.** If one score is positive and all competing scores are nonpositive at a common cut, that head wins by true root. A score tie within one side does not decide the order.
* **Common response.** For the same \(x\), same cell and same \(u\) across heads, \(r_j=(\ell-u^\top B)^{-1}(a_j)\). For every common cut the order of \(S_j(t)\), \(a_j\) and \(r_j\) agrees, including ties. The physical boundary order reverses. The same reduction holds whenever the entire scalar response function is common. Merely sharing gains with different observations does not ensure it.
* **Linear control.** At globally fixed \(x\) even heterogeneous gains contribute just a head-specific intercept at a single cut. A linear classifier with free intercept can produce exactly the same cut scores. With common response, top-1 root classification is also linear in the frozen features. Feedback may still change confidence, the fitted objective and intermediate messages. At varying exogenous \(x_i\), a single cut augments the linear design by two frozen columns. Both cases require matched controls.
* **Heterogeneous response.** With class-specific gains or states, compute true roots when the cut test is ambiguous. For cheap screening, each head gives an interval from the two residual bounds in Section 1, directed above or below \(t\) by the sign. A lower bound exceeding every competing upper bound certifies the winner. Bisection on \(S\) refines only ambiguous intervals. Exact ties need a declared decision rule.

### Two counterexamples inside the same HX branch

Let \(x=0.08\). At \(t=0.5\), choose \(r_1=0.600,\ r_2=0.601\), \(u_1=(0.75,0.125)\), \(u_2=(0.125,0.125)\) and \(a_j=\ell(r_j)-u_j^\top B(r_j)\). These choices force the roots. In this branch \(\gamma<3\), \(N_{\max}<5\), and \(N\ge e^{-\gamma(x+0.018)}>0.70\). Thus \(-B'_E\ge3(0.70)/5=0.42\). On the small interval between the roots \(\ell'\le4.2\), \(|u_2^\top B'|\le0.75\). Consequently

\[
\begin{aligned}
S_1(t)-S_2(t)
&=\ell(r_1)-\ell(r_2)+(u_1-u_2)^\top[B(t)-B(r_1)]
+u_2^\top[B(r_2)-B(r_1)]\\
&\ge -0.0042+0.625(0.42)(0.1)-0.00075=0.0213>0.
\end{aligned}
\]

Both scores are positive. The existing binary64 solver reproduces \(0.498769>0.424557\) for the scores and \(0.600<0.601\) for the roots, with physical boundaries \(66.68764>66.68684\).

There is a stronger obstruction. The set of parameters satisfying a single pairwise ordering \(r_A\ge r_B\) can itself be nonconvex. Take \(u_0=(0.25,0.25)\), \(d=(0.125,0)\). Construct two parameter points indexed by \(t=0.2,0.8\). At each point set \(u_B=u_0\), \(a_B=\ell(t)-u_0^\top B(t)\). Set \(u_A=u_0+d\) at the first and \(u_A=u_0-d\) at the second. In both cases \(a_A=\ell(t)-u_A^\top B(t)+0.01\), giving \(r_A>t=r_B\). At the parameter midpoint the gains agree, yet

\[
\bar a_A-\bar a_B=0.01-\tfrac12 d^\top[B(0.2)-B(0.8)]
\le0.01-0.0625(0.42)(0.6)<0.
\]

The actual root differences at the two original points and the midpoint are \(+0.00149334,+0.00156135,-0.00867907\). The convex separated-cut method is therefore sufficient for a strict top-1 decision when its constraints are met. It does not describe the full pairwise feasible set.

## 3. A jointly convex Fenchel–Young loss with feedback

Define negative binary entropy \(H(v)=v\log v+(1-v)\log(1-v)\), using \(0\log0=0\). Put

\[
\Psi(v)=\int_0^v B(t)\,dt,\qquad
\phi_u(v)=H(v)-u^\top\Psi(v),\qquad P(v)=\phi_u(v)-av.
\]

Extend \(\phi_u\) by \(+\infty\) outside \([0,1]\). On the open interval,

\[
P'=-S,\quad
(1-q)H''(v)\le\phi_u''(v)=\frac1{v(1-v)}-u^\top B'(v)\le(1+q)H''(v).
\]

Indeed \(H''\ge4\) and \(|u^\top B'|\le4q\). In particular the curvature is at least \(4(1-q)>0\). The actual root \(r\) is the unique interior minimizer of \(P\). For any target \(y\in[0,1]\) define

\[
\begin{aligned}
\mathcal L_y
&=P(y)-P(r)=\phi_u(y)+\phi_u^*(a)-ay\\
&=D_{\phi_u}(y,r)
=\sup_{v\in[0,1]}\left\{H(y)-H(v)+a(v-y)+u^\top[\Psi(v)-\Psi(y)]\right\}.
\end{aligned}
\]

The last equality proves joint convexity in \(w,u\) because each candidate is affine in these variables. It is important here that \(\Psi\) is independent of the edited parameters. Parameterizing the gain triangle through arbitrary raw logits does not preserve this proof. The Bregman term is \(D_\phi(y,r)=\phi(y)-\phi(r)-\phi'(r)(y-r)\). Applying the same identity to the two nonnegative curvature differences, with endpoint limits, gives

\[
(1-q)\,\mathrm{KL}(\mathrm{Ber}(y)\Vert\mathrm{Ber}(r))
\le\mathcal L_y\le
(1+q)\,\mathrm{KL}(\mathrm{Ber}(y)\Vert\mathrm{Ber}(r)).
\]

This is a bound. With active feedback the loss need not equal the log loss. No logit of a binary label is taken. The local gradient follows by differentiation at \(P'(r)=0\). Writing \(z=(h,B(r))\) as a stacked column, implicit differentiation gives

\[
\boxed{\nabla_{w,u}\mathcal L_y=
\begin{pmatrix}h(r-y)\\\Psi(r)-\Psi(y)\end{pmatrix},\quad
\nabla r=\frac{z}{\phi_u''(r)},\quad
\nabla^2\mathcal L_y=\frac{zz^\top}{\phi_u''(r)}.}
\]

The first derivative requires the forward root and primitive differences. It has no adjoint through the root iterations. This property does not remove the need to update parameters iteratively. A cheaper special case with fixed gains needs no primitive to evaluate the gradient in \(w\).

## 4. Integrating cut violations gives interval supervision

For any interval \([L,R]\), use

\[
\mathcal L_{[L,R]}
=\int_0^L[-S(t)]_+\,dt+\int_R^1[S(t)]_+\,dt.
\]

The logarithms are integrable at the endpoints. Each integrand is a positive part of an affine function in the controller parameters, proving joint convexity. Since \(S\) decreases through zero at \(r\), only the segment between \(r\) and \(y^\dagger=\operatorname{clip}(r,L,R)\) can contribute. Integrating \(P'=-S\) proves

\[
\boxed{\mathcal L_{[L,R]}=P(y^\dagger)-P(r)=D_{\phi_u}(y^\dagger,r).}
\]

When \(L=R\) this is precisely the point loss. Otherwise the loss is zero throughout the allowed interval. Outside it, use the gradient and Hessian from Section 3 with the nearer endpoint. Inside it the gradient vanishes. At a junction the gradient is continuous and zero. The Hessian generally jumps. This covers a binary *task* that specifies acceptable response ranges without an exact internal state target.

For class 0 specify \([0,l]\), for class 1 specify \([h_+,1]\), with \(0\le l<h_+\le1\). Let \(p\) be the true conditional probability of class 1. For fixed gains the population derivative in the free logit \(a\) is

\[
(1-p)[r-l]_+-p[h_+-r]_+ .
\]

For \(0<p<1\) it is negative below \(l\), positive above \(h_+\), and strictly increasing through zero at \(r=l+(h_+-l)p\). This is the unique attainable optimum for an unrestricted conditional logit. Thus \(p=\operatorname{clip}((r-l)/(h_+-l),0,1)\) at the optimum, with the same decoding for deterministic classes wherever their optimal intervals are attainable. A degenerate endpoint interval may require a limiting infinite logit. The Bayes cut for equal misclassification costs is \((l+h_+)/2\). Ordinal interval constraints alone do not identify an entire class distribution from one scalar.

## 5. Calibration and what a learned gain means

### 5.1 Conditional calibration requires a realizable link

For the point loss and fixed \(u\), let \(p=\mathbb E[Y\mid h,x]\) for a target in \([0,1]\). Subtracting the conditional risk at the ideal prediction yields

\[
\mathbb E[\mathcal L_Y\mid h,x]
=D_{\phi_u}(p,r)+
\mathbb E[\phi_u(Y)\mid h,x]-\phi_u(p).
\]

The last terms are independent of \(a\). Therefore the loss elicits the conditional mean and is strictly proper for a binary task when predictions are reported as \(r\). For any \(0<p<1\), the needed logit is \(a_p=\ell(p)-u^\top B(p,x)\). Endpoint optima are approached as limits. Shared features must be rich enough to realize this function simultaneously across observations. With fixed gains, the excess conditional risk is at least \(2(1-q)(r-p)^2\) by strong convexity. A wrong decision across the \(1/2\) cut therefore costs at least \((1-q)(2p-1)^2/2\) in excess risk. If training with class weights \(w_1,w_0>0\), the optimum instead targets \(w_1p/(w_1p+w_0(1-p))\). Undo the weighting before interpreting the result as the original conditional probability.

A finite sample fit, restricted features, label smoothing, penalties and nonzero stopping error can all change the prediction. For an explicit population example, take \(x=0.08\), \(u=(0.25,0.25)\), \(p=0.8\), a single intercept and penalty \(0.25a^2/2\). The derivative is \(r-p+0.25a\), strictly increasing in \(a\). Its value at the ideal unpenalized logit is \(0.443126\). The unique penalized optimum gives \(r=0.60788625\). This is a counterexample to unconditional calibration even with an intercept that can represent the correct probability perfectly.

### 5.2 Joint training can select a gain vertex for every dataset

Allowing \(u\) to move also changes the conditional risk at the correct probability. For Bernoulli labels the second term in Section 5.1 is the gap of the chord joining the two endpoints of \(\phi_u\) above \(\phi_u(p)\). Its derivative in \(u\) is

\[
C(p)=\Psi(p)-(1-p)\Psi(0)-p\Psi(1).
\]

Since \(\Psi_E''=B'_E<0\) and \(\Psi_N''=B'_N>0\), \(C_E(p)>0\) and \(C_N(p)<0\) for all \(0<p<1\). If the scores can realize every conditional optimum for every \(u\), the joint minimizer for any positive mass of nondeterministic observations picks \(u^\dagger=(\epsilon,1-2\epsilon)\). Predictions can still be calibrated. The selected gains are explained by the loss geometry, independently of the data-generating mechanism. The analogous population result holds for Section 4 with the chord on \([l,h_+]\) and the optimal \(r=l+(h_+-l)p\).

**A finite-sample result needs even fewer assumptions.** For binary endpoint labels suppose \(x\) is constant across examples in a head, its intercept is free and unpenalized, and there is no gain penalty. Slope regularization is allowed. Reparameterize the free intercept so that

\[
\widetilde a=a+u^\top \bar B,\qquad \bar B=\Psi(1)-\Psi(0).
\]

Keeping \(\widetilde a\) fixed, the gain gradient for a single sample becomes

\[
\Psi(r)-\Psi(y)-(r-y)\bar B=C(r),\qquad y\in\{0,1\}.
\]

The sign is strictly positive in the E coordinate and strictly negative in the N coordinate at every finite logit, regardless of the label. Moving toward \(u^\dagger\) decreases \(u_E\) or increases \(u_N\), or both. The segment remains feasible and its directional derivative is strictly negative at every nonvertex point toward \(u^\dagger\). Hence **every finite minimizer has \(u_E=1/16,\ u_N=7/8\)**. This also holds when the two samplewise chord columns can be absorbed by unpenalized features. With constant \(x\) and freely shifted class biases the argument applies to every head of a one-hot bank, including Section 6. A finite optimum need not exist on separable data.

Bias or gain penalties, varying observations with unabsorbable chord columns, or smaller intervals may break this finite-sample argument. For two interior endpoints, the chord residual has the indicated signs only between them. An example with its root outside the chord can reverse the signs. Therefore the vertex claim cannot be transferred to an arbitrary encoded QP, regularized experiment or soft-label task. A vertex by itself gives no evidence for mechanistic recovery or training speed.

### 5.3 Parameter identifiability and a stronger impossibility result

With point labels and observed roots \(r_i\), write \(Z_i=(h_i^\top,B_i(r_i)^\top)\) and let \(Z\) stack those rows. The local Hessian of the empirical loss, before penalties, is \(Z^\top D Z\) with \(D\) positive diagonal for positive example weights. If \(Z\) has full column rank, any finite minimizer is unique by positive curvature there and convexity. More generally it suffices to have strictly positive curvature in every feasible nonzero direction from the minimizer. If \(Z d=0\), every admissible \(\theta+td\) retains all these roots *exactly*, since their residual equations are affine at the fixed \(r_i\) and their roots unique. The FY objective is affine on that segment and is constant along two-sided feasible segments through a minimizer. An active constraint may pin down an otherwise invisible direction. Ridge can impose uniqueness without identifying a physical gain. Labels alone do not give oracle root observations. This rank test concerns finite-sample parameter-to-prediction identifiability.

There is a limit on repairing gain selection with a different smooth jointly convex loss. Fix a single \(x\), allow a scalar logit \(a\) and an open set of gains, and suppose \(L_0,L_1\) are each \(C^2\) convex functions of \((a,u)\). Require **every** pair \((a,u)\) giving \(r=p\) to jointly minimize \((1-p)L_0+pL_1\) for every \(p\in(0,1)\). This is stronger than properness with fixed gains. When \(B'(p)\ne0\) at every such \(p\), the only possibilities on a connected open gain domain are constant sample losses.

To prove this, parameterize each response surface by \(F(p,u)=(\ell(p)-u^\top B(p),u)\). Its conditional optimum value \(R(p)\) is independent of \(u\). Differentiating at fixed \(u\), stationarity of the mixture gives \(R'(p)=L_1(F)-L_0(F)\). Thus both \(L_j(F)\) depend only on \(p\). For any tangent \(T=\partial_{u_k}F\), the path in \(u_k\) is affine and \(L_j(F)\) is constant, so \(T^\top\nabla^2 L_j\,T=0\). Positive semidefiniteness implies \(\nabla^2 L_j\,T=0\). Now take the mixed \(p,u_k\) derivative of \(L_j(F)\). The Hessian term vanishes, leaving \(-(\partial_a L_j) B'_k(p)=0\). At least one component is nonzero, hence \(\partial_a L_j=0\) everywhere. Constancy in \(u\) along the response surface then forces all gain derivatives to vanish. This rules out strict elicitation under the stated universal indifference requirement. It does not rule out fixed gains, additional gain measurements, a preferred gain prior, or estimators outside this class.

## 6. Optional coupled multiclass probabilities

Independent one-versus-rest FY heads can elicit true Bernoulli marginals in the realizable, fixed-gain population limit. A finite collection of such predictions need not sum to one. The following construction **changes the output constraint**. It has a separate mathematical check and should be evaluated as a distinct model.

Let \(C\ge2\), \(y\) lie in the \(C\)-class probability simplex, and assign each coordinate its own potential \(P_j\). Define

\[
r=\arg\min_{v_j\ge0,\ \sum_j v_j=1}\sum_j P_j(v_j),\qquad
\mathcal L_y^{\mathrm{simplex}}=\sum_j[P_j(y_j)-P_j(r_j)].
\]

Curvature gives uniqueness. The entropy derivative diverges at zero and one, so any boundary point improves along a direction toward the interior. The solution obeys

\[
\ell(r_j)=a_j+u_j^\top B_j(r_j)-\lambda,\qquad \sum_j r_j=1.
\]

For fixed \(\lambda\) these are the original independent scalar equations with shifted biases. Each root strictly decreases in \(\lambda\), so their sum continuously decreases from \(C\) to zero. Bracket and bisect the unique \(\lambda\). With common responses across classes the top-1 order is still the order of the \(a_j\). The use of binary entropy for each coordinate gives this specific sigmoid normalization.

The loss is jointly convex by the same supremum-of-affine argument, with the supremum restricted to the simplex. It equals \(\sum_j D_{\phi_{u_j}}(y_j,r_j)\) because the common multiplier times \(\sum_j(y_j-r_j)\) vanishes. Each gradient block has the formula in Section 3 at the coupled \(r\). Write \(D_{jj}=1/\phi_{u_j}''(r_j)\) and let \(Z\) have row \(j\) supported on the \(j\)-th parameter block with entries \((h^\top,B_j(r_j)^\top)\). Differentiating stationarity and eliminating the multiplier using \(\sum_j dr_j=0\) gives

\[
\nabla^2\mathcal L_y^{\mathrm{simplex}}=
Z^\top\left(D-\frac{D\mathbf1\mathbf1^\top D}{\mathbf1^\top D\mathbf1}\right)Z.
\]

The center matrix is positive semidefinite by Cauchy–Schwarz and has rank \(C-1\). A simultaneous shift of every class bias is invisible, so fix a gauge or add a penalty for uniqueness. With fixed gains the conditional excess risk is the sum of Bregman terms at the true probability vector. It is strictly proper for realizable simplex predictions, with endpoint limits as before. This does not identify the gains.

## 7. Exact primitive on the negative-threshold branch

The integral in the gain gradient does not require a table of approximate activation values. Denote the reset distance by \(a_0\) to distinguish it from the controller logit, \(s=e^{-r_f\tau}\) where \(r_f\) is the fixed discount rate, and \(T_0=s e^{-\gamma a_0}\). On this branch let

\[
E(c)=b_0 e^c+A e^{-\gamma c}+D e^{\eta c}+f_-/r_f,\quad
\rho=1-T_0 e^{\gamma c}.
\]

Substitute in \(K(c)=sE(a_0)-E(c)-E'(c)\rho/\gamma\) and \(U(c,x)=E(x)+E'(c)e^{-\gamma(x-c)}/\gamma\) for \(x>c\). The result is

\[
K(c)=sE(a_0)-f_-/r_f-T_0 A+\sum_j k_j e^{jc},
\quad U(c,x)=\sum_i d_i e^{ic}.
\]

Here \(i,j\) are real exponents. Retain repeated exponents as separate terms or add their coefficients. Writing \(X=e^{-\gamma x}\), the lists of pairs are

\[
\begin{aligned}
(j,k_j)\in\big\{&
(1,-b_0(1+\gamma)/\gamma),\quad
(\eta,-D(\eta+\gamma)/\gamma),\\
&(1+\gamma,T_0 b_0/\gamma),\quad
(\eta+\gamma,T_0\eta D/\gamma)\big\},\\
(i,d_i)\in\big\{&
(0,E(x)-XA),\quad (1+\gamma,Xb_0/\gamma),\quad
(\eta+\gamma,X\eta D/\gamma)\big\}.
\end{aligned}
\]

For two normalized costs \(v_0,v_1\) let \(c_j=c(K_l+\Delta v_j)\) at the two endpoints. Integrate \(U K_c/\Delta\) in the threshold coordinate. Use \(U_K=-N\) for the other component. This gives

\[
\begin{aligned}
\Psi_E(v_1)-\Psi_E(v_0)&=\frac{\alpha_E}{\Delta}\sum_{i,j}
\frac{d_i k_j j}{i+j}e^{(i+j)c_0}
\operatorname{expm1}((i+j)(c_1-c_0)),\\
\Psi_N(v_1)-\Psi_N(v_0)&=\frac{\alpha_N}{\Delta}\big[U(c_1,x)-U(c_0,x)\big].
\end{aligned}
\]

The second line uses the **negative** risk column of \(B\). The normalized coordinate integral of \(N\) itself is \([U(c_0,x)-U(c_1,x)]/\Delta\). All \(i+j\) are positive. For close thresholds, evaluate the second difference with the same exponential-difference identity. Signed sums can still lose precision, especially for a short interval. The terms above show that sample dependence factors through \(E(x)\) and \(e^{-\gamma x}\) in this domain. The primitive is analytic once the thresholds are known. An inverse \(c(K)\) and usually a controller root still need to be computed.

## 8. Optimization, stopping and the hidden-layer obstruction

For independent heads with fixed exogenous data the following is one implementable method.

1. Fix the orientation, domain, class encoding and penalty in advance. Cache the fields at any prescribed cuts and interval endpoints. Verify state ranges and gain bounds on all inputs to which a guarantee is applied.
2. Solve the cut QP from Section 2 if only interval feasibility or a margin is needed. For the smooth FY objective, solve each scalar root at current parameters. Use \(T(v)-v\) on the closed interval or solve in logit space for stability. Avoid an exact 0 or 1 from a saturated sigmoid when evaluating logarithms.
3. Form the gradient in Section 3 with the point, endpoint or clipped target. Sum across samples and add the penalty derivative. Project the gain update onto the triangle. Projection can use the nearest of the three edge segments if the unconstrained update is outside. The simplex case also requires the common multiplier solve.
4. Monitor projected stationarity and root residuals. For a mean point loss, if \(\|B_i(t)\|\le b_i\) over the whole branch, a valid smoothness bound before penalties is

\[
L_0=\frac1n\sum_i\frac{\|h_i\|^2+b_i^2}{4(1-q)}.
\]

The same bound holds for interval loss by the continuous gradient and bounded curvature off the two junctions. With a smooth convex penalty of curvature at most \(L_P\), take step \(1/L\) for \(L=L_0+L_P\) or verify a quadratic upper bound by backtracking. For feasible \(\theta\) use \(G_L=L(\theta-\Pi(\theta-\nabla f(\theta)/L))\) as a stationarity measure. For exact gradients, \(G_L=0\) is equivalent to the convex first-order optimality condition. More explicitly, for the projected step \(\theta^+\) and any feasible \(z\), the projection variational inequality and smoothness give

\[
f(\theta^+)-f(z)\le \frac L2(\|\theta-z\|^2-\|\theta^+-z\|^2).
\]

Taking \(z=\theta\) gives descent, and summing with \(z=\theta^\star\) gives the bound \(L\|\theta_0-\theta^\star\|^2/(2k)\) after \(k\) steps if a finite optimum exists. With exact fields but an inexact root, the point gradient error per example is bounded by \(\sqrt{\|h_i\|^2+b_i^2}\,|\widehat r_i-r_i|\). The interval gradient obeys this too by integrating its piecewise derivative along the root coordinate. Field, primitive and parameter rounding errors require additional terms. A fixed tolerance alone does not establish the exact convergence rate.

**Why this stops at frozen features.** Consider a hidden fixed point \(r_1(\theta)\) with \(\theta\) its free logit, fixed gains and \(r_1'(\theta)>0\). A second head uses score \(a_2=v r_1(\theta)\) and an endpoint label 1. Write its fixed-gain FY loss as \(F(a_2)\). At \(v=0\), \(F'(0)=r_2(0)-1\ne0\). The \((\theta,\theta)\) entry of the composed Hessian is zero while the mixed entry is \(F'(0)r_1'(\theta)\ne0\). Its determinant is strictly negative. The same argument holds for a differentiable hidden boundary with nonzero derivative. Thus two admissible cells already destroy general joint convexity. Backpropagation remains available by implicit differentiation of each local root. An update to a frozen final head alone supplies neither hidden supervision nor evidence for replacing end-to-end training.

## 9. Reproducible checks and limits

Run the [base protocol](PROTOCOL.md) with the source tree intact. Its first results are in [RESULT.json](RESULT.json), with the local pre-run script and protocol digests in [FREEZE.json](FREEZE.json). The supplementary cases are separate and were added after the base run. Reproduce them from the parent directory with

    python -B label_theory/interval_checks.py

The [supplementary output](INTERVAL_RESULT.json) covers nine interval examples, three conditional means and the pairwise midpoint counterexample. Its hinge quadrature integrates only the segment between the clipped endpoint and the root, using the proved sign. It is a consistency check of the primitive, with the sign theorem established analytically.

| Check | Observed value |
|---|---:|
| Largest absolute primitive discrepancy against quadrature at 80 decimal digits | \(5.17\times10^{-80}\) |
| Largest central-difference gradient discrepancy, scalar and simplex | \(1.54\times10^{-26}\) |
| Largest central-difference Hessian discrepancy, scalar and simplex | \(1.76\times10^{-26}\) |
| Maximum centered gain-gradient difference across binary endpoint labels | \(2.64\times10^{-82}\) |
| Maximum absolute discrepancy in the interval loss check | \(1.09\times10^{-79}\) |
| Conditional mean 0.8 encoded by acceptance ranges \([0,0.2]\) and \([0.8,1]\) | \(r=0.68\) |

The high-precision calculations use the existing independent stationary oracle and share its financial assumptions. Binary64 comparisons exercise the unchanged scalar controller on explicit counterexamples. These diagnostics do not prove floating-point interval enclosures, actual task generalization or wall-time advantages. A meaningful experiment should report the frozen-feature linear baseline, a cut-column baseline at varying \(x\), a no-feedback head, fixed and fitted gain variants, true-root versus cut disagreement, gain constraints and penalties, held-out classification and calibration, and time including feature generation, precision checks and forward solves.
