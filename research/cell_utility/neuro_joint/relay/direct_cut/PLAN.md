# An exact hindsight ceiling for deterministic first-mask switching

Use the [fixed public task matching](../direct_matching/PLAN.md), frozen
order GPT to Claude to o4 to GPT, all held trials, cost .10 per switch,
unchanged terminal definition and the three-byte approved first-user
cue mask. No training, deployment or new permissions. The archived
outcomes can be used by a hindsight optimization. A deployable agent
does not have them.

## Information restriction

For each original task its four alternate outcomes may be assigned
in any order. Choose a deterministic switch bit for every distinct
allowed input before this rearrangement. Identical authorized input
requires the same decision. A missing first input must retain.
No per-task, trial, future, reward or alternate identity is a feature.
Only compare these declared contexts.

* A separate mask map in each of the six known service panels.
* One map per domain shared across the three teachers.
* One map per teacher shared across domains.
* A single mask map with neither teacher nor domain.
* Without the mask, one constant per panel and a single constant.

Panel and teacher are explicit context costs. They never affect the
mask itself. Show the equal-per-trial and equal-per-panel means, with
equal weighting of the four trials within each task. As a deliberately
inaccessible upper comparison allow different decisions for every
record. Report the earlier 32-pair gate for the separate-panel case.

## Optimization and certificate

Maximize worst-case net gain over arbitrary within-task permutations.
Derive an exact maximum closure or equivalent s-t cut, using integer
rescaling. Verify all edge capacities, flow conservation, equality of
flow and cut, and reconstruction of the objective on the selected
side. Cross-check by enumerating all deterministic policies and all
task assignments on small synthetic cases including a strict loss
from merging two inputs. Do not save per-record decisions, task
memberships, prompt masks or reward rows. Keep aggregate objective
values, certificate checks and a deterministic verifier.

Also bound the best map under uniform random independent assignment
and under fixed same-trial assignment. With the latter, compute a
separate sensitivity where unequal or missing first-user text
makes the alternate outcome unknown in [0,1]. Use the earlier
explicit simulated prompt-equality audit, never as an input.
Keep same-text trial counts separate. Each maximum may use its own
hindsight map. A positive maximum cannot establish that training
recovers such a policy. A zero robust maximum rules out strictly
positive guaranteed gain for that deterministic feature class and
the given adversarial reassignment model only. Time construction,
optimization and certification separately and check two replays.
