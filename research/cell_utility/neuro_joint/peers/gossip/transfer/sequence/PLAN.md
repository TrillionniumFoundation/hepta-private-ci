# Local sequential feedback under overlapping tasks and domain changes

New **prequential**, retrospective use of exactly the three already exposed
archives from [policy](../policy.py). Do not revise or refit the original
92-task fit and 93-task validation panel from score feedback. Reconstruct
the same balanced and concentrated fit, balanced validation, 48 receivers,
eight allocation seeds and four paired layouts as [local_gate](../local_gate/PLAN.md).
Use the six-bit Ward and price-matched random cluster protocols. Export no
validation or stream feedback. The only new learned state is a local mixture
of the frozen local refit and one frozen organized forecast.

Metadata check before locking: all 372 score trials have distinct recorded
start timestamps within their archive. The stored times suggest sequential
airline, retail, telecom blocks and overlapping sessions. Keep those times
as **relative replay times** after provisioning the already frozen models.
Some training cases were originally generated later than stream starts.
This is not a prospectively trained calendar split or new independent test.

## Observability

Run four separate single-trial simulations per receiver. In each simulation
a receiver sees exactly one trial of each of 93 blinded score tasks, in all
domains, once. Other trials never feed the same state. Average over the
four independent state resets, not as new users. A fixture chooses which
trial to deliver, orders starts, and only after each completion can release
that trial's observed assistant action types. Independently reconstruct
them from the agent-visible messages and check against the archived binary
tool-versus-reply labels. No outcome success, hidden user tool events,
tokens, evaluator reward, task identity, source, workflow length, duration
or future input is a gate feature. Select before the first prefix of a task
and keep its weight fixed; evaluate each prediction on its own earlier
visible prefix. Earlier model actions can enter later inputs as history.
A trusted offline fixture can prepare the frozen candidate probabilities.
Keep scorer, scheduling and locally released feedback separate in code.
This tests visible events in public simulations, not actual external users.

## Algorithm and clocks

Use the same per-task quantities A (mean squared candidate difference)
and G (candidate Brier improvement over local refit). Let B=(A+G)/2.
At each start choose clip((lambda/2 + sum B)/(lambda+sum A),0,1)
over previously released tasks only, lambda=1/4. Compare refit, pure Ward,
fixed half, the same clock on random groups, logistic(8 sum G), and no
feedback. Include a best fixed interval weight and separate per-task
label oracle as ex-post Brier lower bounds, never predictions.

* Primary clock. Start in archived order by timestamp in each trial,
  receive all prior events whose end is strictly before this start.
* Delay. Add 60 seconds to each recorded end.
* Sparse. Only one-based starts 4, 8, ... release feedback, at recorded end.
* None. Never release. Verify exact fixed-half equality.
* Immediate. Same recorded start order, ideal serial completion after
  each task even when times overlapped. This is a counterfactual clock.
* Order controls. Counterfactual serial immediate reverse, sorted blinded
  keys across all domains, and eight seeded random permutations 2412435
  through 2412442. Keep every task exactly once per trial. Report order
  sensitivity without increasing independent sample size.
* Home-only. Also run each receiver on just its original domain's tasks,
  starting fresh with the recorded clock. Separate cross-domain transfer
  from the effect of carrying stale state into a new block.

Derive and check a deterministic regret bound versus the best constant
for immediate feedback, then a penalty for missing or delayed feedback.
Report block transitions, initial and final weights, feedback counts, worst
regrets, and the original fit-protocol byte cost. State any need to retain
in-flight predictions. Use a forced label change to test the absence of a
current-label route into the weight and no use before settlement.

## Decisions

For balanced and concentrated fit separately, use equal tasks and receivers,
averaging trial resets, deployments and the 48 receivers per task. Require
primary strictly lower mean Brier than fixed half overall, no hit loss over
0.5 percentage points overall or in any domain and at most +0.001 Brier
inside every domain against fixed half. Also report pure local, pure Ward,
random-group, sparse, delayed, serial, order and home controls even on
failure. Highlight first eight starts of each natural domain block. Show
paired per-deployment sensitivity. Do not present independent-task
bootstrap inference for stateful prequential errors, or confuse a realized
feedback advantage with useful-work verification.
