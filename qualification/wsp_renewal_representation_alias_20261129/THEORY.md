# Exact representation obstruction for the fixed-terminal family

This component separates a finite-radius readout obstruction from a loss of
decision information in the supplied hidden representation. It performs exact
finite-graph algebra and row comparisons, without a model forward, gradient,
optimizer, parameter edit or sampled world. It has not been applied to the
current frozen checkpoint study.

## 1. The conditional object being certified

For world w, the supplied nonnegative weighted six-tick DAG defines terminal
payoffs and edge costs. The three fixed terminal score words choose exactly one
terminal action among 0, 4 and 5, with the original lowest-index tie rule. Legal
continuations 1, 2 and 3 remain available. Exact Bellman recursion gives U_w(s),
the set O_w(s) of all maximizing actions in this fixed-terminal family, and an
initial relaxed upper bound U_w.

One deterministic shared readout consumes a 49-word binary64 hidden row, three
fixed terminal score words and the six-bit legal mask. Its numerical evaluation
must be row-local and identical across the supplied rows. Equal complete input
words therefore force equal selected actions. This premise must be verified
against the deployed evaluator; it is not inferred from these JSON arrays.

The equivalence key contains all 417 bytes, not only a hash. Signed zero is
preserved. Distinct terminal scores, masks, or even one subnormal hidden word
produce distinct keys. The hash in a small witness is an identity label after
the exact byte comparison, never a substitute for comparing the complete rows.

This condition is deliberately sufficient and conservative. Distinct rows can
still be incompatible with a linear readout. No collision found proves neither
expressive completeness nor feasible optimization.

## 2. Necessary states, rather than a selected optimal path

Start by marking the initial state necessary. At a necessary state whose exact
optimal action is unique and continuing, mark every positive-edge successor
necessary. Repeat in topological order. A marked state with tied optimal actions
is itself necessary, but no chosen tied branch is propagated as necessary.

The exact Bellman-regret identity is
U_w(initial) - V_pi(initial) = sum_s d_pi(s) [U_w(s) - Q_U(s, pi(s))].
Each term is nonnegative. It remains valid for the supplied nonnegative weighted
DAG even when represented outgoing probabilities are not exactly normalized.
For an upper-attaining policy, every positively reached state must choose an
action in O_w(s). A unique optimum at a necessary state therefore forces that
action and all its positive successors. This proves the marking rule by
induction.

A single chosen optimal trajectory, or the union of all possible optimal
trajectories, cannot replace this necessary set. The controls include a tied
ancestor with two mutually incompatible descendants: either branch can attain
the relaxed bound, so treating both descendants as necessary would be false.

## 3. Radius-independent alias obstruction

For a group G of equal input rows among necessary states of positive-weight
worlds, form the full intersection I_G = intersection_(w,s in G) O_w(s).

If I_G is empty, no deterministic shared row-local readout can attain all those
world upper bounds. Otherwise its common selected action would have to belong
to every set in the intersection, a contradiction. No norm radius, linearity,
optimizer termination or active-set multiplier is required for this conclusion.

The implementation retains the first group member and every later member that
strictly reduces the running intersection. A six-action alphabet bounds this
witness. Pairwise intersection tests are insufficient: the three optimal sets
{1,2}, {2,5}, {1,5} intersect pairwise while their total intersection is empty.

Only positive objective weights contribute necessary constraints. Zero-weight
worlds are still input-authenticated and validated; they cannot establish a
positive-objective obstruction.

## 4. Turning nonattainment into a finite upper gap

The pinned optimal_support module computes a conservative positive-gap floor
epsilon_w. For every state, it lower-bounds a positive policy occupancy by the
least product of positive edge weights along an allowed path from the initial
state. Multiplying by each strictly positive Bellman regret and taking the
minimum gives a lower bound on every positive deterministic-policy value gap.

For fixed nonnegative weights alpha_w, let
U = sum_w alpha_w U_w and
epsilon = min_(alpha_w > 0 and epsilon_w exists) alpha_w epsilon_w.
An alias obstruction implies that at least one positive-weight world has a
positive gap. Hence every deterministic shared readout satisfies
sum_w alpha_w V_w <= U - epsilon.

This bound may be extremely loose. It does not assert an attained optimum,
generalization, a useful real-world margin, or positive net utility after
computation. It does not certify arbitrary stochastic/history-dependent heads.
The control with two conflicting initial actions exhaustively evaluates every
common root action and independently matches the certified bound.

## 5. Authority, budgets, and negative outcomes

The complete graph/row/terminal/weight input receives a canonical SHA256, and
the method binds this module plus both exact-math dependencies. These are local
byte-consistency checks, not source ownership or a proof that the graph matches
a market. Model/checkpoint identity, actual hidden and score parity, legal-mask
semantics, tie behavior and the evaluator's row-local behavior remain external
requirements.

Limits are 32 worlds, 20,000 total states, 32 MiB canonical input, 64 KiB returned
certificate and 8192 bits for supplied weights and computed aggregate scalar
results. The pinned graph validator restricts paths to six ticks and at most
three outgoing outcomes per action. This is a bounded research checker, not a
hostile-input interpreter sandbox; it does not claim to cap every temporary
integer allocation in dependencies.

Budget callbacks occur during row, graph and exact-DP scans. Exceptions return
no partial certificate. Completed work counters remain with the owner. Replay
reconstructs the entire result with separately counted exact work; it is not a
process-resume or retry authorization. Only workload counters are excluded from
certificate equality, since replay has its own owner.

The result always reports source_authenticated=false and
numeric_profile_authenticated=false. An external evidence layer may combine it
with independently qualified source and runtime premises. A source-only control
must never promote these flags or become a successful actual checkpoint result.

## 6. Consequences for Hepta

A qualified alias witness would justify investigating the state encoder,
information omitted at First-Passage/Reset, or the inputs supplied to the
readout before spending more optimization on Q147. It would not identify which
of those mechanisms caused the alias without a further source-grounded causal
test. The current Renewal action IDs are WAIT/READ/REPAIR and fixed terminal
choices; they must not be silently relabeled market Call/Put actions.

An exact alias can occur even with a mathematically correct analytic operator:
the decisive distinction may have been removed earlier in the state encoding.
Conversely, absence of an exact alias does not absolve state representation.
Approximate aliases, linear inequalities shared across different rows,
unreachable policies, floating-point effects and the objective definition need
different tests. None of these conclusions changes the frozen current study.
