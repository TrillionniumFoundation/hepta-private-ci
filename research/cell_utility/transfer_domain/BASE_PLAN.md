# Distinguish switching from following the action frequency

This diagnostic uses the already disclosed six workflow variants. Retain the
16-task exclusion. Reuse the same six policy scores. No new training. Keep
the exact primary block order and 256 random permutations of individual
task × protocol units with seed 24122604. Task means are the primary units.
For each order compare these policies:

1. Expected fixed share with all six heads and the same two rates.
2. The same fixed share using only two constant actions.
3. The same fixed share with all eight choices.
4. Choose one constant action from the previous task's majority, and another
   from the previous eight tasks' mean tool rate. Default reply, including
   ties, no state within a task.
5. For a one-call learned baseline, use an exponentially smoothed tool
   proportion after each preceding role, updated only after a complete task.
   Give the previous mean and latest observed rate equal weight, initialize
   both to 1/2, skip a missing role and predict reply on ties.

Report expected task accuracy and step-weighted global balanced accuracy,
including all steps, plus accuracy on the minority class determined inside
each task with both classes present. For ties in class counts, use both.
Balanced accuracy against a changing prevalence can still reward switches.
The minority metric is diagnostic only. None of the policies see the
current task's eventual label distribution or protocol. Verify identical
six-policy results in the original order. Store only aggregates.
