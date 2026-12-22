# Physical-time consistency of recursive NDU: invariant intervals, diffusion limits and an explicit error condition

## Relation to the existing result

The complete earlier supplement is Git blob ff91bf0378059ce39be377721ef6d3e8669b5903 in TrillionniumFoundation/hepta-private-ci. Its Sections 4–5 already prove a time-scaled finite-state jump theorem, the fixed-h refinement collapse, a zero-generator analytic solution, and exact finite checks. Those are prior results, not new findings here.

This supplement adds a general invariant-interval theorem, a diffusion weak-consistency calculation, a conditional first-order error theorem with explicit assumptions, and a counterexample to an insufficient time-regularity shorthand. It does not alter the registered finite-decision NDU protocol, its data, fees, external-root average, scores or tests. Its finite checker is exact rational JavaScript; it is not a new model, native, encoder, HIA, cloud or optimizer execution.

## 1. State the physical clock separately from the decision budget

The frozen event-level operator uses h(u)=9u/8+u^3/64 after each declared decision. If the same operator is inserted n times with no state evolution and no reward flow, u_n=h^{-1}(u_{n-1}) satisfies 0<=u_n<=(8/9)^n u_0. This is an intended per-decision preference only when those decisions are themselves part of the problem. It cannot be reinterpreted as a partition refinement of a fixed physical-time preference. The old supplement already proves and checks this distinction.

For a new physical-clock family set
\[
 k(u)=u/8+u^3/64,\qquad h_\delta(u)=u+\delta k(u).
\]
At delta=1 this agrees with the fixed cubic. At other step sizes it is a different declared preference family. For the following results k may instead be a continuously differentiable function with the stated monotonicity bounds.

A physical-step kernel, running reward and admissible action must be specified together. Budget consumed by a complete generation operation cannot silently become budget consumed by each increasingly small clock tick. A continuous resource balance, if used, is an augmented state with its own rate law and feasibility constraints. A hard token budget and a physical time horizon may coexist, but they are distinct state coordinates.

## 2. A sharp distribution-uniform monotonicity condition

Let I=[ell,u], D=u-ell>=0, lambda>=0, and let p be a fixed probability law on finitely many successor values y_j in I. Define
\[
 C_p(y)=\mu-\lambda\operatorname{Var}_p(y),\qquad
 \mu=\sum_jp_jy_j.
\]

If 2 lambda D <= 1, then C_p is coordinatewise nondecreasing, maps I^m into I, and is nonexpansive in the sup norm.

Indeed,
\[
 \partial_{y_j}C_p
   =p_j[1-2\lambda(y_j-\mu)]\ge p_j(1-2\lambda D)\ge0,
 \qquad \sum_j\partial_{y_j}C_p=1.
\]
The segment between two cube points stays in the same cube, so integration proves monotonicity and the sup-norm bound. This argument holds also when a probability is zero.

For range preservation put X=Y-ell in [0,D]. Then Var(X)<=E[X](D-E[X]), and
\[
 C_p(Y)-\ell
 \ge \mu_X[1-\lambda D+\lambda\mu_X]\ge0,\qquad
 C_p(Y)\le E[Y]\le u.
\]
Translation equivariance C_p(y+c)=C_p(y)+c is exact. Nonnegative values are not essential; the width of the interval is the relevant parameter.

The same conclusions hold for arbitrary bounded random variables on a fixed probability space, without a finite-support assumption. If Y,Z are I-valued, let Y_s=Y+s(Z-Y), 0<=s<=1, and set C(Y)=E[Y]-lambda Var(Y). Boundedness permits differentiation under the expectation (the moment integrands and their derivatives are uniformly bounded), giving
\[
 \frac{d}{ds}C(Y_s)
 =E\!\left[(1-2\lambda(Y_s-EY_s))(Z-Y)\right].
\]
The coefficient inside the expectation is nonnegative under 2 lambda D<=1 and has expectation one. Thus Z>=Y almost surely implies C(Z)>=C(Y), and integrating the bound on the derivative gives
\[
 |C(Z)-C(Y)|\le\|Z-Y\|_{L^\infty}.
\]
Applying monotonicity to the constant bounds ell<=Y<=u proves C(Y) in I; the variance range argument above is also unchanged. Consequently the invariant-interval, monotonicity and nonexpansiveness statements apply to bounded measurable continuation functions under any fixed transition probability kernel, including general diffusion kernels. For a conditional law the argument is applied under that law, pointwise in the conditioning state (or almost surely for conditional random variables); all bounds must be uniform where the later sup-norm estimate is used. Different candidate continuations must still use the same law, as required in Section 3.

