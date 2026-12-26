# Partition transfer to archived assistant actions

This is a new method on an exposed benchmark. The separate cell_utility branch
has reported on these archives already. Its published visibility rules and
prior negative evidence are known. Do not treat these as hidden tasks, task
completion, action authorization, causal value, actual tools or real users.
Before downloading the episodes for this study pin the following design.

## Observation and update unit

Use the three default simulated telecom panels from Sierra Research tau2-bench
commit 9daa383b5fe51615248e320759c86a9e100ba5fa. Verify all three object IDs
in the published transfer implementation. Use only the 64 binary predictors
from the visible assistant projection in hepta-private-ci at
974ec69c9cb7e845bbf2c684246c29fd3efa304d, plus the intercept. No current or
future action, message text, parameters, task identity, reward or metadata as
input. The previous assistant's visible action is part of the next prefix.
Drop user-side calls and tool results addressed to the user, retain assistant
tool results. Score only assistant messages preceded by a retained user or
tool message. The outcome is whether the assistant message calls any tool.

Order distinct tasks by their first appearance in each original archive.
Fit, predict and score separately for each teacher, without reuse across
teachers. Hold all trials of a task together. Make the entire task's forecasts
from previous completed tasks. No within-task parameter updates. Score all
tasks including the first, with equal task weight and report step-weighted
loss separately. The order is a simulation of delayed feedback, not production
chronology. Never publish raw examples.

## Methods

Use Laplace-smoothed overall, previous-role, and four-context empirical
frequencies. Context = twice the previous-tool flag plus the at-least-five
previous assistant messages flag. Let q be the previous-role frequency and c
a single linear ridge prediction using the 65 predictors described above.
Fit on all prior rows with regularization 4 centered at the constant 0.5,
including the intercept, and clip to [0,1]. Solve normal equations in float64.
Add a strong alternative fitting separate ridge predictors by previous role.
Round predictions to Q22 nearest, ties even. Include the arithmetic mean of
q and c. All regression methods are host controls, not full HIA programs.

Mix q and c using the 15 frozen partitions and actual HIA state and union
kernels of the sensor study. No carry across teachers. Retain the same prior and unscaled per-step state. Abort on overflow.
Use one-vote-per-task averages of previous squared probability errors for
partition selection. Compare the discrete leader, uniform and exponential
pools of the 15 experts, using rate 1/2 as before and the same tie-breaks.
Additionally mix the three simple frequencies, two regressions, equal blend
and the 15 fixed partitions with rate 1/2 from uniform initial mass. Round
all aggregates to Q22. No hyperparameter changes between teachers.

The primary hypothesis is that the 21-component exponential pool has lower
mean task Brier loss than every nonpartition baseline and both fixed partition
extremes for each teacher. Also report every fixed arm, the hindsight best
arm, the cumulative regret against it, hard accuracy (tool iff p>1/2),
balanced accuracy, switches and HIA operation counts. Check the theoretical
task-level exponential pooling regret envelope separately from the empirical
win criterion. The same tasks occur across teachers. This study does not
certify a generalizable gain, or evaluate a system that produces the actions.
