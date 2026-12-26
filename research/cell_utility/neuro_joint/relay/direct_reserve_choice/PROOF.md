# Conservative override bound under delayed observations

Let a training-only fallback choose the same teacher for every
request. For a task, the edge into the first action starts at its
declared domain leader. Other edges join successive actions in
dispatch order. A switch costs c=1/10. The baseline counts its own
entry switch.

Changing D dispatched vertices can increase total switches by at
most 2D, since every changed edge touches a changed vertex. The upper
bound can be attained by isolated interior overrides. For terminal
success bits, the worst reduction in gross success is at most
D-H, where H is the number of overrides already observed to succeed.
At nonoverrides the same action is imputed the same archived reward.
At an unobserved override the loss may be one. On a reported success
it is at most zero. Hence, at every prefix after any allowed receipts,

    net(fallback) - net(actual) <= (1+2c)D - H.

This bound also covers an immediate return to fallback, since the
extra outgoing edge has already been charged. New overrides are
admitted only if the right hand side, increased by 1+2c, fits the
initial limit. A timely successful override releases one unit, once.
A late success is unusable before its arrival. Responses from the
fallback never release units. Suppressing credits sets H to zero and
is conservative. The effective cap at no charge is zero overrides
under this rule. An uncapped comparator still reports its peak.

This is a loss limit, not a guarantee of positive profit. With a
single request, a matching initial leader and no information distinguishing
two teachers, the fallback may succeed while the alternative fails.
Any policy assigning the alternative positive probability incurs
positive expected loss in that world. A policy never overriding cannot
strictly improve. Zero loss for all possible assignments together
with strict improvement on that indistinguishable class is impossible.

For an operational charge not already included in c, subtract the
incremental costs relative to the fallback. If a report costs b per
byte and keys cost k each, a request has a two-byte response and a
task key may cost 32 bytes. Reserve their worst positive difference
before serving any subscribed request. For instance, with N requests,
one response attempt each and K fresh keys, the extra charge over
static dispatch is bounded by 2Nb+32Kk when k is per key byte.
Both policies issue two-byte choices. This assumes identical placement
transport, no retries and a local key cache. Extra setup, logging,
timing and computation require their own bounds. Any price difference
between the chosen and fallback teacher requires a known upper bound
for advance admission. Logged prices permit retrospective checks
only. With no such cost caps, the proof controls scored successes
minus switches alone.

The worst-domain rule maximizes the minimum of two empirical domain
rates over pure teacher choices. This minimizes neither regret nor
generalization error. A mixture of teachers could improve worst-case
rate, and an empirical prior is not a known future distribution.
The included intersection table covers every prevalence weight
between domains for the training rates, not feedback-driven policy
changes or independent future users.
