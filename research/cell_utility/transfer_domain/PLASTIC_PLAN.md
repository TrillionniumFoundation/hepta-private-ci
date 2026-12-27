# Grow conditional connections on finished tasks

Exploratory. All panels and base-rate failures are known. Reuse the original
three blocks for each agent and exclude all 16 update tasks. Use only the
64 frozen features before each assistant decision. No current label, reward,
agent, task identifier, action content or protocol is available to the model.
No source labels or pretrained arm in this control. Combine only binary
histories and already observed labels from the stream.

Test whether specialization has value against a correct rolling linear
baseline. Predict each task before ingesting it. Retain only the latest 16
finished tasks for each trajectory stream. Beginning at 16 finished tasks,
recompile a candidate tree after every 8 tasks, from those 16 preceding
tasks. Use the first 12 for proposals and last 4 for split selection.
Each leaf is a 65-by-2 Q24 ridge head with bias and penalty four. Choose at
most two internal nodes. For each current leaf consider all 64 binary bits,
require both children to have at least 16 training steps, choose by the
largest reduction in training SSE of two constant predictions. Fit child
heads only for that proposal. Require a strict improvement exceeding 0.005
in task-average validation accuracy on the four selection tasks. Greedy
repetition can reuse those four, which are not a test set. Refit the
resulting structure on all 16. Recompose from scratch at each refresh to
allow pruning. For the first 16 tasks refit a single head each task from
all preceding history. First task always replies.

Controls include an unsplit head using the identical refresh points and
training data, a fixed role split with pooled fallback for absent roles,
and the majority of the last task. Secondary variant gives each task equal
total mass for each observed class in that task, keeping total training
weight equal to its number of steps. Single-class tasks receive original
weights. Fit both single and growing heads with those weights. Use ordinary
task accuracy for validation in all variants. Check every deployed Q24 head
via Rust on scored inputs. Report the same task accuracy and within-task
minority metric as BASE.md plus topology changes and budgets.

Primary test is whether the unweighted growing tree improves on the
unweighted single head in **both** measures for both agents in the original
order. Report the failure if not. Also test memory across the return of an
old protocol with order op, no-user, op. Use a separate final op block drawn
from the second half of its task keys, reserving first half at the start.
No resetting state at block transitions. All results are conditional on
the reused public population.
