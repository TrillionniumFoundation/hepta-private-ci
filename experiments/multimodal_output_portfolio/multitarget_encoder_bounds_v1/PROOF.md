# Explicit encoder-gradient error bounds for the fixed-law multitarget NDU controller

Status: independently reviewed analytical extension of the qualified multitarget/nonzero-initial-state controller; this revision adopts the review's stronger control-distance bound and explicit outward numerical contract. The bounds below are proved in real arithmetic. Numerical evaluation of a support gap needs an upper enclosure before it can be substituted into a rigorous machine-level error bound.

Source lineage: multitarget source bundle Git blob `766a6488a0e6fec82a02c8eaf64cdf1cd6981284` and the implementation under `experiments/multimodal_output_portfolio/multitarget_initial_v1/`. Its original 308-check qualification result is Git blob `7c1404f3102ae719336d1fe8b4c298f69bce32d5`. This document derives bounds; it does not add or rerun an experiment.

## 1. Fixed-law model and assumptions

There are four state coordinates and four continuation branches. Write
\[
 q=(x,y_1,\ldots,y_4)\in Q,\qquad
 Q=\{x,y_j\geq0:\mathbf1^\top x+\mathbf1^\top y_j\leq1,\ j=1,\ldots,4\}.
\]
The encoder outputs \(\eta=(z,\alpha)\in\mathbb R^8\). Fix \(L_i\geq1\), \(0<\kappa<\log2\), and require
\[
 0\leq z_i\leq L_i-1,\qquad 0<\alpha_i L_i\leq\kappa .
\]
All \(L_i\), targets \(\tau^D_{ji},\tau^L_{ji}\in[0,1]\), nonnegative costs \(d_i\), and the event law are fixed with respect to \(\eta\) and \(q\). The eight event probabilities \(p_e>0\) sum to one. Set
\[
 a=1+\Delta\rho,\quad b=\Delta\lambda,\quad c=a-b>0,\quad
 \Delta>0,\quad \rho>\lambda\geq0,\quad \beta\geq0.
\]
Require the strict event margins
\[
 m_e=1-\beta\sqrt{\Delta(1-p_e)/p_e}>0.
\]
Define \(H(v)=av+b\log\cosh v\), \(K=H^{-1}\), and
\[
 h_i(s,\alpha_i)=\frac{1-e^{-\alpha_i s}}{1-e^{-\alpha_i L_i}},
 \qquad g_j^{D/L}(s,\alpha)=-\sum_i(h_i(s_i,\alpha_i)-\tau^{D/L}_{ji})^2.
\]
The event values, risk aggregator, and root value are
\[
 Y_{Dj}=g_j^D(z+x,\alpha),\quad
 Y_{Lj}=K(g_j^L(z+x+y_j,\alpha)-d^\top y_j),
\]
\[
 C=\operatorname{diag}(p)-pp^\top,\quad
 S(Y)=\sqrt{1+Y^\top C Y/\Delta},\quad
 F(Y)=p^\top Y-\beta\Delta(S(Y)-1),
 \qquad V(q,\eta)=K(F(Y(q,\eta))-d^\top x).
\]
Feasibility implies every quality argument belongs to \([0,L_i]\). All event values and both levels of implicit-root values are nonpositive. Every derivative below is a derivative of this same scalar forward value.

## 2. Uniform derivatives of the normalized quality curve

The integral representation
\[
 h(s,\alpha)=\frac{\int_0^s e^{-\alpha t}\,dt}{\int_0^L e^{-\alpha t}\,dt}
\]
avoids artificial inverse powers of \(\alpha\). Let \(T\) have density
\(f_\alpha(t)=e^{-\alpha t}/\int_0^L e^{-\alpha u}\,du\) on \([0,L]\).
For a variable with range length \(r\), its variance is at most \(r^2/4\): its squared distance from the range midpoint is at most \(r^2/4\), and centering at its mean minimizes mean squared distance. Cauchy--Schwarz therefore bounds a covariance by one quarter of the product of the two range lengths.

