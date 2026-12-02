# Terminal-gated confidence-gauge actions — design only

This is a future, separate inference profile. It does not modify the original08
full-gauge program, current native-neutral owner source, frozen actual inputs or
three-call owner qualification. No new implementation, forward or measurement
is included.

## Source and existing evidence

The reference source is TrillionniumFoundation/hepta-runtime commit
08c930228e141cbe92ed07a985ce25b303ced11d:
src/mcp/weight_semantic/policy.rs defines terminal actions as {0,4,5},
continuations as {1,2,3}, and admitted continuation edges with strictly increasing
tick bounded by6. It computes changed_stop_or_continuation_actions whenever
actions differ and either old or new action is nonterminal.
src/mcp/weight_semantic/b49.rs chooses the first maximal legal action using
strict greater-than comparisons, starting from STOP0.
src/mcp/weight_semantic/confidence_gauge.rs computes C0,C1 from old/new Belief,
d=RN(C1-C0), shifts scores0..3 by d, and leaves the two new terminal scores.

The existing original08 actual128 RESULT has SHA256
471b2a45d91328af45422b6affbd69a4c4c5da7272258ebc37d0f1c3e5ab3be4.
It certifies complete59256-state coverage, zero changed continuation-structure
actions, and the retained raw/normalized gross-value enclosures. Strict old
NumPy word parity failed and is not revised here. Native internal arithmetic
checks and archived action parity passed.

## Proposed action program

Compute the original4324 body, four heads and legal baseline argmax a0.
If a0 is1,2 or3, return a0 without evaluating the appended B49 head.
If a0 is0,4 or5, evaluate the same appended head and fixed full-gauge arithmetic,
but select only among legal terminal actions {0,4,5}, retaining the original
action-index tie rule. STOP0 must remain in this set.

The profile uses a distinct immutable inference-program identity. A compatible
4373-word tensor shape does not authorize silent reinterpretation of the current
canonical-neutral artifact's arithmetic metadata or owner capability. Any future
implementation must explicitly bind the new program/profile and its qualified
container ownership. No generic1024 or typed4324 budget is widened.

## Finite-graph equivalence theorem

Fix an admitted full graph, the same frozen checkpoint/candidate, legal masks,
and arithmetic. Suppose for every graph state where the old and full-gauge
actions differ, both are terminal. Then the proposed program has exactly the
full-gauge action at every state.

For a nonterminal old action the premise says the full-gauge action is the same,
so returning a0 is exact. For a terminal old action, the full-gauge action is
terminal. Removing nonterminal competitors therefore preserves the winning
terminal and its original tie ordering. This includes STOP/B=.5 and exact ties;
there is no assumption that terminal means only Call/Put.

Identical action maps on the same complete graph imply identical exact
declared-law values under both reference transition laws. This is a conditional
mathematical consequence of the existing finite-state result, not an execution
or qualification of a future binary. It is not a generalization claim about
unseen checkpoints, public schedules or market distributions.

## Why there is no universal floating-point equivalence claim

A represented-score counterexample uses legal Q1 and terminal actions:
C0=2^-53, Q1=next_down(C0)=2^-53-2^-106, C1=1/8, with other Qs below them.
The original policy selects a terminal because Q1<C0.
The shift C1-C0 is exactly representable, while
RN(Q1+RN(C1-C0))=C1. In the full-gauge program Q1 now ties the best terminal
and wins by its earlier action index. The terminal-gated program still selects
inside {0,4,5}. They differ.

This is a score-level binary64 counterexample, not a claim that a corresponding
complete checkpoint has been executed. It identifies a required synthetic
boundary control for any later profile. The existing59256-state premise rules
out such changes in the frozen actual cohort only.

## Call count and conditional NDU frontier

In an admitted finite graph, each policy path consists of zero or more strictly
advancing continuations followed by exactly one terminal decision. The proposed
profile therefore evaluates the appended head exactly once per complete path.
No call is assigned to an absorbing node after the terminal action. This is a
pathwise statement; raw nonnormalized branch-mass sums are not relabeled as
probability expectations.

For the normalized law let G be the existing mean gross gain, kappa the
additional terminal-head cost in the same registered utility units, epsilon a
bound on other incremental per-decision dispatch/comparison cost, and c the
amortized one-time edit/search/validation cost. Since1<=E[N_decisions]<=7,
a sufficient conditional gate is

    G_L - kappa - 7*epsilon - c > tau,

where G_L=0.004184915088795463 and tau=2^-20 for the old fixed cohort.
Only if a registered pricing/implementation argument establishes epsilon=0
does this reduce to kappa < G_L-tau-c. It is incorrect to drop dispatch,
comparisons, sequence duration, memory or any other priced resource implicitly.
The existing NDU cost-binding design remains mandatory: wall/CPU seconds alone
do not supply a utility price or a calibrated kappa.

This increases the abstract head-call-cost tolerance compared with the current
conservative1..7 call bound; it is not a measured speedup. The125 zero-gross-root
counterexample to positive-cost all-state net noninferiority remains. Aggregate
NDU improvement remains a distinct, conditional fixed-distribution objective.

## Later qualification requirements

After the current owner qualification, a separately frozen design would need
STOP/Belief=.5/sign-zero/tie/masked-action boundary controls, full source/binary
identity, explicit new call indicators, artifact/capability semantics, and an
independent action/value audit. Existing actual traces can establish the stated
finite-graph action premise without re-encoding128. They cannot certify the
implementation or resource cost of an unexecuted binary.
