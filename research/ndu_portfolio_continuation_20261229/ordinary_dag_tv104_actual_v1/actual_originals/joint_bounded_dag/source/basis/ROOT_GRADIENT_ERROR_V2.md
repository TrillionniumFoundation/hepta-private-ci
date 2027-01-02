# Root signed-gradient representation error for fixed joint NDU, V2

Status: SOURCE_ONLY_PENDING_INDEPENDENT_REVIEW. Author: ROOT. This fills the root-gradient gap left explicit in joint bounded score section 7. No model, reference solver, candidate or test was executed.

## 1. Fixed comparison object

Use one paid support face, one point w, one finite DAG and complete matched child axes. Conditional row p and face fee c are independent of w during differentiation. Fix objective, units, graph, model and constants. Both child representations are differentiable at that point in the same fixed-face coordinates, or have differentiable ambient extensions using the same coordinates. The gradient in any downstream support-gap computation must use that same declared coordinate convention; the bounded polynomial score leaf supplies an ambient extension.
\[
F_p(v)=\mu_p-\beta(\sqrt{1+\operatorname{Var}_p(v)}-1),\quad
u=B_{p,c}(v)=h^{-1}(F_p(v)-c),\quad
h(u)=(1+\rho)u+\lambda\log\cosh u.
\]
Assume M>0, v in [-M,0]^n, 0<=beta*M<=1, rho>lambda>=0, and 0<=c<=M(rho-lambda). The accepted closed-box and monotonicity result applies. Let C=(1+rho-lambda)^(-1)<1. This is the unit-step implicit profile, not the separate semi-Markov F(DV-C_fee) profile. Recorded binary constants remain the exact constants.

For coordinate j let g_i=partial_j v_i. Compare another representation (p_tilde,v_tilde,g_tilde,c_tilde) satisfying the same domain and constants. Assume reliable nonnegative bounds
\[
\|v-\widetilde v\|_\infty\le e,\quad
\|g-\widetilde g\|_\infty\le d,\quad
\max_i(|g_i|,|\widetilde g_i|)\le G,\quad
|c-\widetilde c|\le e_c,\quad TV(p,\widetilde p)\le\tau.
\]
Matched complete child coordinates are required. Unmatched encoders, missing actions or changed graphs are not absorbed by these symbols. Bounds apply coordinate by coordinate.

## 2. Risk weights

