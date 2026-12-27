# Resolving the terminal four-head decision

After seeing the 16-action experiment in ../structure, test a different,
convex terminal loss on synthetic observations. Fix the mean of the four
per-head losses already in model.losses. Evaluate its entropic risk at η=2.
Report exact semantic recovery separately and retain the old nonlinear utility.
Compare MAP, the posterior mean, independent per-head exponential tilts and
a common exponential tilt. For applications demanding a shared discrete
meaning, also test the hard common code minimizing the new objective and a
line search preserving the MAP decision. Do not select the objective by
results. Report conditional primal-dual gaps and observed risk.

Fit the same structural model on 4,096 new noisy samples of the 60 known
codes, seed 764414. For each of those codes and the four excluded codes test
normal and shifted noise (1,024 samples per group, seeds 764415–764418).
Use text, audio, video, image in order with the fixed stopping threshold
from ../structure/FOLLOWUP.md, with η=2 and price .005. The threshold is
a fixed policy here, justified for binary success only. No access charges
vary across terminal actions. Timing of the extra planning must be assessed
separately. Ground truth for scoring and drawing inputs may never be passed
to the planner. Synthetic codes and noise laws are shared with the earlier
experiment. This is a within-task replication.
