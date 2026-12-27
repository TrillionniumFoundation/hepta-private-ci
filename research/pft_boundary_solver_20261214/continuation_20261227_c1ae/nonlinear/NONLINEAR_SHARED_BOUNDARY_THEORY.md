# Nonlinear shared boundary solving in the PFT adapter family

Research date: 2026-12-27. This advances the remaining nonlinear-domain obligation in PFT-10; it is not unrestricted foundation-model recovery. The full-model/multistep scope of PFT-10 remains open.

## 1. Source binding and variable types

The authoritative current PFT manuscript is `A Parameter Field Theory of LLMs` in `TrillionniumFoundation/hepta-papers`, branch `journal/jmlr`, revision `da4625531ec6f317aaf05e4e8b8f50040b47a3b4`. Both `Makefile` and `REPRODUCE` select `source/main.tex`; the 75-byte `JMLR.tex` is a compatibility entry that inputs `main`. The inspected sections 02 and 05 therefore belong to the current authoritative manuscript. Its state is

\[
X_k=(\mathcal U_k,M_k,\mathcal C_k),\quad
X_{k+1}=\Psi_k(X_k,\mathcal T_k,\xi_{k+1}),\quad
Y_k^h=[H_k(X_k)-H_k(\bar x_k)]/\sqrt h.
\]

The initial training state is a checkpoint plus optimizer memory/context, not a token prompt. A prompt/answer pair defines a terminal loss such as `Phi(U,M,C)=loss(F_U(prompt),answer)`, or an observation row of a prespecified field `H`. It does not specify the unknown weight tensor or the whole backward value function.

The earlier boundary report at revision `5390d01b0c923d4013cc1472cc56680242a974d5` covers ridge heads, linear control reachability, coefficient perturbations, conditional boundary potentials, and path-law residual bounds. The Dec22 `shared_field_generalization_0bf8_v1/theory` continuation adds fixed-feature softmax, covariance/retention and optimizer-value residual results. This note instead supplies a **whole-parameter-ball curvature bound and a convergent nonlinear boundary solve when both tanh-adapter factors vary**. It makes no novelty claim for general Newton convergence or elementary differential calculus.

## 2. Exact nonlinear observation and intervention

Freeze the backbone, context panels, vocabulary groups, reference losses, current full optimizer state, and post-edit memory rule. Use the paper's group-logit model

\[
a_\theta(z)=V\tanh(Uz)+b,\qquad z=(f(c),1),
\]

where `U` contains the first-layer bias, `V` is the output matrix, and `b` is the output bias. Let `m` be hidden width and `g` group count. The exact full-vocabulary loss is

\[
\ell(\theta;c,y)=\log\sum_{j=1}^g e^{M_j(c)+a_{\theta,j}(z)}
 -z_y^0(c)-a_{\theta,g(y)}(z),\quad
M_j(c)=\log\sum_{v\in\mathcal G_j}e^{z_v^0(c)}.
\]

Worker `i` owns a fixed panel and mean loss `H_i(theta)`. The joint map is `F(theta)=(H_1(theta),...,H_r(theta))`; every row acts on the same shared parameter tensor. A bounded intervention uses a **fixed** matrix `B` with orthonormal columns:

\[
\theta(\alpha)=\theta_0+sB\alpha,\qquad
\mathcal F(\alpha)=c_F F(\theta_0+sB\alpha)+d_F.
\]

For a physical unnormalized edit, `s=c_F=1`. For the original one-step action after a fixed mean-optimizer proposal, `s=h sqrt(h)` and `c_F=1/sqrt(h)`, giving field Jacobian `h J_H B`. A nonorthogonal full-rank basis can first be whitened in physical metric `B^T B`.

This is a frozen nonlinear terminal map. Random future optimizer steps, changing features, topology surgery, or state-dependent stopping need separate transition/domain bounds. The original momentum update can keep its declared post-proposal memory fixed while the stated intervention changes parameters; another memory treatment must be explicitly bound.

The numerical problem here is `mathcal F(alpha)=target`. It is a nonlinear boundary edit constructed from the paper's observation family, not a complete solve of the PFT FBSDE or recovery of its backward martingale coefficient.

## 3. A computable Hessian bound over a whole parameter ball

Use the Euclidean/Frobenius norm on concatenated `(U,V,b)`. On `||theta-theta_0||<=R`, set

\[
V_R=\|V_0\|_{op}+R,\quad Z=\|z\|_2,\quad
c_2=\sup_x|\tanh''x|=4/(3\sqrt3),
\]

\[
A_R(z)^2=m+V_R^2Z^2+1,\qquad B_R(z)=Z+c_2V_RZ^2.
\]

### Proposition 1: logit and token-loss curvature

Every point of that ball satisfies

\[
\|Da_\theta(z)\|_{op}\le A_R(z),\qquad
\|D^2a_\theta(z)[u,v]\|_2\le B_R(z)\|u\|_2\|v\|_2,
\]

\[
\|D^2\ell(\theta;c,y)\|_{op}\le
L_R(z):=\tfrac12 A_R(z)^2+\sqrt2B_R(z).
\]

