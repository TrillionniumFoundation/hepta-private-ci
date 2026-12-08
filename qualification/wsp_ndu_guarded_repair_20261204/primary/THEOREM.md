# A single backward guarded repair for two finite policy objectives

## Fixed problem

The retained B49 policy is the baseline. The already compiled joint B/Q policy
is a proposal. Both use the same frozen Belief head, encoder, stored learned
T/C law and legal-action graph. Two objectives are checked jointly:

1. The original linear terminal reward minus each exact represented F64 fee.
2. The separately declared cost-only, unit-discount, clipped Q32 NDU objective,
   on every augmented (complete state s, cumulative Q32 cost C) in the closure
   of every (s,0) under every legal continuation.

The second is the explicit research contract proved in PR 8012, not a claim
about general production NDU. The counterfactual contexts which previously
failed are retained. No root-reachability filter is allowed.

## Backward construction

Process complete states by strictly decreasing tick, with state index only a
tie-breaker. All continuation children have larger tick. At state s, temporarily
use the proposal's action and the already chosen repaired actions at children.
Compute its advantage over the complete baseline policy using exact outward
rational intervals under the fixed probability bands. Require a nonnegative
lower bound both for linear value at s and for NDU value at **every** cost C
associated with s. If all conditions hold, retain the proposed action.
Otherwise choose the baseline action at s. This produces one action per s,
shared by all cumulative-cost contexts. It never requires an unavailable C
feature in the current neural policy.

For each objective, maintain both repaired and baseline value enclosures and
a coupled difference enclosure. When the two actions agree, the difference is
the expectation of child differences; shared linear fees cancel, and NDU fees
send both policies to the same C+q. When terminal actions agree the difference
is exactly zero. Different terminal actions share the same affine posterior.
For other different actions use a sound independent subtraction. Intersect
that with any coupled enclosure; never clamp an arbitrary difference to zero.

## Inductive guarantee

At terminal states, falling back to the baseline action has exactly zero
difference. At an earlier state, if the proposal passes, the computed lower
bounds prove the desired inequalities. If it fails, choosing the baseline
action gives zero difference when terminal, or a nonnegative weighted sum of
already nonnegative child differences when continuing. The augmented domain
is closed under every legal continuation, so all those C+q contexts were
included in the induction. Nonnegative probabilities establish both objectives
simultaneously. Thus the final deterministic action map is no worse than B49
in all original linear states and all declared augmented NDU contexts.

The guarantee is conditional on the existing input-law interval qualification.
It is a sufficient conservative repair, not an optimal policy search. An
interval crossing zero rejects that proposed local action even if its true
advantage might be nonnegative. The method can discard complementary actions
that would improve value only together. The baseline fallback ensures a safe
action map exists; it does not prove that a small affine neural edit can realize
the map with a prescribed strict margin.

## Compilation and exact parameter check

Only the three continuation Q rows and their biases (147 words) may change.
The existing combined candidate is the edit reference. For every state, encode
the selected action using its fixed hidden 48-vector plus bias and the frozen
terminal-score winner. All constraints use exact binary rational input words.
One L1-minimizing LP proposes a displacement with infinity norm at most 16,
L1 at most 128, and an internal 2*delta margin, delta=2^-20.

After actual F64 serialization, check all final delta constraints and both
budgets exactly; retain any internal 2*delta violations. If the solver declares
infeasibility, at most one separate multiplier proposal may seek a residual-
corrected Farkas certificate for the final delta system. Such a certificate
would concern this sufficient fixed-hidden affine/margin/budget class, not all
native neural policies or the existence of a safe policy.

A successful algebraic candidate still requires actual native forward/action
matching, policy-law quality evaluation and real owner edit/readback/inverse.
The independent-reference law is a separate follow-up validation; no old-law
positive certificate is reused as its proof. This candidate is not added to the
already frozen eight-model fresh-schedule study or used to adapt its sampling.