The monotonicity condition is sharp when it must hold for all finite laws on I. If 2 lambda D>1, choose a positive probability p<1-1/(2 lambda D) on u and the remaining mass on ell. The derivative of CE with respect to the high value is
\[
 p[1-2\lambda(1-p)D]<0
\]
at u, and remains negative in a left neighbourhood. Thus increasing a successor value can lower CE. This is a failure of order preservation, even when both CE right-hand sides remain in the claimed value domain.

A finite exact example uses I=[0,1], lambda=3/4 and probabilities (3/4,1/4). Increasing the second outcome from 15/16 to 1 changes CE from 1815/16384 to 1792/16384, a decrease of 23/16384.

## 3. Running rewards and the implicit preference step

Fix a state, time and admissible action. The step law P_delta and the scalar conditional reward rate r must be independent of the candidate continuation-value function. Assume
\[
 k\in C^1(I),\qquad k'(z)\ge m\ge0,\qquad
 r\in[k(\ell),k(u)],\qquad 2\lambda D\le1.
\]
Define
\[
 T_{\delta,a}v
 =h_\delta^{-1}\left(E_{P_{\delta,a}}v+\delta r_a
                  -\lambda\operatorname{Var}_{P_{\delta,a}}v\right).
\]
The inverse is restricted to I. It exists uniquely there, since h_delta' >= 1+delta m. The previous CE range result gives
\[
 h_\delta(\ell)\le C_P(v)+\delta r_a\le h_\delta(u).
\]
Consequently T_delta,a preserves I, is monotone, and has sup-norm Lipschitz constant
\[
 c_\delta=(1+m\delta)^{-1}\le1.
\]

Taking the supremum over a nonempty feasible action set preserves these properties, provided the action set and each law/reward are fixed independently of the continuation-value argument. No finite maximizer is needed for the norm inequality. Attainment or a measurable selector is a separate control-theoretic issue.

For I=[0,M], k(0)=0, this gives the proposed sufficient reward condition 0<=r<=k(M). For I=[-M,M], it permits bounded negative rates when r>=k(-M), with the sharper width restriction 4 lambda M<=1. This extension is useful for costs, but is not permission to rescale observed rewards or costs after an experiment. If an actual model does not satisfy any suitable invariant interval, the theorem does not establish its stability.

For the new cubic k, k'(z)=1/8+3z^2/64, so m=1/8 works on every interval. On [0,1], an upper derivative bound is L_k=11/64.

A hidden dependence P=P(v), r=r(v), or A=A(v) is not covered. In particular, retraining the neural weights while applying a Bellman operator is not the fixed-law operation used by this proof. A constrained shared neural policy class also need not permit independent continuation choices.

## 4. The variance rate enters the generator; it is not an extra penalty per unit step

Let phi be a smooth test function, evaluated at the next time and state. Write
\[
 Y_\delta=\phi(t+\delta,X_{t+\delta}),\qquad v=\phi(t,x).
\]
For a diffusion with drift b_a and covariance sigma_a sigma_a^T, define
\[
 A^a\phi=\phi_t+b_a\cdot D\phi+
       \tfrac12\operatorname{tr}(\sigma_a\sigma_a^TD^2\phi),\qquad
 \Gamma^a(\phi)=|\sigma_a^TD\phi|^2.
\]
The needed uniform one-step assumptions are
\[
 E^aY_\delta=v+\delta A^a\phi+\epsilon_1^a,\quad
 |\epsilon_1^a|\le C_1\delta^2,
\]
\[
 E^aY_\delta^2
 =v^2+\delta\{2v A^a\phi+\Gamma^a(\phi)\}+\epsilon_2^a,\quad
 |\epsilon_2^a|\le C_2\delta^2.
\]
The constants must be uniform over the relevant states, times and admissible actions.

