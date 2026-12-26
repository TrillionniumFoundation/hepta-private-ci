# Exact actions from incomplete reward reports

Fix the release stream, the realized availability times of already
issued requests, training priors and a no-refund cap of five overrides.
The scheduler knows which reports are available. Only a purchased
report reveals its bit. This is a favorable information model.
Charging for availability separately changes the result.

At a dispatch, item j of teacher i has weight w_j=2 if the keyed rule
duplicates this task, and 1 otherwise. Its denominator is
1 plus the sum of weights of all returned reports for i. Start the
numerator at the prior rate and add w_j*z_j for each revealed success.
For a lower bound, set every unseen returned bit to zero. For an upper
bound, set each to one. A late or missing report contributes nothing
to numerator or denominator.

Without remaining override capacity the action is fixed. Otherwise
take the winner of the lower endpoints in deterministic teacher order.
It is forced if it also beats every other teacher at its upper
endpoint, including the same tie rule. This is sufficient by
monotonicity. For necessity, all-zero completions give the lower-end
winner, whereas setting only a violating rival's bits to one forces
a different winner. The rivals' unseen bits are disjoint across
teachers. Thus the interval test is exact.

Querying either the oldest or newest unresolved returned bit until
this test passes terminates because finite full disclosure determines
a unique action. Induction on releases proves an exact replay of the
fully subscribed policy. With identical earlier choices, the recorded
completion stream is identical. Actual quotes, access delay and
feedback transmission cannot change the external clocks in this
simulation. In particular an active synchronous query that finishes
after the scheduled dispatch could invalidate this assumption.

## Retrospective certificate lower bound

Suppose a hindsight verifier knows the actual bits. It must prove
the actual winner w against every completion of hidden bits, given
that the posted choices and returned report identities are fixed.
Revealing a failure for w cannot raise its lower endpoint. Revealing
a success of another teacher cannot lower that teacher's upper
endpoint. It therefore suffices to consider w successes and other
teachers' failures. For each allowed cardinality on w, choose the
heaviest successes first, then independently buy the fewest heaviest
failures of each rival to certify its defeat. This is optimal because
weights are positive and every queried bit has the same price.
Taking the minimum over all winner cardinalities gives the exact
one-dispatch certificate size. The maximum over dispatches is a
lower bound on purchases over the whole replay. The sum assumes
forgetting and is not that lower bound.

Separately, flip one revealed-or-hidden returned bit at a time in
the complete state. A change in any next action identifies a
pivotal report for the original path. Any strategy that guarantees
that path for every completion must have queried that bit by the
first dispatch where its isolated flip changes the action. If all
earlier actions were unchanged, their availability histories would
not distinguish the two worlds. The union of these reports gives
another lower bound. Neither bound is assumed tight jointly.
Availability times are treated as uninformative about hidden bits.

## Accounting

Every dispatch sends two bytes. Full push attempts two more per
call. Active pull sends two request bytes with the teacher and
ordinal, then two reply bytes including the bit. With N eligible
subscriptions and Q purchased bits, this is 4Q bytes when report
availability is already known, 4Q+N with one-byte ordered readiness
flags, or 4Q+2N when readiness transmits the ordinal. These figures
include reserved attempts for late or permanently lost ready
messages. An ordered flag still assumes an external association to
an outstanding request, which concurrent streams do not supply for
free. The two-byte option only needs shared domain and session
context. A cached task reference may cost 32 extra bytes per task.

Once the fifth override is dispatched its report cannot change
future actions, so a stop-aware implementation can subscribe only
to calls before it. This assumes an unrelated channel choice or
a subscription flag. For the observed small ordinals, a flag can fit
the existing two-byte request as 2*(3*ordinal+teacher)+flag. A peer
must support that convention. It requires no rollback of earlier
attempts, even when they finish late. Free readiness saves traffic
over push exactly when 2Q<N. Ordered readiness needs 4Q<N. Explicit
two-byte readiness can never strictly save over the matched push
byte budget. These packet counts are model costs, not measured
socket, process, API or payment performance.
