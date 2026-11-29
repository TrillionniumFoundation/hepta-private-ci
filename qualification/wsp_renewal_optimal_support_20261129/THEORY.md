# Optimal-support coverage and a discrete value-gap certificate

Status: pure exact-DAG component and small exhaustive controls. No actual
checkpoint, cached model array, optimizer, new world or cloud instance is used.
This component does not change the frozen first Q147 policy-cell experiment.

## 1. Scope

Use the authenticated fixed-terminal family from the existing fixed-B envelope:
all legal continuation actions and the single actually ranked fixed terminal
winner. Bind the real stored B/H/terminal score words separately. The exact graph
validator is unchanged. Its edge weights are nonnegative stored dyadics and its
graph is finite and acyclic. Row sums need not equal the exact rational one.

Graph value uses the stored task payoffs and incremental fees. Terminal score
ranking and terminal value are different objects. Hidden features, shared Q147
parameters, original radius and numerical cell bounds are outside this module.
A caller-provided graph or action array never becomes Runtime authority through
these diagnostics.

Let A_B(s) be the allowed actions, U(s) its exact Bellman upper value, and

  Q_U(s,a) = g(s,a)                              for a terminal action,
             sum_e p_e [U(next_e) - fee_e]     for a continuation.

Write r_U(s,a)=U(s)-Q_U(s,a), and O(s)={a:r_U(s,a)=0}.
These residuals are exact nonnegative rationals; no float tolerance defines ties.
The lower action index selects only a representative policy, not the whole
optimal-policy family.

## 2. An exact necessary-and-sufficient attainment test

For any deterministic policy pi using A_B, let d_pi(s) be its exact weighted
occupancy from the initial state. Finite-DAG telescoping yields

  U(initial)-V_pi(initial) = sum_s d_pi(s) r_U(s,pi(s)).

One way to see this is to subtract the policy recurrence from the Bellman
potential at every state, then substitute recursively. Each continuation
contributes its edge weight to downstream residuals; each fee is already inside
Q_U and is charged once. Nonnegative weights make every summand nonnegative.
No probability renormalization or occupancy-at-most-one assumption is used.

Consequently pi attains U(initial) if and only if its action is in O(s) at every
state with positive d_pi(s). Since the graph is finite with nonnegative weights,
positive occupancy is equivalent to the existence of a positive-weight path
consistent with pi. A Boolean positive-edge closure is sufficient for this test.

This is a value statement about the stored graph. Authenticating pi as the
actual serialized neural head's action array remains a separate gate.

## 3. When one fixed support cell is also necessary

Take the deterministic lower-index representative pi_star and its positive
reachable support S_star. If every state s in S_star has exactly one action in
O(s), any U-attaining policy must equal pi_star on S_star.

Proof: the initial state is reached. Attainment requires its unique optimal
action. Every positive successor of that action is therefore reached under the
new policy and has the same unique required action. Topological induction gives
the entire positive closure and all its actions. Decisions outside this closure
do not affect the initial value.

Thus under this condition the representative support cell is both necessary and
sufficient for initial-value attainment. If a verified numerical OUTER cell for
that support is exactly excluded by the original shared weight ball, U is
unattainable in the declared neural family. Excluding a fixed-margin INNER cell
is still insufficient.

If any reachable state has several optimal actions, the representative cell is
only sufficient. Excluding it alone cannot exclude all optimal policies.
For several positive-weight worlds with one shared vector, the unique-support
condition must hold in every world whose constraints enter that joint cell
before the whole fixed-cell exclusion receives this stronger interpretation.
Uniqueness in only some worlds cannot justify that claim.

The implementation also propagates a necessary forced prefix: start with the
initial state guaranteed reached; at a guaranteed reached state with one optimal
action, force it and mark its positive successors guaranteed reached. Stop this
inference at an optimal tie. This is conservative: it need not discover every
state guaranteed reached by all optimal policies.

## 4. A complete union of optimal support cells

An exact action-space enumerator starts with no assigned actions in each world.
Traverse each world's graph in topological order, propagating only assigned
positive continuation edges. The first reached but unassigned state is a branch
point. Create one child for EVERY action in O(s). When no reached state remains
unassigned, the assignments define a completed support cell; actions elsewhere
remain free.