If |v|<=B, |A^a phi|<=A and delta<=delta_0, subtracting the square of the first expansion gives
\[
 \operatorname{Var}^a(Y_\delta)
 =\delta\Gamma^a(\phi)+\epsilon_{\rm var}^a,\qquad
 |\epsilon_{\rm var}^a|\le C_{\rm var}\delta^2,
\]
where one valid explicit bound is
\[
 C_{\rm var}=C_2+2BC_1+A^2+2\delta_0 AC_1+\delta_0^2C_1^2.
\]
The -delta^2(A phi)^2 term is included; it cannot simply be discarded inside an absolute error estimate.

Therefore the correct step is
\[
 C_{\delta,a}
 =E^aY_\delta+\delta r_a-\lambda\operatorname{Var}^a(Y_\delta).
\]
Dividing its increment by delta produces the risk rate
\[
 -\lambda\operatorname{Var}(Y_\delta)/\delta
 \longrightarrow-\lambda\Gamma^a(\phi).
\]
Multiplying the original variance penalty by another delta makes this risk term disappear from the limiting generator. Dividing the original variance penalty by delta makes the per-step change order one in general and destroys identity consistency. Writing a variance rate in a differential equation is correct only when the step itself retains the compensating factor delta.

The required moment expansions can follow from two applications of the time-dependent Dynkin formula. A concrete sufficient route is: for each frozen action, the diffusion and phi,phi^2 are in the domain of the time-space generator twice, the needed Itô identities are valid, and |(A^a)^2 phi| and |(A^a)^2(phi^2)| are uniformly bounded. Then C_1,C_2 may be half those respective bounds. Suitable bounded time second derivatives, spatial derivatives through fourth order, mixed derivatives and coefficient regularity imply such conditions. The precise generator-domain assumption is the statement being used.

Merely having bounded coefficients and a square-integrable martingale increment does not supply the asserted order-two weak remainder. A separate discretized kernel must satisfy the same moment assumptions; it is not qualified merely by being called an Euler or diffusion kernel.

## 5. The consistent PDE and the precise first-order error theorem

For this section assume a bounded classical solution V with range I is already supplied, together with the invariant-domain and uniform weak-expansion assumptions above. This is not an existence, uniqueness or comparison theorem for a general nonlinear PDE.

The proposed terminal-value equation is
\[
 V_t+\sup_a\left\{
 b_a\cdot DV+\tfrac12\operatorname{tr}(\sigma_a\sigma_a^TD^2V)
 +r_a-k(V)-\lambda|\sigma_a^TDV|^2
 \right\}=0,\qquad V(T,\cdot)=G.
 \tag{P}
\]
The sign of both k and the risk term is negative. If remaining time tau=T-t is used instead, the right-hand evolution is
\[
 V_\tau=\sup_a\{L^aV+r_a-k(V)-\lambda\Gamma^a(V)\}.
\]
One must not exchange these clock orientations without changing the time-derivative sign.

Here is a direct residual proof which avoids an unjustified Taylor expansion of the cubic inverse. At fixed (t,x), set v=V(t,x) and
\[
 H_a=A^aV+r_a-k(v)-\lambda\Gamma^a(V).
\]
The PDE gives sup_a H_a=0. The exact right-hand side of the scheme obeys
\[
 C_{\delta,a}-h_\delta(v)=\delta H_a+e_a,\qquad
 |e_a|\le E\delta^2,\qquad E=C_1+\lambda C_{\rm var}.
\]
Because the same increasing h_delta is used for every action,
\[
 \sup_a h_\delta^{-1}(C_{\delta,a})
   =h_\delta^{-1}(\sup_a C_{\delta,a}).
\]
The supremum changes by at most the uniform error E delta^2. The inverse Lipschitz bound then proves
\[
 \|T_\delta V(t+\delta,\cdot)-V(t,\cdot)\|_\infty
 \le c_\delta E\delta^2. \tag{R}
\]

