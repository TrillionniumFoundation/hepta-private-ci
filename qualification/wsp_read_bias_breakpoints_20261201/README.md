# One actual READ bias: complete binary64 policy search

This protocol fixes the old 128 disclosed worlds, the original Renewal fit53 model and only network.b2[1] (READ). It searches the exact representable trust interval with no gradient, sampling or score interpolation.

## Reduction and monotonicity

In the original strict_scores implementation, every 49-term dot product is materialized as separate binary64 products and then reduced. In NumPy 2.3.5's [pairwise reduction](https://github.com/numpy/numpy/blob/v2.3.5/numpy/_core/src/umath/loops_utils.h.src), the first 48 terms feed eight fixed accumulators and a fixed binary tree; the last term is the bias times the exact constant one. The [arithmetic reduction dispatch](https://github.com/numpy/numpy/blob/v2.3.5/numpy/_core/src/umath/loops_arithm_fp.dispatch.c.src) adds the identity zero. Thus, under the admitted binary64 execution contract, q_s(b) = RN(RN(C_s + b) + 0) for a bias-independent C_s. Each addition is monotone. Products and all intermediate sums must remain finite.

All other scores are fixed. Let c_s be their legal first-index argmax, with value m_s. READ is selected when q_s(b)>m_s, or when equality holds and 2<c_s. This predicate is monotone and changes at most once. No all-purpose >= shortcut is valid. Positive and negative zero are adjacent in the total order, and both are covered.

The original model uses complete-world shapes for the sigmoid outputs. A scalar-row evaluation is used only to independently verify the READ word; its possible scalar exp behavior cannot redefine any competing terminal score.

## Complete parameter and policy coverage

The admissible set is every finite binary64 word satisfying (Fraction(b)-Fraction(b0))^2 <= R^2, where R^2 is the original exact Q147 squared norm divided by four and is independently bound to the original candidate seal. The difference is not rounded before the exact square. Membership is monotone on either side of b0, so total-order binary searches give exact extreme admissible words. Both immediately adjacent outside words are checked.

For every state, true endpoint predicates either prove constancy or bracket the first selected-READ word. Binary search and threshold/predecessor checks locate that exact transition. Sorting their union partitions the entire admissible family into finitely many constant-action intervals. Both end intervals are included. All events at one key are applied before evaluating an interval.

A policy and its exact DAG value are constant on each interval because transitions and terminal rewards do not depend on neural score magnitudes. The optimizer therefore evaluates every actual policy in this one-dimensional family without enumerating every float word. The closest-to-b0 word in each interval gives the tie-minimal edit for that policy.

## Complete-value constraint

For the raw stored graph, V(s)=sum p*(V(child)-fee) at a continuation action, with the fee inside each raw probability term. We do not assume exact row normalization or move costs outside a rounded row. Terminal values and stored probabilities are treated as exact dyadic rationals.

Switching one action changes that state's value; exact reverse-parent propagation updates precisely those ancestors whose currently selected action depends on the changed value. Acyclic time order ensures termination. The implementation compares this incremental procedure with independent full recursion on fixed controls and verifies the final serialized checkpoint by full DAG DP.

The acceptance constraint is V_new(s)-V_KEEP(s)>=0 at every original full path-sensitive state. It may admit negative one-step KEEP advantage that later policy improvements compensate. The old disconnected one-step safe-cell exclusion is therefore not being re-searched.

The objective is the exact mean root gain across all 128 worlds, with minimum exact absolute bias displacement and then total-order key as deterministic ties. KEEP supplies objective zero. Complete scan plus final serialized-model verification permits a global optimum claim only for this finite disclosed one-parameter family. A budget interruption permits only a prefix result. This is not a claim about all weights, unseen worlds or real trading.

## Execution and review

The source/protocol is committed before any candidate search. One bounded H CPU execution is authorized because the existing cloud kernel belongs to a parallel study and unresolved cloud transport identities must not be repeated. No new512 observations, training steps or entropy are used.

An independent theoretical review confirmed the tie, exact-difference, both-endpoint, signed-zero and simultaneous-event requirements. Final validation remains necessary; source reasoning and an optimizer's success flag alone are insufficient.