Direct differentiation gives
\[
 h_s=f_\alpha(s),\quad h_{ss}=-\alpha f_\alpha(s),\quad
 h_\alpha=\operatorname{Cov}(\mathbf1_{\{T\leq s\}},-T),
\]
\[
 h_{s\alpha}=f_\alpha(s)(\mathbb ET-s),\qquad
 h_{\alpha\alpha}=\operatorname{Cov}(\mathbf1_{\{T\leq s\}},(T-\mathbb ET)^2).
\]
Consequently, for each coordinate define
\[
 A_{si}=\frac{e^\kappa}{L_i},\quad A_{\alpha i}=\frac{L_i}{4},\quad
 B_{ssi}=\frac{\kappa e^\kappa}{L_i^2},\quad
 B_{s\alpha i}=e^\kappa,\quad B_{\alpha\alpha i}=\frac{L_i^2}{4}.
\]
These bound the absolute values of the corresponding first and second derivatives uniformly on the entire declared domain. The same formulas have continuous limits at \(\alpha=0\); this analytical extension does not change the implementation's positive-\(\alpha\) input contract.

For any fixed target in \([0,1]^4\), set
\[
 u_i=2A_{si}^2+2B_{ssi},\qquad
 v_i=2A_{si}A_{\alpha i}+2B_{s\alpha i},\qquad
 w_i=2A_{\alpha i}^2+2B_{\alpha\alpha i},
\]
\[
 G=2\sqrt{\sum_i(A_{si}^2+A_{\alpha i}^2)},\qquad
 B=\max_i\max\{u_i+v_i,w_i+v_i\}.
\]
Then \(\|\nabla_{(s,\alpha)}g\|_2\leq G\) and
\(\|\nabla^2_{(s,\alpha)}g\|_{\rm op}\leq B\). Indeed, \(|h_i-\tau_i|\leq1\), and the Hessian consists of symmetric two-by-two coordinate blocks whose absolute row sums are bounded by the expressions above.

## 3. Explicit mixed-Hessian bound for the complete forward

On nonpositive arguments,
\[
 1/a\leq K'\leq1/c,\qquad K''\leq0,\qquad |K''|\leq b/c^3.
\]
Use the joint variable \(w=(q,z,\alpha)\in\mathbb R^{28}\) and write \(D=\|d\|_2\).
The linear maps from \(w\) to \((z+x,\alpha)\) and \((z+x+y_j,\alpha)\) have operator norms \(\sqrt2\) and \(\sqrt3\). Hence define
\[
 G_D=\sqrt2 G,\quad B_D=2B,\quad J=\sqrt3G+D,\quad
 G_L=J/c,\quad B_L=3B/c+bJ^2/c^3.
\]
For deadline events, gradient and Hessian norms are bounded by \(G_D,B_D\); for continuation events they are bounded by \(G_L,B_L\).

The exact risk derivatives are
\[
 \nabla_YF=p-\beta CY/S,\qquad
 \nabla^2_YF=-\beta C/S+
          \beta(CY)(CY)^\top/(\Delta S^3).
\]
For each event,
\[
 \left|\frac{Y_e-p^\top Y}{S}\right|
 \leq\sqrt{\Delta(1-p_e)/p_e},
\]
so \((\nabla_YF)_e\geq p_e m_e>0\), and these derivatives sum to one.
For any vector \(v\), Cauchy--Schwarz in the \(C\)-seminorm gives
\((v^\top CY)^2\leq(v^\top Cv)(Y^\top CY)\). It follows that
\[
 0\preceq-\nabla^2_YF\preceq\beta C.
\]
If \(J_Y\) is the event-value Jacobian, then
\[
 J_Y^\top C J_Y\preceq\sum_e p_e\,\nabla_wY_e\nabla_wY_e^\top.
\]
Set
\[
 P_D=\sum_jp_{Dj},\quad P_L=\sum_jp_{Lj},\qquad
 P=\max\{G_D,G_L\}+D,
\]
\[
 Q_2=\beta(P_DG_D^2+P_LG_L^2)+\max\{B_D,B_L\},\qquad
 \boxed{\mathcal L=Q_2/c+bP^2/c^3}.
\]
The gradient of \(F(Y)-d^\top x\) has norm at most \(P\). Its Hessian norm is at most \(Q_2\), because the event Hessians are averaged with the nonnegative weights \(\nabla_YF\), which sum to one. The outer \(K\) then gives
\[
 \|\nabla_w^2V\|_{\rm op}\leq\mathcal L,\qquad
 \|\nabla^2_{\eta q}V\|_{\rm op}\leq\mathcal L.
\]
Every constant is an explicit function of declared profile parameters. No finite-difference fitting, experimental curvature estimate, or lower cutoff on \(\alpha_i\) enters this bound.

