# Separate the cost of a paid report from the choice of five dispatch slots

This follows the observed [bounded overrides](../direct_reserve_choice/README.md).
The worst-domain fallback there is o4. When the per-domain loss
budget is 6 with no refund, five deviations from the fallback are
allowed in each domain. The training leader is the same as the fallback
in airline. In retail the leader is Claude. A feedback-free policy can
spend the five retail deviations on the first five releases, reverting
to the fallback everywhere else. This test is exploratory. Previous
outputs, including the permanent-loss control, are already known.

Compare the same global and keyed no-refund rules on all common lags in
[0,3600] seconds, plus permanent loss. Verify every earlier grid
point. Use the event-boundary certificate in the delay study. Compare
every action path to the first-five policy, taking into account
changed airline choices. Include total deviations, archive prices,
switches relative to each task's domain leader, utility after charging
0.1 per switch, timely and delayed receipt counts. Include simple
fixed counts zero through five as budget ablations. Do not infer
causal gains from maximizing retrospective success over possible
lag choices. Preserve the full decision and receipt roots before
scoring alternatives.

Rotate the five consecutive deviations over all 152 retail releases
cyclically. For a stronger control, derive the exact joint distribution
of success and switch totals over uniform five-element subsets of
the 152 retail requests. Use independent direct enumeration on small
instances to verify the recurrence. Include a random policy that
changes the same total number of requests per domain as the observed
global and keyed rules with their same teacher counts. Where the
alternative teacher varies, condition on its count and sum over all
placements. These count-matched controls use hindsight counts. Use
the original fallback and charges, plus an accounting of omitted
feedback costs. Report ties and upper tails without interpreting
them as independent significance tests or unseen evaluation.

The first-five policy needs a local domain counter. A randomized
placement uses a known total horizon and a shared rule for assigning
slots. The counter requires neither per-task response messages nor
a live update service. Report potential extra metadata and separate
the procedure's implementation assumptions from its favorable
placement scores.
