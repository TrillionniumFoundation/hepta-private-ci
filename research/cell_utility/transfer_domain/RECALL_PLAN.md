# Recover an old skill without receiving a task type

[Rolling tree data](plastic.json) show very small improvements and poor
retention at the second occurrence of op. This follow-up is exploratory
and uses the same exposed order. Compare two bounded state strategies that
each fit exactly one ridge head to at most 16 earlier tasks on every task.
The first retains only the last 16 tasks. The second has two FIFO queues
of length 16 each. After a task finishes, assign its complete statistics to
the queue indexed by whether that finished task has a strict majority of
tool calls. The next task uses the queue of the last completed task. Only
the first task defaults to reply. The gate uses **no** labels or protocol
identifier from the task about to be predicted. Disclose the 2x possible
storage, a 32-task undivided FIFO control and a two-queue control using
the parity of the completed task index. No raw histories need be retained
for refitting. Report the size of stored sufficient statistics and the
number of distinct heads.

Test original weights, halfway interpolation of original and per-task
class-balanced example weights, and fully balanced. For each task keep
mass fixed. Use the identical ridge-4 Q24 setup, Rust cross-checks and
task and minority measures from PLASTIC_PLAN.md. Primary question is
whether the two majority-conditioned queues with halfway weights beat
a single FIFO of 16 with identical weights on both the total and the
minority accuracy of the final **return** block in both streams. Describe
the first eight tasks of that final block separately. Compare also on
the prior regular schedule and a random permutation of its task units
(seed 24122605). Do not infer a second independent replicate when a
protocol returns. Add no external publication or permissions.
