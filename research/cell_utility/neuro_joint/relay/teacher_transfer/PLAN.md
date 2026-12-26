# Does combining two external teachers help at equal feedback volume?

Use only the six local public τ²-bench simulations pinned by
[inputs.json](../../../inputs.json), airline and retail with GPT-4.1,
Claude 3.7 Sonnet and o4-mini. This corpus was used in other studies.
It is separate from SGD training. No new external actions, prompts,
user traces, teacher queries or reward filtering. Keep all three
[original B models and Q8 feature maps](../native_edit/PLAN.md) fixed.
Fit a fresh correction for each simulation arm. Do not include earlier
A feedback or use the independent B calibration experiment's models.
Freeze source before projecting training episodes and fitted states
before scoring target episodes.

## Shared split and visible history

Require identical sorted task digests across all three teachers within
each domain, four distinct trials per task and identical task-trial
rosters. Use prefix.split once per domain. Exclude every held-out key
from all donor fitting, regardless of teacher. Training reads the
pinned archive and validates its task roster but only projects rows of
training tasks. No held-out task features, labels or outcomes inform
the correction. In each of six target panels use only the other two
teachers as donors. A teacher participates in other panels, never as
a donor to its own evaluation.

Filter the event stream by transfer_domain.visibility.keep. Score
only assistant decisions immediately following a visible user message.
Use the same user token hashing and 64 structural features as the SGD
gate with previously visible assistant action names, user count, visible
tool response count, tool streak and prior parallel flag. No teacher
identity, task key, reward, future observation, response contents or
current action enters the input. A positive label means any tool call
on this assistant turn. Keep the first call name as subsequent history
when several are issued. Report excluded events and action frequencies.
This tests an immediate call-or-reply choice, not task success.

## Equal sample controls

For each target, pair the other two training archives by task. Within
a donor task order the available user decisions by within-trial
decision position, breaking ties by sorted trial ID. Use the largest
even count m up to the smaller available donor count. Omit tasks with
m=0 and report exclusions. Single-teacher arms each take exactly m
labeled events. Primary two-teacher arm uses the first donor's even
positions and second donor's odd positions within those m events,
counting from zero. The complementary arm reverses parity. Thus each
pair model uses m/2 events from each donor and exactly m total for
the same tasks as each single. The complementary panels cannot be
combined into a single prediction. Keep the donor list in fixed order
GPT, Claude, o4, omitting the target.

Use the same fixed 241-coordinate mixed-precision ridge correction
with penalty four. Fit once on each selected training matrix, clipping
only final predictions. Compare no adaptation and an intercept-only
residual fit at the same penalty, and give a constant probability
control based on the training call rate. Disclose matched training
and held-out target call frequencies, conditional error for calls and
replies, and the risk of a difference in policies. Do not fit to target
call frequencies.

## Evaluation

For each target task pool all its eligible trial steps, average loss
within that task and average over held-out task keys equally. Average
the three locked SGD seed losses, not their probabilities. Do not
treat the four trials or repeated teachers on a task as independent
tasks. Compare only the primary pair to both individual donors using
10,000 paired task-level bootstrap draws with Bonferroni tail division
over twelve comparisons. Report all point comparisons including the
complementary pair, hit rate at strictly greater than .5, and Brier.
Also report sensitivity after excluding target episodes with an entire
tokenized visible user history found in either training donor archive.
Report every removed episode and task count in aggregate.

Require zero task overlap, matched counts per task and across arms,
no future feature leakage in mutation tests, and explicit costs.
Report whether the primary pair beats each single donor on every
panel, with separate confidence checks. Keep all failures and
selection-order sensitivity. No settlement or generalization claim.
