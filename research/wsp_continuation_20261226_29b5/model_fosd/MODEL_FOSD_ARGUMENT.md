# Conditional stopping dominance under a fixed finite model law

This is a model-law statement. The law is the complete normalized finite probability kernel derived from the frozen E6 checkpoint and original task semantics. It is not a statement that the learned kernel is the true environment, that floating-point transitions equal an ideal continuous PDE, or that the policy is profitable in production.

## Construction

Fix a public world and the original deterministic E6 policy B. Let D be one already frozen edited policy, either Direct or Adam. At an original physical state s:

1. Execute B and D with the original state, including binary64 charges and the original legal-action mask.
2. If B is terminal, or D is not a legal terminal proposal, use B.
3. Using only the checkpoint's own law, compute the complete conditional terminal payoff distribution of B from s. Future actions in this calculation are always B. Compute the proposed immediate terminal payoff distribution using the same own-law semantics.
4. Express both distributions relative to the common past fee. Compare the exact rational CDFs at every atom of their union support. Accept only if F_B(x) - F_D(x) >= 0 at all these points and the candidate mean is strictly larger.
5. Pass conservative binary64 lower bounds for the minimum CDF difference and mean gain to the separately typed native HIA guard. That guard also requires parent action 1..3, candidate action in {0,4,5}, finite bounds and the declared model-local scope. Otherwise retain B.

The full CDF check is performed on the host. The HIA function selects an action from supplied bound words; it does not independently reconstruct the PMFs or authenticate the environment law. The container, state, source, original policy and own-law bindings remain required upstream.

## Why only a finite set of CDF checks is needed

For finite-support distributions, both CDFs are constant between consecutive atoms of their combined support. Below the smallest atom both are zero, and at or above the largest both are one. Checking every combined-support atom therefore checks all real thresholds. No fixed sparse probe grid or fitted surrogate replaces this comparison. All masses and atom coordinates in this check are exact rationals in the declared finite model.

The common past fee translates both payoffs by the same amount, so it does not change their CDF ordering or mean difference. This does not permit dropping original state charges from the Actor: future actions can depend on that binary64 input and must be evaluated with it intact.

## First-divergence argument

Let G be the guarded policy. Along every history, G and B take the same actions until G first accepts a terminal replacement. G then terminates. These first-divergence histories form an antichain in the baseline execution tree, even when they occur at different times. Before the first divergence, their probabilities are identical under G and B.

At each such history h, denote its probability by p_h and the conditional baseline and accepted terminal payoff distributions by nu_B,h and nu_G,h. Include the common accumulated-fee translation. Then the complete root distribution satisfies

    nu_G - nu_B = sum_h p_h (nu_G,h - nu_B,h).

Every summand has nonpositive CDF difference by the local check. Therefore G first-order stochastically dominates B at the root. This remains true for any mixture of public worlds for which the same procedure and own-law premises hold, because a nonnegative mixture preserves all CDF inequalities.

Consequently the expected net task reward cannot decrease, and every upper-tail CVaR of the loss -reward cannot increase. If a strict-mean replacement has positive baseline reach probability, the root mean increases strictly. Under the natural coupling that uses the common baseline prefix, G terminates where B would continue, so its task decision count is no larger pathwise and is strictly smaller on each accepted divergence. With positive mean, risk and task-call weights, the declared E6 J improves whenever a positive-probability replacement occurs.

No global CVaR threshold needs to be estimated for this stronger dominance criterion. The restriction can be conservative and can reject useful mean/CVaR trades; failure to find a replacement does not prove no useful weight edit exists.

## Implementation and evaluation requirements

- The guard may read the public task state and the frozen own-law model. It must not receive the independent evaluation law, hidden outcomes, an evaluation-law label, or the current evaluation result.
- Baseline continuation PMFs use original full Actor decisions, legal actions, normalized transition probabilities, fees and terminal semantics. They cannot substitute a Q prediction for a complete continuation distribution.
- Any incomplete, nonfinite, over-budget or unverified local calculation retains the baseline. No tolerance clips a negative exact CDF difference to zero.
- Actor state and public inputs remain unchanged. The same physical state produces the same guarded action under both evaluation laws.
- The study records proposed, rejected and accepted local changes, exact witness PMFs and margins, native input words/outputs, all auxiliary Actor and PMF work, cache hits and timing scopes.
- Computational work added by the guard is separate from the task decision count N used in the existing E6 objective. An improvement in that J is not yet an improvement in total compute-priced global NDU.
- Hidden fresh worlds are used once after all graph, source and protocol bindings are frozen. Previously seen worlds may qualify implementation mechanics and remain explicitly development data.

The proof gives a target for implementation review and exact witness validation. It does not by itself prove that a particular program computes the declared PMFs correctly or that the learned law agrees with reality.