**Proof.** Write `t=tanh(Uz)` and split a direction into `(delta U,delta V,delta b)`. Then

\[
Da[\delta]=\delta Vt+V\operatorname{diag}(\tanh'(Uz))\delta Uz+\delta b.
\]

The inequalities `||t||<=sqrt(m)` and `|tanh'|<=1`, followed by Cauchy-Schwarz over the three parameter blocks, prove the `A_R` bound. The second derivative is

\[
D^2a[\delta,\epsilon]=\delta V D_t\epsilon Uz+\epsilon V D_t\delta Uz
+V\operatorname{diag}(\tanh''(Uz))(\delta Uz\odot\epsilon Uz).
\]

The first two terms together are at most
`Z (||delta V|| ||epsilon U||+||epsilon V|| ||delta U||)`.
The two-block swap matrix has norm one, so this is bounded by
`Z ||delta|| ||epsilon||`. The last term is bounded by
`c_2 V_R Z^2 ||delta|| ||epsilon||`.

For `p=softmax(M+a)`,

\[
D^2\ell[u,v]=(Da[u])^T(\operatorname{diag}p-pp^T)Da[v]
+(p-e_{g(y)})^TD^2a[u,v].
\]

The categorical covariance has operator norm at most `1/2`, while
`||p-e_j||<=sqrt(2)`. These prove the claim. The curvature bound holds on the full ball; finitely many Hessian-vector probes are not substituted for it.

### Corollary 1: joint-field Lipschitz constant

Let `L_i(R)` be panel `i`'s mean of `L_R(z)` under nonnegative weights summing to one. Then

\[
\|DF(\theta)-DF(\widetilde\theta)\|_{op}
\le L_F(R)\|\theta-\widetilde\theta\|_2,\qquad
L_F(R)=\Big(\sum_iL_i(R)^2\Big)^{1/2}.
\]

Bound each row of the difference and then its Frobenius norm. For the coordinate map on `||alpha||<=R_alpha`, use physical radius `R=s R_alpha` and

\[
L_\alpha=|c_F|s^2L_F(sR_\alpha).
\]

In original one-step PFT units this equals `h^(5/2)L_F(h sqrt(h)R_alpha)`. Field normalization must propagate into both Jacobian and curvature. The bound is conservative; valid preactivation interval bounds on the same ball could tighten it.

## 4. Local nonlinear simultaneous reachability

Let `mathcal F: R^d -> R^r` be continuously differentiable on a closed ball of radius `R_alpha` around zero. Its Jacobian is `L`-Lipschitz there. Suppose `sigma_0=sigma_min(D mathcal F(0))>0`, where this is the smallest **row** singular value, so `r<=d` and the Jacobian has full row rank.

Fix target `t` and initial residual `r_0=t-mathcal F(0)`. Choose

\[
0<\sigma\le\sigma_0-LR_\alpha,\qquad
q=\frac{L\|r_0\|}{2\sigma^2}<1,
\qquad \frac{\|r_0\|}{\sigma(1-q)}<R_\alpha.
\]

### Theorem 1: exact nonlinear field-dimensional solve

Starting at `alpha_0=0`, compute

\[
K_k=D\mathcal F(\alpha_k),\quad
\delta_k=K_k^T(K_kK_k^T)^{-1}r_k,\quad
\alpha_{k+1}=\alpha_k+\delta_k.
\]

Then every iterate stays in the ball, each field solve is invertible, and the iterates converge to `alpha_*` satisfying `mathcal F(alpha_*)=t`. Specifically,

\[
\|r_{k+1}\|\le\frac L{2\sigma^2}\|r_k\|^2,
\qquad \|r_k\|\le\|r_0\|q^{2^k-1},
\]

\[
\sum_{k\ge0}\|\delta_k\|
\le\frac{\|r_0\|}{\sigma(1-q)}.
\]

**Proof.** Weyl's inequality gives `sigma_min(K)>=sigma` throughout the ball. The right pseudoinverse has norm at most `1/sigma`, and `K_k delta_k=r_k`. The integral Taylor remainder is bounded by `L||delta_k||^2/2`, giving the residual inequality. Induction gives the doubly exponential sequence. Since `2^k-1>=k`, summing its geometric upper bound yields the movement bound. Each partial movement is strictly within the declared ball, so these estimates remain valid inductively. Finite total movement makes the sequence Cauchy; continuity and vanishing residual give exact boundary equality.

This proves a nearby shared nonlinear edit exists and the procedure converges. It does not assert global weight uniqueness or a global minimum-energy solution. Each step minimizes norm for its current linearized boundary; the nonlinear path need not minimize total edit energy.

The matrix factorization is `r by r`, but each Jacobian row still lives in the admitted parameter coordinates. The result uses a sequence of direct boundary solves, derivatives, and actual forward evaluations; it is not a universal one-step formula.

## 5. Numerical, observation, and stale-reference error

At an actual iterate, suppose the reported quantities `Khat,rhat` and numerical correction satisfy

\[
\|\widehat K\delta-\widehat r\|\le\epsilon_s,\quad
\|\widehat K-K\|\le\epsilon_J,\quad
\|\widehat r-r\|\le\epsilon_r.
\]

### Proposition 2: a true nonlinear residual bound

If the whole segment remains inside the valid ball, then

\[
\|t-\mathcal F(\alpha+\delta)\|
\le\epsilon_r+\epsilon_s+\epsilon_J\|\delta\|+\frac L2\|\delta\|^2.
\]

For a damped step `eta delta`, `0<=eta<=1`, a valid bound is

\[
(1-\eta)\|r\|+\eta(\epsilon_r+\epsilon_s+\epsilon_J\|\delta\|)
+\frac L2\eta^2\|\delta\|^2.
\]

**Proof.** Split `r-K delta` as
`(r-rhat)+(rhat-Khat delta)+(Khat-K)delta`, then add the integral Taylor remainder. Damping also retains `(1-eta)r`.

If panel `i` used stale coordinates `alpha_i`, its additional Jacobian error is at most `L_i||alpha_i-alpha||`. A valid observation Lipschitz bound controls its stale field error. Stack row bounds in Euclidean norm. A different optimizer-memory/context epoch is not just a coordinate displacement unless a state-to-observation bound and transport are supplied; incompatible snapshots must be rejected.

Nonzero errors create a residual floor. Statistical bounds must hold simultaneously across selected iterates; repeated unadjusted pointwise intervals do not create a pathwise bound. The theorem in section 4 is real-arithmetic mathematics; binary64 residual reports require the extra numerical terms rather than pretending exact floating equality.

## 6. A decentralized field solve requires cross-worker information

This subsection concerns **row partitioning of observations/panels**: the same admitted shared parameters are seen by different workers, and the joint Jacobian is `K=[K_1;...;K_q]`. In this layout, `KK^T` has blocks `K_i K_j^T`. The off-diagonal cross-worker blocks are not generally recoverable from each worker's local field Gram. This claim is not about column partitioning of parameters.

**Indistinguishable-message counterexample.** One world has `K_1=(1,0), K_2=(0,1)`; another has `K_1=(1,0), K_2=(0,-1)`. Each local field Gram equals one in both worlds. With residual targets `(1,1)`, the unique shared corrections are `(1,1)` and `(1,-1)`. Messages carrying only local field Grams and residuals coincide, so cannot determine the shared correction in both worlds. In this example the global field Gram also happens to coincide; the missing orientation enters reconstruction `K^T v`. A second example `K_2=(cos(phi),sin(phi))` keeps each local Gram equal to one while varying the cross block by `cos(phi)`, so even the field system can differ.

Two valid implementations are:

1. **Small fixed intervention basis.** Each worker sends `K_i=J_i B` in common coordinates. Assemble the complete reduced Jacobian and its cross blocks. The derivative payload is proportional to `sum_i r_i*d`; the raw panels can remain local.
2. **Matrix-free global field solve.** Split a field vector into `v_i`; compute `d=sum_i K_i^T v_i`, then have each worker return `K_i d`. This is exactly `KK^T v`. Each application needs a shared-coordinate reduction/broadcast or equivalent all-reduce, plus JVP/VJP work.

Non-IID panels preserve these algebraic identities. They change rank, conditioning, target compatibility and estimation error. Derivative formation, cross-worker messages, solves, verification and real replay must all enter the efficiency comparison.

For **column partitioning of parameters**, the same observation rows are evaluated against disjoint parameter blocks and `K=[K^(1),...,K^(q)]`. Here the field Gram is exactly additive:

\[
KK^T=\sum_{j=1}^qK^{(j)}K^{(j)T}.
\]

After the shared field solve returns `v`, each parameter owner can reconstruct its own correction as `delta^(j)=K^(j)T v`. This is valid algebraic aggregation in common observation coordinates. It does not conflict with the row-partition counterexamples. Likewise, row-partitioned quadratic regression has additive **parameter** normal matrices `K^T K=sum_i K_i^T K_i`; that familiar ridge identity remains valid. Vocabulary or feature ownership must be classified by the actual derivative layout, not by the word “partition”: a vocabulary-owned parameter head may admit a column split while its normalized softmax still requires the usual cross-owner normalization reductions. No result in this section negates the already established ridge or vocabulary-partition identities.

## 7. Completion scope

These propositions close a mathematical curvature/local-convergence obligation for the declared frozen-feature tanh adapter and parameter ball. Qualification should check the full-vocabulary identity, independent directional derivatives, actual nonlinear residual versus the analytic bound, shared-operator parity, and refusal of rank/domain-invalid inputs.

They do not provide a sufficiently rich representation, novel-task generalization, useful NDU targets, trustworthy donor labels, physical fault tolerance, or complete cost advantage. Retaining a panel's average loss preserves that coordinate only, not every old task or decoded output. Existing held-out failures remain part of the evidence.

The HIA implementation target is concrete: evaluate the declared nonlinear adapter, obtain/consume Jacobian or JVP/VJP arrays, accumulate the shared operator in fixed units, solve with numerical residual checks, and replay the true nonlinear edit. The language cannot turn the local theorem into a global one or create information absent from the observations.
