# Ward under task reshuffling, skew, correlated trials and replicas

This is an exploratory follow-up on [the exposed 48-endpoint result](../directions/README.md).
Use only its three pinned GPT-4.1 mini base simulations. Do not read
any other archives. Freeze the existing boundaries of 92 fit, 93
validation and 93 test tasks, with exactly four simulated trials per
task. Repartition only fit and validation. Do not inspect the test
partition in this run until all methods and memberships are fixed.

## Who owns the same evidence?

Within each domain independently permute fit and validation task indices
using NumPy default_rng and seeds 2412386 through 2412393. Keep the same
permutations across ownership rules. Use exactly the same training,
validation actions and 48 logical slots across the following three
conditions. Validation weights are equal per local task and trial.

* Shared. Four roughly equal task shards. Each task has one trial in
  each of the four endpoints of its shard. Four endpoints thus see
  different actions for the same task identity.
* Skew. Assign n-3 tasks to one shard and one task to each of the
  other three. Keep the same heavy shard for fit and validation within
  a domain. Keep the same trial-sharing rule. Compare equal-receiver
  scores with training-task-weighted and separate small/heavy scores.
* Exclusive. Partition the tasks across all 16 endpoints of a domain
  with sizes differing by at most one. Keep all four trials of every
  task with the same owner. The smaller number of distinct tasks per
  endpoint and the change in per-endpoint trial coverage are explicit
  consequences, so this does not isolate a pure causal identity effect.

Separate negative control. Fit the original 12 domain/trial states on
their complete fit and validation splits and repeat each four times.
This repeats exact model states and evidence. Compare full fitting of
48 copies to 12 originals with normal and quartered ridge. Do not count
copies as new information, training actions or people.

## Frozen comparison

Use the exact previous Ward, coordinate and equal-byte random tree
implementations. Use canonical positions and three independent random
permutations per assignment, with paired tree positions across methods.
Use the assignment seed and position draw to derive random memberships,
without selection. Reference direct full, solo, local refit and both
count-only controls. Verify at least one live 48-process canonical tree
for each of the three ownership rules. Account for actual communication,
possible support fallback and extra fixture I/O.

Evaluate every domain endpoint on every held-out trial of that domain
in all rules, including replicas. Average losses within the task and
over trial, receiver and then assignment/position draws. Never average
predictions before scoring. Each task contributes once to a domain
estimate. Preserve tie handling. Report paired whole-task 95% intervals
with 4,000 draws, seed 2412267, assignment and topology sensitivity,
and the number of deployments passing all domains. Repeated uses of
the same test tasks are never independent evidence.

Primary descriptive pass requires mean Ward task Brier increase at most
0.001 and hit loss at most 0.005 versus direct full in every domain of
each of the three ownership conditions, and at most 14,850 peer bytes
per Ward deployment. Also report all negative results, training weights,
and limitations of comparing to the earlier trial-aligned endpoint score.
