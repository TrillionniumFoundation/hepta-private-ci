# A bounded objective for organizing Cells into Circuits

## What this supplies

This note defines a concrete optimization problem, valid representation-transport identities, an exact conditional implementation of local patches, and a finite-improvement theorem. It supplies a prospective design and mathematical conditions, not an implemented autonomous organizer, new native qualification, or evidence of an economic market. The preserved experiments demonstrate narrower numerical/execution properties and must keep their original outcomes.

The starting evidence is the [learning/withdrawal theory](LEARNING_AND_WITHDRAWAL_THEORY.md), [mathematical review](THEORY_REVIEW.md), and [physical Circuit results](../round2_circuit/README.md). In the latter, conditional execution removed actual child calls, but pooled remained the chosen quality/cost baseline. Shared-router evaluation reduced router forwards without establishing a latency advantage. A graph objective therefore needs measured task benefit and full execution cost; topology or head count alone is not a benefit.

## 1. Define a graph state and a task population before optimizing it

A state $G$ comprises a finite versioned directed graph, Cell parameters, encoders/translators, router rules, action/target units, host placement, and execution policy. Use a DAG, or a controller with an explicit finite per-request step/fuel cap. A cycle without a termination rule has no bounded inference-cost promise. The state also specifies cache reuse, batching, retries, serialization, logging, abstention, and error handling, because these affect outcomes or costs.

Freeze a distribution $\mathcal D$ of independent evaluation units $Z$. A unit is an entire source/task cluster, including all dependent translations or repeated calls and a fixed aggregation rule. It is not necessarily one request. Freeze a task mixture and reward $q_G(Z)\in[0,1]$ based on observed task outcomes, as well as the evaluation environment or its distribution. Output confidence, receipt count, token count, and graph size are not substitutes for this task reward. Paired evaluation requires comparable initial conditions; one arm must not alter the state or reveal answers used by the other arm.

For one cluster record actual CPU-seconds $c_G$, end-to-end seconds $t_G$, and communication bytes $b_G$. Their accounting includes the encoder/translator, router, genuinely evaluated heads, decision binding, persistence, message framing, retries, failed attempts, and the necessary result path. CPU and latency are separate quantities with separately declared coefficients; charging both is a chosen objective, not a claim that they are the same cost. Local pipe/journal bytes cannot be relabeled as measured network bytes. An unavailable cost measurement is unknown, not zero.

Choose nonnegative conversion coefficients $\alpha,\beta,\gamma$ and a fixed positive integer horizon $H$. These express engineering tradeoffs; calling them market prices requires separate evidence. Let $M_h(G)$ be the reserved resident memory/storage on host $h$, including required code, model, cache, and retained state, and let $\mu_h\geq0$ be its declared horizon charge. Define

\[
u_G(Z)=q_G(Z)-\alpha c_G(Z)-\beta t_G(Z)-\gamma b_G(Z),
\qquad
V(G)=H\mathbb E_{Z\sim\mathcal D}u_G(Z)-\sum_h\mu_hM_h(G).
\]

Relative to a fixed reference $G_0$, this is exactly independent expected task gain minus incremental inference/communication and capacity charges:

\[
V(G)-V(G_0)=H\mathbb E[q_G-q_{G_0}]
-H\mathbb E[\alpha\Delta c+\beta\Delta t+\gamma\Delta b]
-\sum_h\mu_h\Delta M_h.
\]

Feasibility additionally requires $M_h(G)\leq C_h$ for each host; native width/parameter/feature/output limits; valid edge schemas, units, and epochs; and enforceable request/communication/fuel budgets. Capacity is therefore not only a soft price. Uncertain peak allocation needs a real reservation or enforced cap, not an average-memory argument. A timeout or failed output is assigned its frozen task loss and charged incurred work; it cannot disappear from the sample. The current local research receipts do not assert that all such production quotas are enforced.

