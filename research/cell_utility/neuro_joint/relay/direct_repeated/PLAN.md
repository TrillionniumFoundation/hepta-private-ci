# Repeated public service tasks with one teacher observation per round

Return to the six pinned public τ² simulations in [inputs](../../../inputs.json)
and the existing domain-local two-thirds train split by task digest.
Use GPT-4.1, Claude 3.7 Sonnet and o4-mini archives in that order.
Report airline and retail separately and task-weight the union.
These archives were studied previously. There is no claim of unseen
public data, identical prompts across teachers, new sampled users or
counterfactual success on the exact same dialogue.

## What is visible

A recurring simulator task key is known before service and supplies
the link to its previous trials. It contains no text or labels for
the learning rule. Treat ascending stored trial number as the order
of four opportunities. This is an analytic ordering. Check recorded
times, seeds, user configuration, environment metadata, initial state,
task definitions, first user messages and tool action sequences
for overlap across trials and teachers. Report missing fields and
the fraction of successful pairs with identical tool names and
exact visible action paths. Equality of metadata cannot establish
independence. Do not emit raw trajectories or task identifiers.

Train global teacher rates on training tasks only, giving each task
and trial equal weight. A fixed domain leader takes the largest rate,
ties by the declared model order. Also use all three constant teachers,
and a fixed random mixture with weights proportional to the rates.
Report expected score for the fixed mixture without claiming an
actual extra interaction.

## Four calls for each policy

The primary policy tries each teacher once, in decreasing training
rate order, on the first three opportunities. It observes only the
binary terminal reward of the selected trial. On the fourth it picks
the maximum smoothed mean (p+z)/2 with a unit of prior mass at
that teacher's training rate p and a single observation z. Charge
all three exploratory calls. Compare with six possible exploration
orders, a policy that uses the same exploration but ignores rewards,
and a fair synthetic reply for each observation averaged exactly over
all eight bit patterns. The primary choice uses one order fixed by
training data. An additional causal greedy arm starts from those
same priors and maximizes (p+successes)/(1+calls) after each chosen
reward, allowing repeat choices. No updates cross held-out keys.
Where the task key is unavailable the fixed prior leader is the
control. A same-domain no-key streaming baseline may pool only
preceding selected calls with one prior per teacher, traversing by
trial number then task digest.

Freeze training summary before the held-out replay. Freeze the choices
for the fourth observation before scoring the terminal trial. For
the no-key control evaluate one full round of all test tasks before
starting the next, with fourth choices fixed before receiving any
fourth label. Preserve this latency in the score. Also evaluate
post hoc best static teacher and full-archive per-task or per-turn
oracles separately. Report the main fourth-call and all-call paired
differences to the training leader, task signs, task bootstrap
intervals and the sensitivity to each held-out domain and exploration
order. Use 20,000 paired task resamples within each domain with a
fixed integer seed 91307 and include a stratified union. No test
data are used to select the trained leader or exploration order.

## Expenses

Report switches for all four choices, with the first call compared
against the trained leader. Subtract 0.10 per switch as a separate
sensitivity case with exact break-even where applicable. Compare
recorded teacher-call and user-simulator costs only where available
for all relevant choices. These fields are metadata, not proof
of current API prices or real payments. Include a compact sender
rule, counts or chosen teacher id and acknowledgement cost under
an explicitly preinstalled task context, plus the extra bytes if
one must announce an opaque 32-byte task identifier. No real network
or external model calls. A switch, extra byte or installation charge
must not be counted twice across equivalent descriptions.
