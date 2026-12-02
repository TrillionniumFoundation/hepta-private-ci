# Exact attribution of the recorded fresh128 regressions

## Fixed evidence and estimand

The unchanged attempted candidate is the complete checkpoint `0ccddbd2…`;
KEEP is `cce6d9e9…`. The independent raw-evidence peer `9fb83a04…` has already
checked all original native requests/responses, model bytes, source/profile
identities, exact value traces, 128 original seed/schedule identities, and full
transaction rollback bytes. This analysis binds its original compressed graph
and value copies through that peer and the complete original SHA/size manifest.
It rechecks local equations in the saved vectors. It does not rerun neural
inference, rounded readouts, or a policy-value dynamic-programming solver.

All 128 original attempted-candidate outcomes are retained. Nine native
transactions accepted the edit; 119 rolled back. The raw attempted-candidate
outcomes remain the estimand even on rollback. Six roots and 468 states are
already known to have negative value differences before this protocol is
frozen. This is a fixed post-hoc explanation of those outcomes, not an
independent repeat, a new generalization test, or a fresh-informed model edit.

## Finite positive-weight DAG identity

For policy p, let P_p(s,t) be the sum of the stored edge weights from s to t
when its selected action continues, and zero for terminal actions. Edge weights
are exact binary64 dyadic rationals. They are not renormalized. The graph is a
finite DAG, so P_p is nilpotent. Write the policy equation as

    V_p = r_p + P_p V_p.

At a terminal action, r_p is the stored terminal utility. At a continuation,
r_p(s) = -sum_edges probability * fee. For KEEP K and candidate C define

    A_K(s) = T_{C(s)} V_K(s) - V_K(s),
    delta = V_C - V_K.

Subtracting the two local policy equations gives

    delta = A_K + P_C delta.

For a root r, the finite series d_C^T = e_r^T sum_{j>=0} P_C^j is exactly the
forward propagated nonnegative weighted visit vector. Therefore

    delta(r) = sum_s d_C(s) A_K(s).

No stochastic-row or infinite-horizon assumption is needed. These visit
weights need not form a probability distribution or lie individually below
one. The code verifies the value identity independently at every root using
exact Fraction arithmetic; it never computes new V values by backward DP.

## Gross and fee accounting

Let G_p have the terminal utility as its immediate term, and zero immediate
continuation reward. Let F_p have zero terminal value and continuation term
sum probability * fee. Both use P_p, and V_p = G_p - F_p. Define

    A_G(s) = T^G_{C(s)} G_K(s) - G_K(s),
    A_F(s) = T^F_{C(s)} F_K(s) - F_K(s).

Then A_K = A_G - A_F, and each root has the same d_C decomposition for deltaG
and deltaF. As a separate check, summing terminal reward weighted by d_p gives
G_p(root), and summing edge fees weighted by d_p gives F_p(root), for both
recorded policies. All these equalities use the stored, possibly non-unit,
row weights exactly.

## Negative-state witnesses and the meaning of a safe-set violation

For each negative state, classify its chosen candidate action by the exact
sign of A_K and classify its downstream sum sum_t P_C(s,t) delta(t).
A negative state may have an unchanged action, a zero local advantage, or a
positive local advantage whose downstream losses are larger.

At a state with delta(s)<0 and A_K(s)>=0, the downstream weighted sum is
negative, so some positive-weight child has negative delta. Choose the child
with the lowest stored index among those satisfying these conditions, and
continue until A_K is negative. Strict forward DAG order ensures termination.
The endpoint is a changed policy action: the KEEP action always has A_K=0.
The result stores one deterministic exact path witness for every negative
state. This proves existence, not uniqueness or minimum repair support.

For every changed-action or negative-value state, enumerate all legal actions
and store their exact T_a V_K - V_K. The abstract legal safe set is the set
with nonnegative advantage. These legal action sets are not a claim that all
actions are attainable with the protected terminal readout, a shared Q147
head, or the original R0 ball. In particular, a realized negative root implies
at least one candidate-root-reachable local unsafe action. It does not imply
that the root's own action is locally unsafe.

The original sixteen development graphs certified their own constraints.
Fresh failures show that those finite constraints did not supply a guarantee
for these new graphs. They do not demonstrate a violation of the old
development constraints or by themselves establish which feature, individual
weight, or physical state model caused the distribution change.

## Fixed terminal readout and action labels

The prior raw evidence binds unchanged H, fixed B49 and non-Q model fields.
Thus the relative terminal-score order at a given state is unchanged. Q edits
can move the selected action between continuation and termination, but cannot
directly change a terminal winner to another terminal winner at that same
state while leaving the terminal readout fixed. The analysis checks that no
such terminal-to-terminal flip appears in the recorded policies. Terminal
channels are labelled STOP, TERMINAL_4 and TERMINAL_5; no unsupported Call/Put
interpretation is attached to these action indices.

## Abstract one-action reversion diagnostic

For every changed action, the analysis also records

    b_C(s) = T_{K(s)} V_C(s) - V_C(s).

In a DAG, changing s's outgoing action cannot change the visit weight of s
from a fixed root. A single-state lookup-policy reversion therefore changes
root value by exactly d_C(s) b_C(s). This is a policy counterfactual proved by
the same finite-DAG identity. It is not the sum of arbitrary removable local
contributions, a simultaneously valid collection of fixes, or a neural
weight edit. No model is fit, recommended, or evaluated using this diagnostic.

## Complete reporting and scope

All 128 root identities, all 55,413 state differences, every changed action,
every negative local advantage, and all 468 negative-state paths are retained.
Grouping is fixed in advance by candidate action, KEEP-to-candidate action
transition, sign of local advantage, sign of state gain, and reachability under
both original policies. The six previously observed negative roots receive
additional complete detail; they are not selected by a new optimization.

Complete private proof files preserve exact per-state values and paths. The
safe subset preserves source/protocol/cost, aggregated root/group results,
and action/reachability/sign records; it excludes private model, graph, H,
raw exact per-state vectors and private state contexts.

This is exact policy-level accounting for a fixed recorded native floating
point execution. No exact-real score is substituted for a source49/RN result.
It provides no individual-weight intervention evidence, whole-law statistical
coverage, new GPI2 generalization result, or physical/market-profit guarantee.