Let 0=t_0<...<t_N=T, delta_i=t_{i+1}-t_i, and let the numerical recursion use the exact declared kernel/operator:
\[
 U_N=G,\qquad U_i=T_{\delta_i,t_i}U_{i+1}.
\]
Both U and V stay in I. From stability and (R), with e_i=||U_i-V(t_i)||,
\[
 e_i\le c_i(e_{i+1}+E\delta_i^2).
\]
For an exact terminal condition,
\[
 e_i\le E\sum_{j=i}^{N-1}\delta_j^2\prod_{k=i}^j c_k
 \le E(T-t_i)\max_j\delta_j.
\]
Thus the error is first order in the largest physical time step. A terminal approximation error is multiplied by the corresponding product of c_k and added to this bound.

For a uniform step delta and m>0,
\[
 e_0\le \frac{E\delta}{m}(1-c_\delta^N)\le ET\delta.
\]
This statement is conditional on the uniform weak residual for the actual V. It gives no such rate for a nonsmooth value function, unknown viscosity comparison problem, incompatible boundary approximation, value-dependent kernel, or unrestricted neural optimizer.

If each computed step additionally introduces an absolute operator error eta_i, the propagated sum of those errors must be included. First-order convergence generally requires eta_i=O(delta_i^2), or another summable bound of the same total order. A fixed binary32/native error bound cannot simply be asserted to satisfy this condition. The actual HIA complete-head tests do not establish it.

## 6. Why C^{1,4} alone does not justify the order-two local residual

The shorthand C^{1,4} usually supplies one continuous time derivative and four spatial derivatives. It does not, by itself, make the first time derivative Lipschitz or bound a second time derivative.

Consider one state, no diffusion or drift, I=[0,1], lambda=1/4, and
\[
 V(t)=1/4-t^{3/2},\qquad
 r(t)=\tfrac32\sqrt t+k(V(t)),\qquad 0\le t\le T=1/256.
\]
This function is C^1 in time and arbitrarily smooth in space. It solves V_t+r-k(V)=0. Its range is [1023/4096,1/4], and
\[
 0<r(t)\le3/32+k(1/4)=513/4096<k(1)=9/64.
\]
Hence the invariant-domain and reward assumptions hold.

At the first step,
\[
 V(\delta)+\delta r(0)-h_\delta(V(0))=-\delta^{3/2}.
\]
If w_delta denotes the implicit step value,
\[
 \frac{\delta^{3/2}}{1+\delta L_k}
 \le V(0)-w_\delta
 \le\frac{\delta^{3/2}}{1+\delta/8},
 \qquad L_k=11/64.
\]
Thus no resolution-independent bound C delta^2 holds for this first local residual. At delta=4^{-n}, the lower residual-to-delta^2 ratio is exactly bounded below by
\[
 \frac{2^n}{1+(11/64)4^{-n}}\longrightarrow\infty.
\]
The finite checker encloses the actual implicit inverses at a fixed dyadic grid for n=4,...,10 and retains the full rows. This is a counterexample to the missing regularity implication. It does not assert that every such C^1 example has a slower global rate; a particular singularity can have additional integrable structure.

A safe theorem should state the uniform order-two weak remainder explicitly, or supply sufficient time/coefficient regularity that proves it.

## 7. Fixed finite diffusion witnesses

These are local exact-arithmetic examples; they are not globally bounded PDE solutions or model-performance studies.

### Variance scaling

Let xi be a fair sign, delta=4^{-n},
\[
 Y_\delta=1/2+(1/4)\sqrt\delta\,\xi,\quad
 \lambda=1/4,\quad r=k(1/2)+1/64=41/512.
\]
Then E[Y]=1/2 and Var(Y)=delta/16. The correctly scaled right-hand side is exactly h_delta(1/2), so the implicit value is exactly 1/2 at every listed resolution.