Every U-attaining policy follows exactly one child at every branch, so it is
covered by exactly one completed leaf or unexpanded frontier prefix. Conversely,
a policy matching a completed leaf has only optimal actions on its positive
support and attains the upper value. This proves coverage without requiring
unreachable actions to equal a fixed target.

For multiple worlds the triples are (world,state,action), but all corresponding
future neural halfspaces must use the same parent's 147 coordinates. Independent
per-world optimization is not an implementation of the shared neural problem.
Only worlds with positive objective weights must attain their own upper value;
do not add zero-weight worlds to a claimed necessary joint-attainment partition.

The supplied enumerator returns all pending prefixes at a normal expansion or
leaf cap. It performs no neural feasibility tests or pruning and does not
implement the full value branch-and-bound search. A resource exception aborts
the in-memory call and is not a durable resume receipt. A native scheduler needs
its own source-bound persistence/transaction implementation.

A verified OUTER dual exclusion may prune a support cell in a future integration.
A solver cap, inner infeasibility, numerical failure or UNKNOWN must retain it.
All leaves/frontier cells must be accounted for before ruling out every optimum.

## 5. A computable positive gap after full attainment exclusion

For every state reachable via at least one positive allowed path, let l(s) be the
minimum positive product of edge weights along ANY such path from the initial
state. A forward minimum-product DP computes l; l(initial)=1. Ignore zero edges.
The finite DAG ensures a finite set of paths and l(s)>0 when defined.

If a policy reaches s, its occupancy includes at least one such path product.
Therefore d_pi(s)>=l(s), even when several paths merge or exact edge-row sums
exceed one.

Define

  epsilon = min { l(s) r_U(s,a) : l(s) defined, a in A_B(s), r_U(s,a)>0 }.

If this set is empty, all allowed policies attain the upper initial value and
the component returns no positive-gap floor. Otherwise epsilon>0. Whenever a
policy fails to attain U, the nonnegative residual identity contains a positive
term and gives U(initial)-V_pi(initial)>=epsilon.

For several worlds with fixed nonnegative weights alpha_w, at least one positive
and without requiring their sum to be one, define

  epsilon_joint = min { alpha_w epsilon_w : alpha_w>0 and epsilon_w defined }.

Any policy tuple whose weighted total is below sum_w alpha_w U_w has a gap of at
least epsilon_joint. Shared neural weights only restrict this policy family, so
the same conditional gap floor applies to that subset.

If an independent complete certificate rules out joint upper attainment, this
yields the strictly lower neural-family upper bound

  J_star <= sum_w alpha_w U_w - epsilon_joint.

The current code DOES NOT claim such an exclusion. It returns the conditional
floor and explicit false flags. The floor can be extremely small; its existence
does not promise a useful numerical optimization gap. The minimizing witness is
a bound witness, not necessarily a reachable worst-gap neural policy.

## 6. Controls and accounting

Nine small controls cover unique reachable decisions, unreachable ties, different
optimal closures, zero edges, a unique forced prefix ending at a tie, merging
paths and nonunit exact row mass, exhaustive two-world partition coverage under
caps, zero objective weights, and malformed/budget rejection.

Small graph policies are enumerated exhaustively in controls and independently
evaluated using exact rational DP and occupancy. This is not a Hepta checkpoint
experiment. Preparation counts its validation, one Bellman DP, one chosen-support
pass, one forced-prefix pass, one minimum-positive-path pass and residual scan.
Repeated evaluator and partition closure work are counted separately. No hidden
forward, gradient, solver, neural candidate, fresh world or promotion is implied.

## Pinned prior components

- [Original graph source](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/vendor/value_graph.py)
- [Existing global-bound design](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3d707c8485c5e4a3f7cb5dafb5040d708826836e/qualification/wsp_renewal_global_bounds_20261129/THEORY.md)
- [Fixed-support numerical cell core](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7c8f252ccd90a8ef1b561cbd27331713eabf1d8c/qualification/wsp_renewal_fixed_b_cell_20261129/THEORY.md)
