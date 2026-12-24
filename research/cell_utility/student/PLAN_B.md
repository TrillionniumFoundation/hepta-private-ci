# Frozen B study after observing panel A

Keep the A results and its policy implementations intact. No B action or
outcome has yet been evaluated. The account IDs and public order database
are known to the investigators. Use only the B partition of the already
registered 385 accounts. Use the original matched groups of 14 attempts per
account. This is a within-generator generalization check. Account resampling
does not measure uncertainty over environments, languages or intent templates.

## Primary change

Charge one label for the first unfamiliar *observable* state visited in a
feedback episode, at most one per attempt. Keep the old 33-label budget as a
ceiling. Compress the stage-0 identity options and stage-1 order query, and
the Cartesian product of four known request indicators and four order states,
into 19 distinct one-hot coordinates. No coordinate for an unknown or multiple
request. No user IDs, hidden intent labels or next action in the projection.
The request recognizer is fixed by features.cues before A. A positive response
is required by the simulator before any write. On encountering a new state
after consuming the per-attempt budget, use the previously frozen combined
teacher head, without additional supervision. When the first previously
unseen state of an attempt can be labelled, ask the feedback oracle and
take that action. Preserve label counts and all mistakes, including the cost
of the teacher query. No feedback oracle in evaluation.

Train a zero-intercept ridge readout with penalty 4 on the new coordinates,
using deterministic Q24 rounding. No action is permitted by a zero or tied
row. Compare this student with a direct memory table, a passive sample with
exactly as many labels and the same representation, a strategy that transfers
the old combined teacher only on unobserved states, all the A arms, and the
shared handcrafted rule. Report the untrained condition separately. Score
the final policy using the Rust readout and cross-check the memory table.

## Panels

All lists below follow the order status, cancel, address change, return.
Every B account receives the same templates. The primary estimate is the
score on familiar vocabulary. Report two stress panels even if the primary
is negative. No panel determines which model is reported. No pooled count
across the three panels. Use the paired account bootstrap from A. Include
unavailable states, incorrect writes proposed, approved writes completed,
declines and the fraction rescued by the old head. A zero account interval
does not establish population certainty.

- Familiar vocabulary, new wording. "Where is my purchase?", "Void this purchase.",
  "Deliver to a different destination.", "I need to send it back."
- Unseen vocabulary. "Give me an update on the parcel.", "Scrap this purchase.",
  "Reroute the parcel to my new home.", "Take these goods back."
- Conflicting words. "Do not cancel it. Track this package.", "I am not asking for status. Cancel it.",
  "Do not return it. Change the address.", "Do not change the address. Return it."

No new synonyms or negation parser may be added after registration. Report a
separate follow-up sensitivity curve allowing one structured clarification
only when the request indicator is not unique. At a successful clarification
only the intended request is disclosed by a simulated menu response. Keep
status, consent, arguments and guard unchanged. Use deterministic response
subsets of 0%, 25%, 50%, 75%, 100% by account rank on SHA-256 of compact JSON
["clarify-v1",uid]. Round down counts. No answer is a failure on the same
denominator. Charge each query including unanswered queries, and report
efficiency at prices 0, 0.05 and 0.2 per query. Clarification adds a turn,
so these results cannot be counted as the three-decision primary test.

Do not call any prior task fresh, present an oracle intervention as free,
or infer production safety from the guard. The point is to measure what
is learned from trajectories once a deliberately narrow representation is
provided. An exact table is expected to be competitive with a neural head.
