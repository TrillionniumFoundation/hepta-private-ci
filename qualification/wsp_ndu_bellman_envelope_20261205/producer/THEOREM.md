# Finite cost-state Bellman envelopes for the fixed TRAIN64 reference graphs

## Scope and objective

This is a policy dynamic program on previously qualified, source-bound graphs.
It performs no neural forward, gradient step, LP, new draw, parameter edit or
production action. It is an optimization over an enriched observable lookup
policy `(world, complete native State, cumulative Q32 cost)`. It is not a
weight-space optimum, a realizability result for 85 features / 147 Q words,
an all-real-cost result, or a market-performance claim.

Let `S=2^32`. Every legal native state is seeded at additional cost `C=0`.
For every legal continuation edge `(s,a,t)` with individually RN-even converted
nonnegative Q32 fee `f`, include `(t,C+f)`. Do not merge distinct costs, including
costs at or above `2S`. This is exactly the old finite all-legal-edge closure,
not the later all-C comparison-knot domain. Native `state.charges` stays fixed;
the added cost coordinate is not a changed network input or a changed law.
Strictly increasing native ticks make this finite graph acyclic.

The research objective has unit discount, realized terminal atoms `-S,0,+S`,
and clipping to `[-S,S]`. With nonnegative fees, path recursion equals

`max(-S, realized_terminal_raw - total_Q32_fee_raw) / S`.

Therefore a continuation only changes the child cost coordinate. It does not
subtract the fee again. STOP (action 0) has realized atom zero. SUBMIT0 (4) and
SUBMIT1 (5) have opposite endpoint-dependent atoms. Clip each realized atom
first, then average over the endpoint law. Clipping an expected payoff is a
different objective and is not used.

## Source-bound interval law

Each branch has an exact dyadic interval `[l_j,u_j]`, and admissible row masses
belong to `P={p: sum p_j=1, l_j<=p_j<=u_j}`. Endpoint probabilities similarly
belong to their qualified interval. All intervals are read from existing F64
words without midpoints or tolerance. Their source-bound physical reference
has shared parameters across states, actions and costs. The dynamic program
relaxes that coupling to independent row/endpoint choices. It consequently
gives bounds; it does not identify a physically attainable adversarial law.
The consistency/coverage of the underlying interval law is inherited from
the pinned prior qualification and is not newly proved by this arithmetic.

## Lower and upper Bellman recurrences

In reverse tick order, for each legal terminal action compute its exact
endpoint interval after realized-atom clipping. For each legal continuation:

`A_L(s,C,a) = min_{p in P(s,a)} sum_j p_j G_L(t_j,C+f_j)`

`A_U(s,C,a) = max_{p in P(s,a)} sum_j p_j G_U(t_j,C+f_j)`.

Set `G_L=max_a A_L` and `G_U=max_a A_U`. Fix the lower policy to the legal
action maximizing `A_L`, with the smallest original action index resolving
exact ties. The producer enumerates simplex vertices, which suffice because
the extrema are linear. Its subsequent independent checker is to use exact
mass allocation, not the producer's vertex enumeration.

For any one consistent law covered by all intervals, induction on tick shows
that the value of this fixed lower policy is at least `G_L`, and the value of
every admissible policy is at most `G_U`. At a lower-policy continuation,
child policy values are bounded below by their `G_L`; the actual row is in P.
At an arbitrary-policy continuation, its child values are bounded above by
`G_U`; its action value is at most its `A_U`, then at most `G_U`. Terminal
steps follow directly from the endpoint interval. Randomization cannot
exceed the maximum action upper bound. This argument assumes the observable
State is sufficient for the qualified conditional law. World identity and
the additional cost coordinate are explicitly available to this policy
class; a common neural encoder need not distinguish them.

Thus `G_L <= V* <= G_U` for the optimal value in that enriched observation
class under each fixed covered law. This statement does not imply that the
chosen lower policy dominates the original policy at every state.

## Fixed-policy comparison and remaining gaps

Recompute the original 608e policy interval `B=[B_L,B_U]` on the same closure
with its stored native action at every cost. Each of its 64 root intervals
must equal the prior exact `root_baseline_value`, not merely overlap it.
The joint91 root interval `J` is read unchanged from the same pinned prior.

Since both fixed policies belong to the broader lookup-policy class, a valid
interval for `V* - V_fixed` is

`[max(0,G_L - fixed_U), max(0,G_U - fixed_L)]`.

The maximum with zero uses the fact that *the optimal policy class* contains
the fixed policy. It must not be transferred to the particular lower policy.
For the latter, report the untruncated guaranteed improvement lower bound
`G_L - fixed_U`; negative values remain negative. Its possible improvement
is bounded above by `G_U - fixed_L`, but it is not promised to attain `G_U`.
Root mean envelopes and remaining-gap intervals average all 64 roots with
equal weight. They do not weight every counterfactual state as a root or
omit worlds with negative/ambiguous comparisons. One-time editing/evaluation
costs are not added to this already frozen research objective.

## Cost dependence and strict incompatible optima

Report, for every native state, the chosen lower-action counts over all its
finite closure costs. Different choices alone can reflect interval bounds
or ties and do not prove different physical optimal actions.

A stronger witness at `(s,C)` is an action `a` for which
`A_L(s,C,a) > max_{b!=a} A_U(s,C,b)`.
It is uniquely optimal under every covered consistent law: choosing `a`
followed by the lower policy beats even an optimal continuation after any
other first action. If two costs at the same state have distinct such
actions, no C-independent first-action policy can be optimal at both cost
contexts. This is a simultaneous-context claim on this finite graph, not
proof that one root cannot be optimized or that every neural representation
is impossible. For each state report the number of strict conflicting cost
pairs and the lexicographically first pair, retaining exact action bounds.

## Certificate and failure rules

Each world stores every `(native_index,C,lower_action,G_L,G_U,B_L,B_U)` as
canonical exact Fraction strings in a deterministic gzip JSON-lines file.
The full domain, all legal action definitions, and source identities remain
reconstructible from pinned old graphs. No independent model call is needed
to check closure and Bellman upper supersolution / chosen-action lower
subsolution inequalities. Partial outputs and errors remain visible, and no
scientific result is marked complete unless all 64 worlds, 29215 native
states and 199931 augmented states, exact root parity, and final source/input
identity rereads pass. Resource failure is not a negative scientific result.
