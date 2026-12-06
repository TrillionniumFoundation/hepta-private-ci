# Observable context, protected growth, and useful Cell messages

These are mathematical design criteria derived for the current audit. They are not claims that the repository already implements or empirically validates all of them.

## 1. Missing environment information cannot be repaired by editing weights

Suppose two environments occur with equal probability. Before its decision, the agent observes the same input and history in both, but the correct binary action is opposite. Any randomized policy based only on that observation has average success at most one half. If it chooses action 1 with probability p, its average success is `(p + (1-p))/2 = 1/2`.

The obstruction concerns the available information. It applies to BP, a closed-form weight update, arbitrary width, and an LLM-written weight program. A reliable environment bit raises the achievable success to one. If the observed bit flips independently with probability epsilon at most one half, the Bayes success is `1-epsilon`. If environment identity is inferred from history with posterior q, the Bayes success is `1/2 + E|q-1/2|`.

This motivates semantic environment identity, tool-schema versions, and a belief state in the Cell input. The primary [FedAgent analysis](https://fed-agent.github.io/) distinguishes observable task differences from hidden transition-law differences and studies the resulting failure under environment heterogeneity. It provides a relevant benchmark family, not a guarantee about every federated learning algorithm.

Use semantic environment identity rather than user identity. A user-specific gate can route to private memorized behavior without demonstrating cross-user learning. A useful transfer test freezes user B's examples before A's update and tests B with the same adopted candidate and compatible environmental meaning.

## 2. Protected feature growth can overcome a fixed-feature obstruction

Let a deployed model be `f0(x,e)`. Extend it as

`f1(x,e) = f0(x,e) + B [g(e) h(x,e)]`.

If `g(e)=0` throughout the protected environment domain, then `f1=f0` throughout that domain for every B. This preservation is structural; it does not depend on a finite list of successful evaluations or unused directions in the original feature matrix. On the active domain, B can be fitted analytically to residual targets when the new features have adequate rank.

Three conditions matter. The gate must use information available at deployment; it must be fixed or itself verified; and evaluation must measure generalization across new users and inputs rather than separation by sample IDs. If the same observable input requires conflicting targets, adding a deterministic function of that same input cannot remove the conflict.

For finite protected anchors, a more general RKHS construction uses the residual kernel

`k_perp(x,x') = k(x,x') - k(x,X0) K00^dagger k(X0,x')`.

For a positive-semidefinite joint kernel, this kernel vanishes at protected anchors X0. At new points X1, its Gram matrix is the Schur complement `G=K11-K10 K00^dagger K01`. With desired residuals R as output-by-example columns, the correction

`delta f(x) = R G^dagger k_perp(X1,x)`

matches new residuals exactly iff `R=R G^dagger G`, and preserves the anchor outputs. Near-zero eigenvalues make large edits necessary. Duplicate contradictory anchors keep the system infeasible. This finite-anchor construction is not a proof of preservation on unseen inputs, and a dense anchor Gram matrix has quadratic storage cost. Semantic gated features are often more practical for Cells.

DeepAFL is a separate, published way to change features through analytically fitted residual blocks. Its paper establishes a particular layerwise learning protocol, not unconditional retention of every old task. The digits study evaluates this representation-growth mechanism without adding a protected-domain gate.

## 3. Useful messages require conditional information

Let Y be the correct decision, X the receiver's own history, and M a sender's message. For Bayes-optimal classification, the increase in achievable success from using M is bounded by

`0 <= S*(X,M)-S*(X) <= E TV(P(Y|X,M), P(Y|X)) <= sqrt(I(Y;M|X)/2)`.

The first inequality follows because the receiver can ignore M. For each X,M, the change in the probability of the best label is at most the total variation distance. Jensen's inequality and Pinsker's inequality give the last bound, using natural logarithms.

Consequently, high message entropy, dense connectivity, or a visually complex graph does not establish useful cooperation. If `I(Y;M|X)=0`, the message cannot improve Bayes classification. A b-bit message carries at most `b log(2)` nats of conditional information, although that generic bound can be loose.

A finite learned receiver can benefit from a redundant re-encoding of information in X because it has limited computation. Such improvement is a computational assistance effect and does not contradict the Bayes information statement. Experiments must distinguish this from transmitting previously unavailable evidence.

Recommended causal comparisons keep calls, recipient parameters, and payload budgets matched: real message; message deleted but a matched computation retained; unrelated same-size payload; conditional permutation within comparable input/context strata; fixed graph; learned graph; best single model; and a centralized full-observation upper bound. Selection and graph training use only development data. Report all per-user, per-environment and per-seed outcomes, including accepted no-op candidates.

## 4. Federated analytic sums need compatible semantics

For one fixed feature function phi, squared-loss targets y, disjoint samples, and common weighting, the aggregate solution is

`W = (lambda I + sum_i Phi_i.T Phi_i)^(-1) sum_i Phi_i.T Y_i`.

Grouping the same records into different clients cannot change the exact-arithmetic answer. Lambda is applied once globally, not once per client. Event duplication changes the objective. Changing the feature extractor invalidates previously accumulated correlations unless they are recomputed or a valid transformation is supplied.

Therefore statistics should bind model family, feature map/version, tensor dimensions, label meaning, event set, weighting, and regularization convention. Floating-point order effects should be bounded and measured. Exact aggregation equivalence does not imply statistical privacy; the matrices can reveal information about small local datasets. It also does not establish tolerance to omitted, stale, or malicious contributions.

DeepAFL repeats this compatible aggregation after every residual update. Its representation therefore changes between rounds. Treating correlations from old and new representations as one interchangeable state breaks the equivalence even if every local matrix was honestly computed.

## 5. HIA and PoUW roles

HIA can encode a bounded edit program, check dimensions and preconditions, call a deterministic numerical kernel, account for resources, and bind a proposed change to the exact source model, runtime, and evaluation. These are concrete execution responsibilities. A language choice does not create missing observations, make arbitrary deep losses convex, or establish a circuit's predictive value.

Likewise, a reproducible edit and correct aggregation do not establish useful work. Useful work requires an accepted improvement on a separate frozen task distribution, with old-capability retention and actual consumer use. Weight edits, training work, evaluation work, and adoption are separate events whose identity and ancestry must agree.

The official [REA model-artifact documentation](https://github.com/morluto/rea/blob/main/docs/model-artifacts.md) makes a useful implementation distinction: metadata inspection does not interpret neural weights or run inference, and a header digest is not a commitment to all model bytes. An evidence-returning MCP interface is a useful design pattern; a neural weight editor still needs its own model-specific analysis and validation.
