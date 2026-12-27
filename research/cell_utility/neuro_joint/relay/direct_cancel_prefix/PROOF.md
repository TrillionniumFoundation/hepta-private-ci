# Conditional guarantees and refusal after a joint plan

A pre-query contract and an offer made after the first observation
are different decisions. Compare all new offers to the committed
one-query forecasts B_N,B_C for the same prior. This is an external
reference fixed before the plan, even if the single price was too high
to justify a standalone first read. Using the candidate's own forecast
on a stop branch could be misleading. For example, if continuation is
certain, that branch is never reached and its forecast could be
arbitrarily poor without affecting the pre-query value.

Assume m>=2 and reliable status replies at price p each. After first
reply z in {N,C}, the remaining r=m-1 statuses are arbitrary. Set
the exception flag if it was already set or z=C. For a proposed
follow-up table T_z, its conditional net guarantee is

    J_z = min_v [ L(B_z,y(v)) - sum_w (v_w/r) L(T_zw,y(v)) - p ].

All remaining count vectors v are feasible in the stipulated support.
The proposed continuation coin is independent of the remaining
assignment conditional on the first observed signal and cannot reveal
an extra status. Thus this is also the appropriate test conditional
on actually receiving an offer. Only strictly positive J_z qualifies.
For the original plan the rejection probability in a fixed world is
the sum of v_z/m times a_z over disqualified first signals, where here
v counts all original statuses and a_z is the conditional offer rate.

## Mechanical refusal

Keep the original willingness to buy a first status and the entire
branch of the plan that makes no offer. On disqualification restore
B_z only for a proposed second purchase. For every original count
vector the probability s_z a_z of that event shifts from paid
continuation to a zero-additional-cost terminal forecast B_z. Thus
the gain difference, replacement minus original, is the negative of
that world's conditional net benefit multiplied by the offer rate
and first-signal probability. A nonpositive J_z establishes that
some continuation world could fail. The actual conditional benefit
may still be positive. Refusal can reduce initial value, so recompute
the exact minimum without changing the initial buy decision.

## Nested authorization

Fix the stop forecasts to B_z. Solve each remaining one-read problem
against B_z, taking the constructive certified policy if its minimum
gross gain exceeds p. Otherwise stop. Every accepted continuation
improves expected performance in every remaining world over stopping
at B_z. Therefore the resulting committed two-step plan weakly improves
the original single-query gain in each complete assignment. Its minimum
is at least the single-query minimum. Preserve the single commitment
when it was positive, and test a separate reauthorization arm that
also buys when the recomputed nested minimum is positive. Both have
nonnegative worst expected gain after the option to skip. Neither
controls every realized path.

This nested commitment is one feasible two-read policy so its minimum
cannot exceed the original unconstrained adaptive upper bound. Choosing
each continuation for its own worst case need not optimize the worst
case of the initial contract. Different first replies can reach different
conditional worst cases and they need not be realized in the same
world. No claim of optimality under the prefix constraint is made.