Using -lambda delta Var instead changes the RHS relative to h_delta(1/2) by delta(1-delta)/64. Using -lambda Var/delta changes it by (delta-1)/64. The latter has a nonzero per-step limit as delta tends to zero; the former removes the intended risk rate. All displayed outcomes remain in [0,1].

### A nonconstant spatial test

At x=0 let
\[
 \phi(x)=1/2+x/4+x^2/8,\quad
 X_\delta=\delta/8+(1/4)\sqrt\delta\,\xi.
\]
For delta<=1 the two successor values stay in [0,1]. The local drift and variance coefficients are
\[
 A\phi=5/128,\qquad \Gamma(\phi)=1/256.
\]
Choose r=27/1024, lambda=1/4. Then A phi+r-k(phi(0))-lambda Gamma=0 at this point. Direct exact expansion gives
\[
 E[\phi(X_\delta)]
 =1/2+(5/128)\delta+(1/512)\delta^2,
\]
\[
 \operatorname{Var}(\phi(X_\delta))
 =\delta/256+\delta^2/1024+\delta^3/16384,
\]
and consequently
\[
 C_{\delta}-h_\delta(1/2)
 =\frac{112-\delta}{65536}\delta^2.
\]
This displays an actual order-two local weak residual, including the variance correction and the implicit k term. Its positive sign and bound are checked using exact fractions and complete inverse intervals. No constant-payoff argument is being mistaken for a diffusion calculation.

## 8. Conditional BSDE sign and the boundary problem

For a fixed admissible control and the discrete recursion, write
\[
 M_{i+1}=Y_{i+1}-E_iY_{i+1}.
\]
The scheme is exactly
\[
 Y_{i+1}-Y_i
 =-\delta_i[r_i-k(Y_i)]
   +\lambda E_i[M_{i+1}^2]+M_{i+1}.
\]
If the controlled diffusion limit and sufficient regularity hold, Z=sigma_a^T DV and E_i[M^2]/delta tends to |Z|^2. Its candidate continuous equation is therefore
\[
 dY_t=-[r_t-k(Y_t)-\lambda|Z_t|^2]\,dt+Z_t\,dW_t,
 \qquad Y_T=G(X_T).
\]
This sign agrees with (P) by Itô's formula. It is a quadratic driver. Local consistency and the displayed algebra are not a general existence/uniqueness result for that BSDE, nor do they establish a global shared-neural optimum.

Immediate STOP in the new physical-clock problem would use the explicitly declared obstacle
\[
 U_i=\max\{G_{\rm stop}(t_i,x),\,T_{\delta_i}U_{i+1}\}.
\]
The maximum preserves nonexpansiveness when both branches remain in the interval. The corresponding candidate obstacle condition is
\[
 \max\{G_{\rm stop}-V,\,
 V_t+\sup_a(L^aV+r_a-k(V)-\lambda\Gamma^a(V))\}=0.
\]
At a free boundary, the smooth weak-residual assumption may fail and the first-order theorem does not automatically apply. A physical-clock terminal boundary and this immediate-stop branch differ from the old event-level rule that includes STOP inside the current cubic inverse.

Finite jumps need the full variance-rate term
\[
 \int [V(R(x,a,z))-V(x)]^2\,\nu_{x,a}(dz).
\]
It cannot be replaced by a diffusion gradient square for non-small resets. This is already demonstrated by the finite-jump supplement. Impulses, threshold resets, zero-cost repeated actions and non-Zeno conditions remain separate specifications.

## Implementation consequence

The training/inference interface should declare whether its index is an event budget, physical time, or both; expose one joint transition/cost law; and state its interval, reward and boundary conventions. A time-discretization refinement study must freeze the physical horizon and continuous model while scaling h_delta and the transition/reward/resource laws coherently. The original registered finite-budget experiments retain their original h and scores.

The new diffusion theorem applies to a prescribed kernel/operator with its stated smooth solution and error controls. It does not infer encoder sufficiency, numerical consistency of a native implementation, a measurable optimal policy, full foundation-model training, or equivalence between independent Bellman choices and one common constrained parameter vector.