The fixed $H$ defines the optimization horizon. It does not let an operator claim that $H$ uses have happened. Demonstration acquisition, training, compilation, and verification are recorded separately as a nonnegative transition charge $A(G,G')$ in the same horizon utility units. A task-specific user-already-had-a-teacher incremental-cost view and a full demonstration-acquisition-cost view should both be retained when relevant. Reward accounting must use realized, authorized use, not a forecasted amortization denominator.

## 2. Which local proposals have a well-defined meaning?

For each state specify a finite neighborhood $\mathcal N(G)$ of proposals frozen before its validation data are inspected. Examples include a source append/withdrawal followed by a refit; one head edit; an explicit edge/route replacement; adding or removing a bounded specialist; changing a placement; sharing an identical pure router computation; and an explicitly versioned feature expansion. A structurally local edit can change many downstream decisions: validation must include its complete affected execution, not merely the edited head's training loss.

Proposals must be feasible and their parameters/routing/selection policy fixed before the validating clusters. A proposal can be trained on past observations, including previous development failures. Its new validation evidence must have the independence stated below. An exact execution-equivalence change, such as reuse of an immutable router result, preserves task scores under its purity/binding assumptions but still needs cost measurement. Compatibility checks and numerical equality do not authorize an owner switch or an effect.

Proposal computation can be decentralized; the improvement theorem still requires each accepted move to use the same current graph and global objective, including costs imposed on other nodes. Two proposals that separately improve an old state need not improve it jointly or fit its joint capacity. Serialize their acceptance, test the joint proposal, or prove the relevant independence/additivity and reserve combined capacity. Private node rewards need not equal this global objective, so autonomous maximization of private rewards has no convergence guarantee here. An actual distributed admission/currentness mechanism remains outside the theorem.

For an edit whose outputs equal the old outputs outside a verified activation region $R$, expected task benefit decomposes as $\Pr(R)\mathbb E[q_{G'}-q_G\mid R]$ when $\Pr(R)>0$. Static memory charges and routing overhead may still occur outside $R$ and must remain in $V$. A small activation region is not automatically worth its permanent cost. Conversely, protecting a domain by exact inactive-branch equality avoids having to infer its preservation from a finite retention panel.

## 3. Different encoder coordinates need an explicit transport

Suppose source $i$ supplies local row features $X_i\in\mathbb R^{n_i\times p_i}$, common-unit targets $Y_i\in\mathbb R^{n_i\times m}$, and a declared **linear** transport $T_i\in\mathbb R^{p_i\times p}$ such that its common features are $Z_i=X_iT_i$. Constant bias coordinates are included. An affine coordinate transformation can be represented this way only after the constant coordinates and their mapping are specified.

For local moments $G_i=X_i^TX_i$ and $B_i=X_i^TY_i$, the common moments are precisely

\[
\widetilde G_i=T_i^TG_iT_i\in\mathbb R^{p\times p},\qquad
\widetilde B_i=T_i^TB_i\in\mathbb R^{p\times m}.
\]

This follows by expanding $Z_i^TZ_i$ and $Z_i^TY_i$. The matrices may be summed only when the transported feature semantics, target/action order, units, weights, and common objective actually agree. Identical dimensions are insufficient. The current native merge API admits a shared contract and explicit action permutations; it does not implement arbitrary encoder transport. [Native contract](../../../codex-rs/hepta-neuron/src/head_learning_contract.rs)

With one common positive definite prior metric $\Lambda\succeq\lambda_0I$, $\lambda_0>0$, the common objective and solution are

\[
J(U)=\sum_i\|X_iT_iU-Y_i\|_F^2+
\operatorname{tr}[(U-U_0)^T\Lambda(U-U_0)],
\qquad
U=(\Lambda+\sum_i\widetilde G_i)^{-1}
(\Lambda U_0+\sum_i\widetilde B_i).
\]

The common prior appears once. Summing separately regularized local fits or adding one copy of the prior per submitter changes the problem.

The general metric and arbitrary transported moments in this section are mathematical extensions. The present native ridge compiler uses a scalar isotropic prior and a 64-feature learning contract; this note does not claim a new native transport or general-metric compiler has been implemented.

### A coordinate change also changes the regularizer

If a local coefficient matrix is $\Theta_i=T_iU$, its original penalty transforms as

\[
\lambda_i\|\Theta_i-\Theta_{i0}\|_F^2
=\lambda_i\operatorname{tr}(U^TT_i^TT_iU)
-2\lambda_i\operatorname{tr}(U^TT_i^T\Theta_{i0})+\text{constant}.
\]

If $\Theta_{i0}=T_iU_0$, this is $\lambda_i\|T_i(U-U_0)\|_F^2$, with metric $\lambda_iT_i^TT_i$. For a square invertible transport, preserving ordinary isotropic ridge under the same lambda requires $T_i^TT_i=I$. If $T_i^TT_i=cI$ for $c>0$, the common isotropic coefficient must instead be $c\lambda_i$. A rectangular matrix with orthonormal columns preserves the norm on its represented subspace, but restricts the local hypothesis class to $\operatorname{range}(T_i)$; it is not an equivalence to all local heads. A rank-deficient transport produces a singular induced metric. An added common positive definite prior then defines an additional regularization choice, not mere relabeling of coordinates.

When a local prior is outside the transport range, retain the displayed linear term or explicitly project it with the correct metric; do not silently invent a common prior. The tiny exact-rational example verifies that a nonorthogonal diagonal transport reproduces the original fitted predictions with the transformed metric, while naively retaining $\lambda I$ changes them.

### Paired anchors identify a transport only under rank and model assumptions

Given paired anchor matrices $A_i\in\mathbb R^{k\times p_i}$ and $C\in\mathbb R^{k\times p}$, exact fitting requires $A_iT_i=C$. If a solution exists, all solutions are

\[
T_i=A_i^\dagger C+(I-A_i^\dagger A_i)K,
\qquad K\in\mathbb R^{p_i\times p}.
\]

A unique solution requires full column rank of $A_i$. Otherwise, agreement on anchors leaves arbitrary transport choices on their orthogonal complement. Under an additional bound $\|\Delta T_i\|_2\leq r$, a local row $x$ has ambiguity at most $r\|x_\perp\|_2$, with $x_\perp$ outside the anchor row space. Even full rank only identifies an assumed global linear mapping; it does not prove that arbitrary nonlinear language-model latent spaces have such a mapping. For fixed full-rank anchors and target perturbation $E$, least-squares transport perturbation is bounded by $\|A_i^\dagger\|_2\|E\|_2$, exposing conditioning rather than eliminating it.

For approximate transport, write actual common rows as $Z_i=\widehat Z_i+E_i$, $\widehat Z_i=X_iT_i$. Then

\[
\Delta G_i=\widehat Z_i^TE_i+E_i^T\widehat Z_i+E_i^TE_i,
\quad \Delta B_i=E_i^TY_i,
\]
\[
\|\Delta G_i\|_2\leq2\|\widehat Z_i\|_2\|E_i\|_2+\|E_i\|_2^2,
\qquad \|\Delta B_i\|_F\leq\|E_i\|_2\|Y_i\|_F.
\]

With the same fixed common prior, let $\widehat U$ fit transported rows and $U_*$ fit actual common rows. Writing $M_* = \Lambda+\sum_i Z_i^TZ_i$, subtraction of the normal equations yields

\[
U_*-\widehat U=M_*^{-1}\left[\sum_i\Delta B_i-
\left(\sum_i\Delta G_i\right)\widehat U\right],
\quad
\|U_*-\widehat U\|_F\leq
\frac{\|\sum_i\Delta B_i\|_F+\|\sum_i\Delta G_i\|_2\|\widehat U\|_F}{\lambda_0}.
\]

At inference, if the actual row is $z=\widehat z+e$, then
$\|zU_*-\widehat z\widehat U\|_2\leq\|z\|_2\|U_*-\widehat U\|_F+\|e\|_2\|\widehat U\|_2$.
These bounds require error control on the population/domain in question; finite paired anchors do not supply that control elsewhere.

There is a further numerical distinction: quantizing $X_iT_i$ row by row before native learning need not yield moments equal to $T_i^TG_iT_i$. Exact native moment transport requires preservation of the Q24 lattice and admitted ranges, or recomputation from the transported, quantized rows. For example, multiplying the one-integer-unit Q24 row by one half gives an exact Q48 Gram value of one quarter of a stored moment unit, whereas rounding that feature with ties away from zero gives a Gram of one full unit. Floating transports therefore need an explicit quantization/error contract as well as semantic calibration.

## 4. A direct dense patch can be factored into conditional execution

For the V4 gate $h\in\{0,e_1,\ldots,e_m\}$ and $g=\sum h\in\{0,1\}$, the action function is

\[
f_{new}(x)=(1-g(x))f_{old}(x)+h(x)
=(1-g(x))f_{old}(x)+g(x)h(x).
\]

A conditional operator implements this by first obtaining the declared gate, returning the exact one-hot target on $g=1$, and otherwise executing the old head. Its value/uncertainty outputs use V4's same zero active target. Assuming valid bindings, pure unchanged old execution, and the exact gate relation, it produces the same numerical score fields as the dense cancellation construction. It need not execute the old head on an active patch. Equality of score fields does not identify the different heads' action digests or transfer their authority.

The inputs needed for a single factored operator are $(\phi,h,g)$, with no duplicated $g\phi$ block. A native implementation may need explicit feature views or zero lifting to satisfy each head's schema; that adaptation and gate construction must be counted. This is an implementation theorem, not a claim that the present native evaluator automatically compiles this factorization.

Repeatedly flattening the dense construction instead obeys, for fixed action width $m$,

\[
d_{t+1}=2d_t+m+1,\qquad
d_t=2^t(d_0+m+1)-(m+1).
\]

For $d_0=64,m=8$, the widths are $64,137,283,575,1159,2327,4663$. The sixth such expansion exceeds the native 4096-input head limit; the parameter-count limit must independently pass. The present 137-feature, ten-output-row patch performs 1,370 feature-weight products per full head call versus the original 640. Directly constructing weights avoids its regression solve, but does not itself lower dense inference arithmetic. [Native limits and row loop](../../../codex-rs/hepta-neuron/src/cell_head.rs)

A factored graph can store one bounded gate/target node per patch and reuse the old graph. For a priority chain, newest matching patch wins; earlier patches run only if all higher-priority gates are zero. Storage of separate rules can grow linearly instead of duplicating the full feature map, but gate search and communication can still grow with the number of rules. A shared flat feature array containing every gate would itself grow, and remains subject to its own cap. No constant latency, memory, or representation-capacity claim follows.

Overlap needs an explicit policy. With disjoint verified activation regions, every old patch is unaffected by the others outside the new region. With priority, a later patch can replace earlier behavior on their intersection. With the V3/V4 exclusive-match rule, multiple matches cause fallback, and changing the phrase table can change which inputs are ambiguous. Neither priority nor fallback proves semantic correctness. Router work, all gates examined, binding/hash computation, journal synchronization, loading, and messages remain in actual cost even when a child is omitted. The conditional property is a bounded modular construction, not evidence of unlimited self-improvement.

## 5. Finite improvement under a fixed objective

**Assumptions.** Fix $\mathcal D$, $H$, cost coefficients, resource limits, numerical semantics, and candidate-state definitions for one design epoch. Let feasible states have $V(G)\leq V_{max}<\infty$. Require each accepted transition to have a known nonnegative charge $A(G,G')$ and satisfy, for a fixed $\eta>0$,

\[
V(G')-V(G)-A(G,G')\geq\eta.
\]

**Conclusion.** After $N$ accepted transitions,

\[
V(G_N)\geq V(G_0)+N\eta+\sum_{t=0}^{N-1}A(G_t,G_{t+1}),
\qquad
N\leq\left\lfloor\frac{V_{max}-V(G_0)}{\eta}\right\rfloor.
\]

**Proof.** Sum the accepted inequalities; intermediate values telescope. The upper bound on $V$ gives the displayed result. In particular, an accepted cycle back to the same complete state is impossible. If the feasible state set $\mathcal F$ is finite, there are also at most $|\mathcal F|-1$ transitions. For a finite set, strict positive improvement without a fixed $\eta$ already precludes cycles. For continuously valued states, strict improvement alone can approach a limit through infinitely many steps; the positive margin is essential to the stated general finite bound.

Finite accepted transitions does not by itself imply that a useful final state will be found. If an exhaustive final search tests every feasible member of $\mathcal N(G_*)$ with exact values and none satisfies the rule, $G_*$ is locally stable at threshold $\eta$, including transition cost. It need not be globally optimal: two coordinated edits can help although each single edit fails. If the search omits a neighbor or stops because evidence is inconclusive, report that limit rather than a local-optimum claim. A positive retention constraint can further restrict the feasible neighborhood; this theorem does not manufacture pointwise nonregression from average utility.

The tiny check enumerates an explicitly hypothetical capacity-constrained state graph and verifies the telescoping inequality. Its artificial quality/cost numbers are labeled as mathematical examples, not measurements of Hepta or independent users.

## 6. Adaptive proposal selection needs a lifetime error budget

Let round $t=1,2,\ldots$ count **every new validation look**, not only accepted updates. Conditional on all previous information $\mathcal H_t$, freeze the current state, $K_t\geq1$ candidates, and each look's sample size. Then obtain fresh iid clusters from the same $\mathcal D$, independent of the frozen proposals conditional on $\mathcal H_t$. Dependence among candidates' evaluations on the same cluster is allowed; independence across the sampled clusters is the required assumption. Shared host interference or task dependence must be covered by the clustering/design, not assumed away.

For candidate $j$, form its paired gain per sampled cluster,

\[
D_{tji}=H(u_{G_{tj}}(Z_i)-u_{G_t}(Z_i))
-\sum_h\mu_h[M_h(G_{tj})-M_h(G_t)].
\]

Its conditional mean is $\Delta_{tj}=V(G_{tj})-V(G_t)$. Assume a bound $D_{tji}\in[-b_{tj},b_{tj}]$ known before observing this sample. Hard task/time/byte/capacity limits can supply such a bound; observed extrema alone cannot. The deterministic capacity term may equivalently be subtracted outside the interval calculation.

Fix a total error budget $\delta\in(0,1)$ once and allocate

\[
\delta_t=\frac{\delta}{t(t+1)},\qquad
\alpha_{tj}=\frac{\delta_t}{K_t},\qquad
r_{tj}=b_{tj}\sqrt{\frac{2\log(2/\alpha_{tj})}{n_{tj}}}.
\]

For bounded iid variables, the two-sided exponential bound gives
$\Pr(|\overline D_{tj}-\Delta_{tj}|>r_{tj}\mid\mathcal H_t)\leq\alpha_{tj}$.
The range is $2b_{tj}$, explaining the factor 2 inside the square root. The sum over all candidates in a round is at most $\delta_t$ even when $K_t$ is chosen from the past. Taking expectation and a union bound over rounds gives total failure probability at most $\sum_t\delta_t=\delta$; no independence between rounds is needed for this union step.

Accept only if

\[
\overline D_{tj}-r_{tj}-A(G_t,G_{tj})\geq\eta.
\]

On the simultaneous event of probability at least $1-\delta$, every acceptance obeys the exact improvement inequality, so the finite-improvement conclusion applies to the entire adaptive sequence. Candidate construction can depend on previous rounds; it cannot use its current validating labels before being frozen. Repeated peeks at the same sample require a separate valid allocation to every look or a valid time-uniform procedure. Merely increasing $t$ while reusing a holdout to design new candidates does not restore the conditional iid assumption. Restarting each new epoch at the full original delta also loses the lifetime guarantee; epochs need a summable share of the total budget.

For an approximate local-stability statement, perform a final exhaustive neighbor audit with simultaneous **two-sided** radii at most $\varepsilon/2$. If all neighbors are rejected because their lower net bounds are below $\eta$, then every neighbor has true net gain below $\eta+\varepsilon$ on the same event. This follows by adding at most twice the radius. Without the exhaustive audit and small radii, no such conclusion follows from `NoUpdate`. Additional retention populations or safety endpoints need their own allocated shares of delta or an exact structural guarantee; they cannot reuse the whole budget silently.

Zero observed retention failures is not a distribution-free proof of zero future failure probability. For iid Bernoulli failures, observing zero in $n$ trials yields the one-sided upper bound $1-\alpha^{1/n}$ at level $1-\alpha$, from $\Pr(0\text{ failures})=(1-p)^n$. This remains positive for finite $n$. Source clusters with dependent examples must be analyzed at an appropriate unit, not counted as independent trials.

The preserved V1–V4 panels were operator-controlled method development and were not collected under this prospective lifetime procedure. This theorem therefore cannot be attached retrospectively as their population-valid confidence certificate. It also does not establish the existence of new independent users, a tunnel, production cost completeness, or reward authorization.

## 7. Why a larger network need not become a better model

There is a limited monotonicity statement: if a new library leaves every old graph feasible, with exactly the same distribution, execution costs, and objective, then its **best attainable** objective cannot be worse because the old feasible set is included in the new one. The optimum may remain equal, and a proposal/selection algorithm need not find it. Mandatory new routing/storage overhead can even invalidate that set-inclusion premise. More contributors can supply duplicate observations, irrelevant tasks, conflicting units, or additional coordination cost.

For a fixed representation and finite second-moment target, every square-integrable predictor using only that representation satisfies

\[
\mathbb E\|Y-f(\phi(X))\|_2^2=
\mathbb E\|Y-\mathbb E[Y\mid\phi(X)]\|_2^2+
\mathbb E\|\mathbb E[Y\mid\phi(X)]-f(\phi(X))\|_2^2.
\]

The cross term vanishes by conditional expectation. More Cells or nonlinear gates operating only on the same $\phi$ cannot remove the first term. A new gate or encoder can refine the available information, but its usefulness requires task-relevant evidence; a phrase map implements only the distinctions encoded in its features and targets. Independent useful observations can help estimate a supported function class; user count alone supplies neither independence nor new distinguishable information.

Distribution drift, new tasks, a changed encoder, changing resource prices, or a new host cost model changes $V$. The fixed-objective stability theorem then applies only within a newly specified epoch, with appropriately reserved validation risk. It cannot establish indefinite improvement in an open-ended changing environment, nor foundational representations from a bounded family of heads.

## 8. Numerical, statistical, and authority claims remain separate

| Evidence or condition | What it supports | What it does not supply |
| --- | --- | --- |
| Exact moments and a reproducible refit | The declared numerical objective and its retained-source reconstruction | Truth, distinctness, or permission of the supplied observations |
| Native score/eager-lazy equality | The specified arithmetic or execution equivalence under valid bindings | Better task decisions, semantic gate correctness, or faster end-to-end service |
| Fresh clustered paired gains with the prospective bound | A conditional population-average utility statement for the frozen objective | Pointwise universal improvement, truthful self-reported costs, or ownership |
| Owner-controlled version/currentness and authorized activation | A particular permitted state transition | Statistical useful work or eligibility for a reward without its own rules |

Source-content records and deterministic numerical identities support review of the represented artifacts. Their existence does not turn a submitted source into an authenticated independent user, grant an owner epoch transition, or authorize settlement. The unresolved representation, population, deployment, and economic requirements should remain explicit while the bounded numerical and execution results are used on their own terms.
