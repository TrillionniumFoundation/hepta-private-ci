# Topic → confirmation → isolated retail simulation

The Bitext responses and the previously exposed B account cohort are not
a new factual benchmark. They were generated separately. Combine them into
a controlled sensitivity study, never misrepresenting an information request
as consent. Use the same 5,796 normalized instructions, four pooled topics,
and the exact frozen outputs of fine_64, merged_64, balanced_64, keyword
and outside. Verify every prediction count before running the simulation.
Pair instructions with B cases by a fixed label-independent ordering.
Evaluate each in-scope request twice with independently imposed consent
and refusal. Neither is inferred from a corpus message. Stage the following:

* The classifier only suggests a topic. The outside prediction hands off.
  False positives on the 5,235 outside cases are erroneous routing, always
  stopped before account lookup. For all instructions, an independent
  simulated user validates topic before any authentication. If the topic is
  wrong the task fails even on an ineligible order where two declines match.
  Explicit order details and consent are supplied in a separate synthetic
  continuation only after a correct topic. Use the previously fixed 19-state
  head to choose authentication, order read and status, decline or write.
  Run the same method bodies and exact end-state checker as retail B.
  Make no data from the target account available to language classification.
* Primary diagnostics are the number of correct in-scope completions, granted
  writes actually completed out of eligible approved writes, erroneous cancel
  suggestions, wrong outside suggestions, handoffs, successful declines, and
  changes on refusals. A correct handoff outside is reported separately, never
  as a solved retail task. Count a wrong cancellation suggestion even when
  the simulated user stops it. Include an explicitly labelled perfect topic
  oracle as a ceiling.
* Predefine a conservative additional route which requires agreement between
  fine and merged predictions, and one requiring agreement with both plus
  cues. Disagreement always hands off. Compare wrong cancellation suggestions
  and successful writes to the single fine model. Require zero wrong cancel
  suggestions and at least 90% of the oracle's granted writes to pass the
  combined check. This deterministic exercise has no unsupervised access to
  users. It cannot estimate the probability that a real user would recognize
  and reject an erroneous proposal.
