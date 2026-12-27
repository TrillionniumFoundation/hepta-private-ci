# Leave an entire service domain out

Pre-register before materializing or reading the telecom result blobs.
The original two domains, all old summaries and both hand-built retail
templates are exposed. No telecom step, reward, task label, tool success or
teacher performance has been inspected for this study. Only the filenames
and blob IDs were enumerated at 9daa383b5fe51615248e320759c86a9e100ba5fa.
This is a development test of a small reusable decision, not a new language
model, end-task evaluation or a validation panel for the Chain.

## Data and outcomes

Keep the original 109 training tasks, GPT-4.1/Claude 3.7 successful
demonstrations, same teacher eligibility, same prefix positions, 7,725 steps.
Predict **any tool call versus a text reply** at the next assistant message,
only after a tool or user message. Retain first-tool names only in past
history. No arguments, free text, identity, outcomes, token counts or future
fields in the representation. User-operated tools may occur in the new
domain. Retain their returned tool event in the history, never treat a user
action as an assistant prediction. Never consume an evaluation example for
parameter updates in the zero-shot study. No attempt to identify which tool
or how to invoke it in this binary study.

Primary panel is every scorable step of every o4-mini default telecom
episode, with equal task weights after pooling steps within a task.
Confirm descriptively on GPT-4.1 and Claude 3.7 default telecom, without
claiming independence across agents. Predefined held-out Git blobs:

| agent | default telecom blob |
| --- | --- |
| o4-mini | 17d091253fb096b00dfa62a1e8858cdbdae1e007 |
| GPT-4.1 | bce33ce98057cb58d22815d328396d41bf9ef1ba |
| Claude 3.7 | 25242a9374cc025c219fbd7b8eec94d48acd8ac5 |

Primary model is a shared ridge readout on the joint training histories,
split into two heads on the preceding user/tool role. Penalty 4 includes
bias, Q24 nearest even and abstain on ties. Primary contrast is against the
same pooled single head. Additional controls are both constants, a
role-only training majority, the opposite of the previous action type,
each single teacher, each source domain and majority of single-domain
scores via their arithmetic mean. All choices will be frozen before
materializing the three target archives. Store exact input identities and
model commitments. Include all failures. Report empty episodes, null or
unsupported roles and ambiguous model outputs, no silent substitution.

Measure equal-task accuracy and paired differences, counts of wins, ties and
losses. Also report tool precision, recall, balanced accuracy and each
preceding role separately. Target prevalence and role change are diagnostic.
Task bootstrap of 5,000 resamples, seed 24122602, is conditional on the
realized task set. The task generator can reuse the same users or scripts.
Do not interpret the intervals as a proof of true user independence.

Any within-telecom fitting after disclosure is a separate exploratory study.
Keep the telecom workflow archive untouched for a possible follow-up.