## 4. Explicit strong concavity in the control

Let
\[
 k_i=\frac{e^{-\kappa}(2e^{-\kappa}-1)}{L_i^2}>0,\qquad k=\min_i k_i.
\]
For each coordinate,
\[
 -g_{s_is_i}=2h_{s_i}[h_{s_i}-\alpha_i(h_i-\tau_i)]\geq2k_i .
\]
To verify the lower bound, put \(Z_i=\int_0^{L_i}e^{-\alpha_i t}dt\). Then
\(h_{s_i}\geq e^{-\kappa}/L_i\) and
\(h_{s_i}-\alpha_i(h_i-\tau_i)\geq(2e^{-\kappa}-1)/L_i\), using \(1/Z_i\geq1/L_i\) and \(\tau_i\geq0\).

Define
\[
 A=\sum_j p_{Dj}m_{Dj}>0,\quad
 B_j=p_{Lj}m_{Lj}/a>0,\quad
 R=5/A+\sum_{j=1}^4 1/B_j,\qquad
 \boxed{\mu_F=k/(aR)} .
\]
Concavity of \(F\), positivity of its event derivatives, and \(K''\leq0\) imply, for every control perturbation,
\[
 -D_q^2V[\delta q,\delta q]\geq
 \frac{2k}{a}
 \left(A\|\delta x\|^2+\sum_j B_j\|\delta x+\delta y_j\|^2\right).
\]
Write \(X=\delta x\) and \(Z_j=\delta x+\delta y_j\).
Weighted Cauchy--Schwarz bounds
\[
 \|Z_j-X\|^2\leq(1/A+1/B_j)(A\|X\|^2+B_j\|Z_j\|^2).
\]
Adding the four inequalities and \(\|X\|^2\leq A^{-1}(A\|X\|^2+\sum_jB_j\|Z_j\|^2)\) proves that the bracketed quadratic form is at least \(\|\delta q\|^2/R\). Thus
\[
 \nabla_q^2V\preceq-2\mu_F I.
\]
The convention here is explicit: the quadratic term in the strong-concavity inequality is \(-\mu_F\|q'-q\|^2\), without a factor of one half.

## 5. From the full support gap to an encoder-gradient error

For feasible \(\widehat q\), define the exact full-control support gap
\[
 \Gamma(\widehat q,\eta)
 =\max_{q\in Q}\nabla_qV(\widehat q,\eta)^\top(q-\widehat q).
\]
Writing \(g=(g_x,g_{y_1},\ldots,g_{y_4})=\nabla_qV(\widehat q,\eta)\), its support term is
\[
 \max_{q\in Q}g^\top q
 =\max\left\{\max_i(g_x)_i,\ \sum_j\max(0,\max_i(g_{y_j})_i)\right\}.
\]
This is the full twenty-coordinate gap; it includes early-budget changes and all continuation-row changes.

Compactness of \(Q\) and strong concavity give a unique maximizer \(q^*(\eta)\). Concavity, the maximizer's first-order inequality, and the previous section give
\[
 \mu_F\|\widehat q-q^*\|^2
 \leq V(q^*,\eta)-V(\widehat q,\eta)\leq\Gamma(\widehat q,\eta).
\]
A sharper estimate follows directly from strong concavity. Put \(d=q^*-\widehat q\). Integrating the control Hessian gives
\[
 (\nabla_qV(\widehat q)-\nabla_qV(q^*))^\top d
 \geq2\mu_F\|d\|^2.
\]
The maximizer's feasible first-order inequality gives \(\nabla_qV(q^*)^\top d\geq0\). Since the support gap is at least \(\nabla_qV(\widehat q)^\top d\),
\[
 2\mu_F\|\widehat q-q^*\|^2\leq\Gamma(\widehat q,\eta).
\]
This strengthens the valid value-gap estimate above and fixes the normalization used in the following bounds.

For \(\Phi(\eta)=\max_{q\in Q}V(q,\eta)\), the unique-maximizer envelope theorem gives
\(\nabla_\eta\Phi(\eta)=\partial_\eta V(q^*(\eta),\eta)\).
Integrating the mixed Hessian on the feasible segment from \(q^*\) to \(\widehat q\) proves
\[
 \boxed{\left\|\partial_\eta V(\widehat q,\eta)-\nabla_\eta\Phi(\eta)\right\|_2
 \leq\mathcal L\sqrt{\Gamma(\widehat q,\eta)/(2\mu_F)}} .
\]
At parameter-domain boundaries the identity is read along admissible directions. With \(L_i=1\), the corresponding fixed \(z_i=0\) coordinate is not an independently variable encoder parameter.

If \(\eta=E_\theta(o)\) for a differentiable shared encoder, the same-forward partial gradient pulled through its exact Jacobian satisfies
\[
 \|\widehat g_\theta-\nabla_\theta\Phi(E_\theta(o))\|
 \leq\|D_\theta E_\theta(o)\|_{\rm op}\,
       \mathcal L\sqrt{\Gamma/(2\mu_F)}.
\]
Both the initial state and the normalized quality-curve parameter must be differentiated. The derivative of \(1-e^{-\alpha_iL_i}\) is part of the same forward.

## 6. Numerical and training contract

A legitimate machine-level application uses proved outward bounds \(\overline\Gamma\geq\Gamma\), \(\mathcal L_+\geq\mathcal L\), and \(0<\mu_-\leq\mu_F\), together with a bound \(\epsilon_{\rm num}\) on the partial-gradient numerical error. These bounds must preserve the profile domain and the strict positive margins for \(c\) and \(m_e\). It then has the bound
\[
 \|\widehat g_\eta-\nabla_\eta\Phi\|
 \leq\mathcal L_+\sqrt{\overline\Gamma/(2\mu_-)}+\epsilon_{\rm num}.
\]
The term \(\epsilon_{\rm num}\) covers the complete same-forward partial calculation: quality normalization and cancellation, saved implicit-root errors, slopes, risk partials, accumulation, and any cotangent scaling. A root residual or finite-difference agreement alone does not supply it. If the encoder Jacobian or its pullback is evaluated numerically, use an upper bound for its operator norm and add the corresponding Jacobian/pullback numerical error; the exact-Jacobian display in Section 5 does not absorb that extra error.

An observed floating-point support gap alone does not supply that enclosure. These constants are conservative worst-case bounds, not an empirical claim about conditioning or training speed.

The law, targets, costs, and utility parameters are fixed in this theorem. A learned forecast law needs its probability/logit partials and calibration objective. Optimizing a controller under a predicted law and evaluating it under a different true law does not satisfy the same-objective envelope identity. The separate local-law qualification, result blob `aea96d84e5efe53ac688c82b6f1205829d5258e5`, tests those partials and a two-atom forecast-miscalibration example.

The theorem controls one finite-profile optimization and its encoder-gradient approximation. General neural-network parameter optimization, natural multimodal generation quality, and a complete native HIA forward remain separate research and implementation tasks.
