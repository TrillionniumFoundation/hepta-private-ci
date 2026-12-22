# Finite max-control ties and nonlinear sampling bias

This supplement changes no frozen J1/J2/R3 score, current encoder diagnostic, native source or actual result.

## Fixed shared policy and the maximized control envelope

The main reverse graph evaluates a specified common-parameter policy. It does not insert a maximization at every state.

For a separate problem, fix a finite feasible control set A. At a public history, let each complete branch value f_a(theta) be C1 near theta; its derivative includes all downstream dy and dp paths. Write M(theta)=max_a f_a(theta) and A*(theta)={a:f_a(theta)=M(theta)}. For any direction d,

M'(theta;d)=max_{a in A*(theta)} grad f_a(theta) dot d.

To prove this, every inactive branch has a strictly positive gap. Finiteness and continuity exclude inactive branches in a neighbourhood. For an active branch, f_a(theta+t d)=M(theta)+t grad f_a(theta) dot d+o(t) as t decreases to zero through positive values. The maximum over finitely many remainder terms is still o(t), proving the formula.

A unique maximizing branch gives its ordinary gradient locally. At a tie, an ordinary gradient exists if all active gradients agree. If two active gradients differ, the maximum of their directional linear forms is not itself linear, so there is no common ordinary gradient. The convex hull of active gradients is the Clarke generalized gradient for this finite maximum of C1 functions; it does not turn an arbitrary selected branch into the classical gradient.

These statements require the feasible set to remain fixed near theta. Moving constraints, support, budgets or action sets need additional feasibility/envelope analysis. An omitted derivative of a moving constraint is not justified by invoking Danskin's theorem.

For a rectangular finite public-history control problem, complete admissible deterministic policies can be enumerated, and the same envelope formula applies to their values. Bellman recursion evaluates that same unrestricted maximum efficiently. It does not permit independently optimizing each state of a shared neural policy whose common theta couples those choices. A compressed information state also requires the earlier Markov sufficiency conditions.

Since h is fixed and strictly increasing, local maximization of U_a=h^-1(C_a) is equivalent to maximizing C_a. The active derivative still includes 1/h'(U_a). Monotonic equivalence neither removes that factor nor resolves ties.

The new joint-catalogue decoder uses smooth covered probabilities and does not select a maximizing action. It uses ordinary dy+dp. The supplement's exact envelope helper is a separate API for a genuinely maximized finite-control problem.

### Exact tie example

Take f_1(t)=1/2+t/4 and f_2(t)=1/2-t/4 near zero, both within the utility cube. Then M(t)=1/2+|t|/4. At the tie, the directional derivative is 1/4 for both directions +1 and -1. Selecting the first branch and reusing its gradient in direction -1 incorrectly returns -1/4. The centered difference returns zero at every symmetric step; this does not establish differentiability.

The helper compares exact rational branch values, computes the full active set and maximum directional derivative, and uses no floating tie tolerance. The checker retains four exact symmetric steps, a unique-active case, an equal-gradient tie and invalid-input controls.

## Discrete score gradients and sample plug-in gradients

For a fixed finite positive support, differentiation includes the output-law probability derivative. Passing a fictitious derivative through serialized integer bytes is not a likelihood-ratio identity.

The main proof's recursive path score includes conditional mean, variance, inverse derivative, joint action/output scores and risk multipliers. Its unbiasedness requires exact conditional continuation values and moments.

Three different operations must remain distinct:

1. Differentiating the exact finite-law recursive objective.
2. Sampling the theorem's score estimator using its exact conditional values.
3. Differentiating a nonlinear objective built from sampled moments or a critic.

Under the stated assumptions, the expectation in (2) equals (1). This generally fails for (3). Independent batches do not automatically remove bias through an inverse nonlinear transform or products of random risk multipliers.

## Exact finite-sample example

Let an output category Y be 0 or 1, P(Y=1)=p, with kappa=1/4. Then

C(p)=p-p(1-p)/4=(3/4)p+(1/4)p^2,
U(p)=h^-1(C(p)), h(u)=9u/8+u^3/64.

At p=1/2, C=7/16 and C'=1; therefore U'=1/h'(h^-1(7/16)).

Draw two independent outputs and use sample mean and unbiased sample variance s^2 (denominator n-1). Let Chat=mean-s^2/4.

| Sample | Probability at p=1/2 | s^2 | Chat |
| --- | --- | --- | --- |
| 00 | 1/4 | 0 | 0 |
| 11 | 1/4 | 0 | 1 |
| 01 or 10 | 1/2 | 1/2 | 3/8 |

E Chat=7/16 exactly. Yet

E h^-1(Chat)=(1/4)h^-1(1)+(1/2)h^-1(3/8) < h^-1(7/16).

Indeed, the inverse has second derivative -h''/(h')^3, with h''(u)=3u/32. It is strictly concave on the positive range; strict Jensen applies to this nondegenerate distribution. Every sample CE lies in [0,1], so the example uses no out-of-domain extension.

For general p the expected plug-in objective is

F(p)=p^2 h^-1(1)+2p(1-p)h^-1(3/8).

At 1/2, F'=h^-1(1), which differs from U'. A correct joint-batch score estimates F', not U'. Correct score arithmetic therefore does not make this estimator unbiased for the requested objective.

The checker constructs 120-bit rational inverse brackets by evaluating the cubic with integer arithmetic. It proves the signs, rather than trusting decimals:

- F(1/2)-U(1/2) is strictly negative, approximately -0.001805993161806879.
- F'(1/2)-U'(1/2) is strictly negative, approximately -0.0039037583881089757.

With one observation and zero empirical variance, the objective bias has the opposite positive sign. With the two-sample variance normalized by n, the CE has a positive bias of exactly 1/32. Both are checked; an informal direction-of-bias correction cannot fix all cases.

Ordinary terminal-reward REINFORCE gives derivative 1 in this example, while the declared recursive inverse gives the smaller 1/h'(U). The exact intervals also detect that error.

## Scope

Full finite enumeration avoids sample-moment plug-in bias in its declared mathematical model. The source-only native adapter retains that graph, but has not been executed or given an admitted target-free catalogue.

For larger supports the main proof's finite-budget score and critic-error envelopes supply conditions for approximation. A real estimator still needs justified conditional-value error, sampling assumptions, resource bounds, arithmetic qualification and true improvement/feasibility gates. The existing fixed-probability Q32-anchored diagnostic remains a different objective.

The 30 exact supplement checks are mathematical/function checks. They do not establish a moving-constraint envelope, an unbiased learned critic, native model execution or unrestricted multimodal training.
