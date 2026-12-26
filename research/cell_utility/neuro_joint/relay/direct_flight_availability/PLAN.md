# Should a trusted recipient answer when replies may be lost?

Use the full and deferred schedules of the [receiver experiment](../direct_flight_desk/README.md).
Keep recipient one as the schedule holder in both roles. Use
all three supply policies, the old placement separately and the
same sixteen shuffles. No transfer of observations from another
deployment. All links remain ordered and the acknowledgment link
is reliable. A failed attempt drops its complete map after the
receiver has sent it. Charge the reply and the explicit deferred
negative confirmation. Fallback broadcasts the same correction.
Price extra writes at 0, 8 and 32.

There are at most four nonempty publication windows per deployment
on this public data. Reconstruct actual per-window corrections
before the buyer opportunity. Enumerate every binary availability
string in chronological order. A choice to abstain cannot observe
the response. Do not treat synthetic failures as independent user
observations. Report extrema among the distinct placements of any
given number of failures, and exact expectations under independent
availability 0, 1/4, 1/2, 3/4 and 1. Include previous accepted
and rejected counts, opportunities with no history, actual and
unobserved responses, bytes, writes, net gain against broadcast
and later decisions changed. Include the effects of back-to-back
windows and a missing status in synthetic tests.

The scheduler and root can both derive the same set of final
prices before the reply. No activation bit is needed for a policy
using this set, public counters and previously acknowledged map
outcomes. Use these fixed policies.

* Always request, never request and alternate starting on the first
  nonempty window, as well as only the first.
* Estimate the success probability by (a+positive)/(a+b+attempts)
  with (a,b) equal to (1,0), (1,1) and (3,1). Treat (1,0) as an
  optimistic pseudocount rule. Use five times the packed length
  of the full price list as the estimated gross correction saving
  and require strictly greater expected saving than the actual
  address cost. Compare all three estimates and a frozen optimistic
  rule ignoring prior responses.
* An additional-feedback arm receives the realized gross saving
  in two bytes attached to each next confirmation, positive or
  negative. It starts with one optimistic observation of the same
  estimated saving and uses the mean of observed gross savings plus
  that one current prior. Pay both extra bytes before deciding.
  This variant deliberately gives the scheduler more information.
* Include a hindsight per-window upper bound and a fixed best
  of always and never chosen after each deployment.

Late, undetected wrong-current addresses, true link interruption
and clock disagreement fall outside this scheduler decision model.
Retain the original control and support prices. A positive
increment against broadcast does not fund the common service.
