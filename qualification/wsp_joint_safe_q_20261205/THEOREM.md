# Sufficient safe-action compilation on a finite graph

Fix an acyclic graph, a probability-law contract, a baseline policy, and an
affine score representation. For each state and legal action, obtain a sound
lower bound on the one-step advantage of taking that action and then following
the baseline policy. The baseline action has advantage exactly zero.

For a separate clipped-cost objective, construct a finite set of augmented
state/cost pairs closed under every legal successor edge. Require the candidate
policy to be independent of this extra cost coordinate. Intersect the actions
with nonnegative advantage lower bounds over all covered costs for that state,
then intersect with the linear-objective safe actions. This defines a sufficient
set, not a complete characterization of all beneficial policies.

If a candidate selects a safe action at every state, reverse induction on the
strict graph order proves that its value is no smaller than the baseline for
both objectives at every covered state. At a continuation state, the difference
equals its baseline one-step advantage plus the expectation of successor
differences. Both terms are nonnegative. Terminal comparisons must use the same
endpoint probability when coupling the two decisions.

To enforce safe selection without forcing one complete policy table, require
each uncertified action's new score to be below the new score of the old action.
That old action is safe. Consequently an uncertified action cannot win the
argmax. Safe actions may reorder freely. A separately fixed safe root action
with strictly positive one-step lower advantage gives a strictly positive root
improvement when it is forced to win over every legal competitor.

For affine continuation heads, each score comparison is a linear halfspace in
the permitted parameter increments. Include bias coordinates, explicit box and
L1 budgets, a fixed strict margin, and enough directional allowance for the
declared floating-point dot-product error. Fixed terminal scores require exact
native tie-order comparison. A numerical LP generates a proposal; serialized
parameters still require exact margin/budget checks and actual native validation.

Infeasibility excludes only this fixed target, sufficient action system, margin,
and parameter domain. It does not exclude every useful edit. Finite-cost closure
preservation does not imply preservation at every nonnegative real cost, on
unseen schedules, under an unauthenticated environment, or after positive edit
fees. These distinctions remain in the anonymous result and private evidence.
