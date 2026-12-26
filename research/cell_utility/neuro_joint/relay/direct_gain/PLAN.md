# Compare the next teacher's incremental reward with the current teacher's risk

This is a follow-up on the same exposed simulations as the
[first-mask study](../direct_outcome/PLAN.md). Keep the same teacher
cycle, domains, split, three-byte first-user feature, exact terminal
success rule and six training designs. A record contains one original
first mask and both teachers' success bits for the same task and trial.
A 32-pair arm uses 64 terminal labels, a 64-pair arm uses 128.
Do not treat observing another teacher's outcome as a free label.

Use the unchanged centered ridge penalty and intercept convention.
Before scoring, fit original success y, alternate success z on the
original input, and direct contrast z minus y. Verify the exact joint
identity of their unclipped linear outputs on coefficients. Predict
replacement if and only if the unrounded direct contrast strictly
exceeds c. Also report the effect of clipping separate success models
before differencing. Missing original input always abstains.

## Matched decisions and cost

Use c=1/10 as primary, zero and 1/100 separately. For each panel compare
the mixed 32-pair fit to these policies.

1. Use the same training pairs but only their intercept difference.
2. Use all target or all source pairs at matching total pair count.
3. Switch on the original teacher's forecast strictly below one half.
   It only needs half the training labels. Include a same-label-budget
   version on 64 original outcomes and the previous cost-free diagnostic.
4. Retain the original teacher throughout, always switch, and commit
   to one teacher using calibration means including cost.
5. Count-match random reassignment over the panel and within each
   original task using exact conditional expectations. Shift alternate
   trials within each task by one as a pairing control.

Net score is realized archive success minus c per replacement, averaged
first within task then uniformly over tasks. Record count, gains and
losses, extra teacher launch and assistant-turn cost. The approval
budget and action names are unchanged. Compare primary mixed contrast
to its paired constant, the target-only contrast and the same-label-
budget original-risk gate under the primary cost. Require positive
lower bounds on all eighteen paired task-level advantages using 20,000
draws, seed 26131102 and Bonferroni tail .025/18.

## What matching does and does not imply

Report all paired tasks. For a separate, explicitly simulated local
matching audit on the public archive only, compare the two first-user
strings byte-for-byte without retaining either string or a digest.
Partition observations as exact text match, equal first cue mask with
different text, different mask, or unavailable. Record per stratum
how many tasks, trials, switches and task-weighted net gains. Include
both same-trial and shifted-trial partners. No text, alternate mask,
matching stratum, future information, task ID or teacher name enters
the predictive feature vector. Use only aggregate outcomes.
Success of a different archived episode is not a causal continuation
or an executed handoff. Check a synthetic case where raw failure and
comparative advantage force opposite decisions. Lock implementation
and fitted coefficients before held scoring, and replay twice.
