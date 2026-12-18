# Strict joint-law NDU: implementation derivation

## Sources and incremental scope

This is an application of existing finite recursive-utility results, not a new general NDU theorem.
The first frontier is [`1d09b070`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1d09b070c5e15400890483171d53275154f5d289/experiments/multimodal_output_portfolio/control_20261214):
`MONOTONE_NDU_RECURSION_ZH.md` gives the monotone `c+d CE` operator and its derivatives;
`MONOTONE_CE_REPORT_ZH.md` records the prior 528 single-step differences.
The second frontier is [`1623d7d5`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1623d7d57460810f42101669b00e70ed435f0f16/experiments/multimodal_output_portfolio/control):
`recursive_ndu/LAW_GRADIENT_ZH.md` already derives law, risk, discount and shared-parameter adjoints;
`recursive_ndu/RECURSIVE_ADJOINT_ZH.md` distinguishes risk sensitivity from physical occupancy;
`continuation_20261217/CONTROL_ERROR_CHAIN_ZH.md` supplies the finite model-error chain.
Its `RECURSIVE_ADJOINT_MATCHED_STEP_ZH.md` concerns a different H=2 polynomial profile and two retained proposals.

The new experiment implements H=4, 16 states and a shared 581-parameter policy under varying state-risk and discount.
It verifies the strict joint-law semantics and applies the existing error/adjoint reasoning.
Training outcomes and unfavorable cases belong to the actual execution records, not this derivation.

## Exact conditional objective

At remaining depth h and state s, freeze risk rho>=0, discount 0<d<=1, physical transition P and prices.
The budget state retains at most h refinements plus the final emission reserve.
Let g(s) be terminal task utility minus the emission fee. Define branch payoffs

\[
x_{stop}=g(s),\qquad x_{a,s'}=-c_a+d_{h,s}V_{h-1}(s'),\qquad V_0=g.
\]

The policy objective is CE of the complete joint probabilities pi(stop) and pi(a)P(s'|s,a):

\[
V_h^\pi(s)=-\rho_{h,s}^{-1}\log\left[
\pi_{stop}e^{-\rho g(s)}+\sum_{a,s'}\pi_aP_{a,s'}e^{-\rho x_{a,s'}}\right].
\]

At rho=0 use the conditional expectation limit. The algebraically identical factorization is

\[
Q_{stop}=g(s),\quad Q_a=-c_a+d\,CE_{\rho d,P_a}(V_{h-1}),\quad V_h=CE_{\rho,\pi}(Q).
\]

Thus the environment risk is rho*d. Using rho at both layers with d!=1 changes the objective.
Changing risk/discount along a path also prevents generic replacement by one terminal exponential moment.

## Policy gradient and physical accounting

Let beta(a,s') be P tilted by exp(-rho*d*V_next), and alpha(a) be pi tilted by exp(-rho*Q).
The exact continuation Jacobian and softmax-logit derivative are

\[
J_h(s,s')=d_{h,s}\sum_{a\ne stop}\alpha_h(s,a)\beta_h(s,a,s'),\qquad
\partial_{\ell_a}V_h=(\pi_a-\alpha_a)/\rho.
\]

At zero risk, the second expression is pi_a*(Q_a-E_pi Q). Initialize lambda_H at the initial-state law;
propagate lambda_(h-1)=lambda_h J_h and accumulate lambda_h times every local logit derivative through the shared network.
Risk and discount tables are frozen; this experiment trains only the policy.
Physical occupancy instead propagates omega_(h-1)(s')=sum omega_h(s)pi_a P(a,s,s').
Work, stopping and quality probabilities use omega, never lambda. Discount does not refund compute.

## Finite optimality and error application

Each conditional CE is increasing and cannot exceed its largest action value, so a deterministic maximizing action exists.
Backward maximization gives the exact oracle within this finite model and its declared action/budget class.
It does not prove global optimality of shared neural parameter training or real generation dynamics.

With identical action masks and terminal contract, the fixed-policy and optimality operators are
dbar_h-Lipschitz in continuation, where dbar_h=max_(s,a) d_h(s,a)<=1.
For terminal value error delta and Bellman residual epsilon_h, induction of e_h<=epsilon_h+dbar_h e_(h-1) gives

\[
e_H\le\delta\prod_{k=1}^H\bar d_k+
\sum_{j=1}^H\epsilon_j\prod_{k=j+1}^H\bar d_k.
\]

For a policy whose action CE is at most g_h below the approximate maximal action value, its loss is bounded by
2*delta*product(dbar)+sum_j(2*epsilon_j+g_j)*product_(k>j)(dbar_k).
These are uniform finite-model bounds. Samples alone do not establish them; altered budget masks are outside their scope.
For law error TV<=q and a payoff range R, the prior sharp one-step bound is log(1+q*(exp(rho*R)-1))/rho.

## Independent reproducibility

Run `python verify_tree.py` from this directory; it writes `TREE_VERIFICATION.json` with source hashes.
The Decimal-only `verification_oracle.py` has no import-time runs or output writes.
The verifier evaluates <=3-step two-state trees, embedded as states 0 and 15; four refinements share one law and price.
It enumerates 276 complete binary history-policy trees, compares random and optimal values, and checks physical paths.
This small exhaustive reference does not enumerate every policy in the full 16-state training model.
