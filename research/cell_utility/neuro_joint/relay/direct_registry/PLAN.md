# Choosing a finite receiver catalog in public replay

Retain the [incremental observer](../direct_observe/PLAN.md), full
official registry and previous eight-task GPT learning run. Each
receiving host independently pre-approves its own whole action set.
A budget here is its number of allowed aliases, after initialization.
The simulated training source and full replay require separate,
potentially broader approvals and are not charged against this
receiver-side budget. This is a design comparison on the same exposed
public archives. No real devices or sessions.

## Fixed selection and splits

Use the remaining GPT training task keys for policy development.
No held tasks or actions contribute. Number the original declared
airline and retail actions by prefix.ACTIONS, excluding reply. For
every integer approval cap b from 1 through the catalog size measure
four policies using exactly b actions.

1. Select the set maximizing task-weighted target-row coverage,
   with the entire episode required to pass. Ignore predicted
   correctness in the selection. Include all parallel siblings
   and actions after the last target. Tie break by the smallest
   integer mask, least significant bit corresponding to action 1.
2. Rank actions by the number of calibration episodes containing
   each action, then by increasing original action index.
3. Take the first b actions in the pre-existing official order.
4. Compute the exact uniform mean over all b-element subsets.

Also show the eight-task training dictionary from the earlier replay
at its actual size. Do not infer semantic eligibility from counts.
Unknown actions always stop the observer. The primary cap is half of
all actions, rounded up. Use every original held trial for all three
teachers. Show the best coverage achievable with retrospective access
to the held action masks only as an upper bound. No held-out optimum
is applied to a receiver.

## Outcomes and checks

Report task-weighted complete-episode target-row coverage, episode
coverage, usable prediction coverage and charged binary disagreement
on all targets as previously defined. Each unrepresented target counts
as one error. A correct hint is useful only if the entire episode and
the named prediction are allowed. Include the reply-only control and
the earlier full and restricted profiles. Derive the exact finite
distribution of all subsets using subset sums and verify the uniform
expectation independently. At the primary cap actually replay the
selected receiver in the existing local host and check individual
rejections, usable hints and aggregate coverage against the subset
calculation. Validate against independent exhaustive enumeration on
small synthetic cases, including a case where individual action ranks
select a strictly worse set. Re-run with fresh temporary storage.
Report application bytes, process and wall time separately.

Do not claim an improvement unless the primary policy is strictly
better than both action frequency and uniform approval in both coverage
and charged loss in all six teacher/domain panels. This descriptive
criterion cannot establish transfer to other hosts, accuracy of action
semantics or a production consent process.
