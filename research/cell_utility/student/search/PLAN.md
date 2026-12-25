# Read-only search after a simulated retail handoff

Can a student taught by two archived agents identify the exact set of
orders relevant for requested changes, then stop reading? Use public
[retail episodes](../../PROTOCOL.md) and the same fixed
[local toolkit](../retail.py), without writes. All accounts are
fictional. This is a subproblem after a trusted host has established
the account and provided a roster of order handles. No user lookup
or real service interaction. No private information, user messages,
weights, inferred identity or identifiers in reports.

## Known selection facts

The three embedded task lists agree. A task is in scope if the
published evaluation actions include at least one change to a specific
order and all such orders belong to the same account. The condition,
account and reference order set are extracted by the harness. Never
provide how many or which orders are targets to the student. Initial
audit found 69 training and 33 evaluation tasks, the latter with 23
unique accounts. Thirteen evaluation accounts appear in training
tasks. Remove *all* evaluation accounts from training, use no task
labels for fitting, retain the simulated teachers' successful action
traces as demonstrations. These public tasks have been exposed in
other analyses. The new unit is the entire evaluation account.
Eligibility and account are oracle conditions and cannot define an
end-to-end task success claim.

## Learning and execution

Input is the concatenated visible user utterances up to the first
order read, first order change, or assistant handoff, whichever is
first. If there is no such call, use the first user utterance alone.
This is a recorded handoff point, potentially influenced by teachers'
earlier questions. No teacher utterance, output, evaluation action,
tool argument or tool result is a student feature. Compare a first
user utterance only diagnostic. After handoff generate every next
order read from the student. Never consult another demonstration for
that episode. Run the actual undecorated get_order_details method
only on that roster. Mask the result down to status, matching title
or option words and the presence of a visible order mention.
Withhold all other fields. For each training demonstration that
actually attempts a change to at least one of its own orders, let the
teacher labels be the set it tries to change, even if this differs
from the reference. Read all candidate orders on these training
accounts to construct classification and stopping examples.

Order roster by explicit user mentions first with a task-independent
randomized tie order. After each read, two fixed-feature ridge
readouts with regularization 4 including bias, quantized Q24, estimate
membership of the current order and whether a target remains among
the unread. Train via integer sufficient statistics per teacher,
verify order-independent merge and withdrawal. Feed the second
readout observable status and lexical summaries, never teacher
membership or completion. Freeze feature code and training counts
before evaluation. First endpoint: include at >=0.5 and continue
at >=0.25. Compare exhaustive reads using the same membership model,
only one read, single-teacher versions, unconditional all orders,
explicit mentions and a status plus text rule, with and without
early stopping. Include true reference eligibility in no student
decision. Report first failure type, number of reads, equal account
and task success, precision and recall, task overlap of teachers'
proposed changes with the reference, and results under changed
roster order.

Primary panel o4-mini. Also run GPT and Claude all four trials per
task without selecting successful trials. Macro = mean over trials
within task, tasks within account, accounts. Primary success is exact
order set. Require improvement over the stronger of two exhaustive
non-learned rules (explicit mention and status plus text) in o4 and at
most 5 percentage points worse than exhaustive learned selection in
all three panels. Require >=10% reduction in reads vs exhaustive
search in each. Jointly test these seven margins by whole-account
bootstrap, 10000 draws, same indices, seed 24122725 and Bonferroni
percentile intervals. Select the stronger rule anew on each resample.
No fitting to these margins. No settlement, publication of agent
outputs or production use.