Set mu=E_p v, s=sqrt(1+Var_p(v)), and
\[
r_i(p,v)=p_i[1-\beta(v_i-\mu)/s].
\]
The box and beta*M<=1 imply r_i>=0 and sum r_i=1. Consequently
\[
\partial_j B_{p,c}(v)=\frac{\sum_i r_i(p,v)g_i}{h'(u)},\qquad
|\partial_j B_{p,c}(v)|\le CG.                                      (1)
\]
Signed child gradients are allowed.

**Lemma 1.** For the same p,
\[
\|r(p,v)-r(p,\widetilde v)\|_1\le\beta e.                            (2)
\]
In the weighted inner product sum p_i x_i y_i, centering A_p x=x-E_p x is an orthogonal projection. Zero-mass coordinates can be quotiented in the proof while retained in the data.
The map T(x)=x/sqrt(1+||x||_p^2) is 1-Lipschitz: its radial and orthogonal derivative eigenvalues are (1+||x||_p^2)^(-3/2) and (1+||x||_p^2)^(-1/2). Both are at most one. Thus
\[
\sum_i p_i|T(A_pv)_i-T(A_p\widetilde v)_i|
\le\|T(A_pv)-T(A_p\widetilde v)\|_p
\le\|A_p(v-\widetilde v)\|_p\le e.
\]
Multiplying by beta proves (2), without dimension or inverse-minimum-mass factors.

**Lemma 2.** Because h'>=1/C and 0<=h''<=lambda,
\[
|1/h'(u)-1/h'(\widetilde u)|\le\lambda C^2|u-\widetilde u|.           (3)
\]

## 3. Same-law propagation

The partial derivatives of F are r_i, nonnegative and summing to one. Thus F is 1-Lipschitz in sup norm and h inverse is C-Lipschitz:
\[
|u-\widetilde u|\le C(e+e_c).                                      (4)
\]
Split (1)'s difference into the child-gradient change, risk-weight change and reciprocal h' change. Bounds are Cd, C beta G e, and lambda C^3 G(e+e_c). Hence
\[
|\partial_j u-\partial_j\widetilde u|
\le Cd+G[(\beta C+\lambda C^3)e+\lambda C^3 e_c].                   (5)
\]
Value error e matters even if gradient error d is small. If c depends on w, its derivative adds a term and (5) is not complete.

## 4. Complete joint-law perturbation

Put K_M=M+beta*M^2/2 and Q_M=2+3*beta*M+beta*M^3/4. For fixed box v,
\[
|F_p(v)-F_{\widetilde p}(v)|\le K_M\tau.                            (6)
\]
The mean bound is M*tau. Variance is min_a E(v-a)^2 with minimizers in [-M,0], so its change is at most M^2*tau. The derivative of sqrt(1+x) is at most 1/2 for x>=0.

For the same v,
\[
\|r(p,v)-r(\widetilde p,v)\|_1\le Q_M\tau.                          (7)
\]
The bound can also be capped by two. To prove it, split each difference into
\[
(p_i-\widetilde p_i)[1-\beta(v_i-\mu_p)/s_p]
+\beta\widetilde p_i[(v_i-\mu_{\widetilde p})/s_{\widetilde p}
 -(v_i-\mu_p)/s_p].
\]
The first absolute sum is <=2(1+beta*M)*tau. For the second use
\[
|\mu_p-\mu_{\widetilde p}|\le M\tau,\quad
E_{\widetilde p}|v-\mu_{\widetilde p}|\le M/2,\quad
|s_p^{-1}-s_{\widetilde p}^{-1}|\le M^2\tau/2.
\]
The absolute-deviation bound follows from Var(v)<=M^2/4. The reciprocal bound follows by differentiating (1+x)^(-1/2). The second absolute sum is <=beta*(M+M^3/4)*tau; their sum is (7).

With v,g,c fixed, (1),(3),(6),(7) bound the gradient change by G[C Q_M+lambda C^3 K_M]*tau. Comparing through intermediate representations that remain in the common box gives
\[
e_{\rm parent}\le C(e+e_c+K_M\tau),                               (8)
\]
\[
d_{\rm parent}\le Cd+
G[(\beta C+\lambda C^3)e+\lambda C^3e_c+
(CQ_M+\lambda C^3K_M)\tau].                                       (9)
\]
These are finite, not asserted sharp, constants. TV is for the full joint row, not separate modality marginals. A law varying with w adds derivative terms and is outside this statement.

## 5. Finite DAG recursion

At each parent take maximum child value error e, maximum child gradient error d and reliable G, then apply (8),(9) in topological order. Reusing a shared child does not multiply a parent's total probability mass.
Node-specific fixed parameters may use their own C,K_M,Q_M. Between representations these constants must agree at each matched node; parameter perturbations need separate bounds.

If every root-to-leaf path has exactly H backups, parameters and G are common, tau=e_c=0 and leaf bounds are e0,d0, induction gives for H>=1
\[
e_H\le C^H e_0,\qquad
d_H\le C^H d_0+H G(\beta C+\lambda C^3)C^{H-1}e_0.                 (10)
\]
At H=0 use the leaf bounds. With unequal path depths, maximum depth cannot stand for every path's attenuation count; retain node recursion.
For the new bounded score exact leaf gradients lie in [-1,1], which (1) preserves, so G=1 applies. The old log objective can require a different gradient bound. This is neither an infinite-network result nor a training convergence rate.

## 6. Outward intervals and signed support gap

Suppose an existing P256 computation encloses the represented model's exact root value and gradients in I and J_j. With representation bounds e_root,d_root,j from (8),(9), target-model intervals are
\[
I+[-e_{\rm root},e_{\rm root}],\qquad
J_j+[-d_{\rm root,j},d_{\rm root,j}].
\]
The expansion and constants also need outward arithmetic in code. If P256 encloses an already exact Fraction row, no different quantized point law was selected; do not invent an extra TV quantization error.
The gradients still belong to one complete fixed P0, one point and one paid face. The robust infimum R=inf_P V_P can be nondifferentiable; this note does not give a gradient of R. Separately chosen worst rows do not automatically establish one feasible complete P0. A complete jointly feasible row collection chosen at one point and then frozen throughout the value and gradient calculation can define such a differentiable fixed P0, including under a rectangular law set. Incompatible shared parameters, reselection while w changes, and mixing a value and gradient from different laws are excluded.
The signed support bound also needs a valid robust lower L and that P0's value upper U0. Keep its U0-L inner slack. Gap22's K<=4 and Fraction width gates remain separate.

## 7. Implementation scope

The earlier score note provides e_leaf<=epsilon_w and d_leaf,j<=2epsilon_j+epsilon_w. Joint product-report L1 error can use the sum of modal L1 errors. These may enter the recursion only with reliable epsilon and complete normalized rows.
Unknown e,d,tau or fee error remains unknown. Proper scoring, visit-average moments and small numerical residuals do not establish future conditional calibration. An error already covered by a law set or numerical interval is not counted again.
This note implements no consumer and runs no experiment. A signed NDU root, complete P0/robust-L assembly, HIA multiword execution and natural-task quality remain separate work.

## Dependencies

Joint bounded score: 7cb2a800de3b789402b1c5af3ba2337e834d7c61; peer 7fc803b97530ab0e7f3bfc600146db502043102b; ROOT acceptance 61441b5a6fe817d4b08663300eed26d675891e80.
Full joint-law TV value bound: LAW_FEE_STABILITY_V1_ZH.md, 4da5a7e69274026bc977ce28d7eb73a9ea58af93.
Signed gap core: 6d19658ca45bbd01aa6d39288140ed7d2321f8a0; ROOT acceptance d1b0b3238f5fd66f281f12ae42bdff2e4132935a.

## V1 clarification record

V1 is retained as Git blob 2f003b190659b70f038cbe48cb7b714e1ec2ac71. Independent review identified an overstrong sentence about separately selected worst rows and requested an explicit differentiability convention. V2 makes only those two mathematical-scope clarifications plus its version label and this record; inequalities (1)–(10), constants and proof calculations are unchanged. In a rectangular feasible set, frozen compatible worst rows are allowed. No new experiment was performed.
