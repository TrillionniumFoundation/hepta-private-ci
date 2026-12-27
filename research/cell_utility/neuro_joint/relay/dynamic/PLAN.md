# Can eight local scalar votes route a reusable circuit for the current request?

Exploratory after the [fixed-order](../PLAN.md) and [selection](../selection/PLAN.md)
studies. The SGD train and test sets were already exposed in earlier work.
Reopen only these two splits. Keep the stride layout, prior 320 features,
127/34 files, 8,204 A and 7,938 B training dialogues, and same test units.
Current labels, actual service, dialogue index and opaque user identity
are excluded from the gate. These are virtual partitions of one example.

## Finite routing contract

Each of eight endpoints contributes one float32 projection of its 40
features, with 40 local fitted coefficients. A trusted central controller
sums the eight votes with a learned intercept, applies sigmoid, and
broadcasts one identical float32 probability to each endpoint. Both
upstream and downstream are materialized and decoded. No controller
access to the original row. Give every matched arm this same probability
as a context signal, adding (2p-1) times a shared trainable four-vector
to each update. The only graph choice is a numeric ring vs its reverse.
The dynamic arm uses reverse at p>=.5. All endpoints decode the decision
locally. Two steps or one parallel round send the same sixteen four-vector
messages as before, both on the selected topology only. Count 32+32+256
bytes per input, separately from input distribution, output reduction,
coordination, optimizer traffic and any networking. Contrast the false
accounting obtained by ignoring the 64-byte vote and broadcast.

## Learning and reuse

Seeds 2412830, 2412831 and 2412832. Retain Adam, learning rate .003,
ten epochs, batch 512, mean binary cross entropy. On A sample a reverse
ring with probability p using a shared public sequence of random uniforms
synchronized by minibatch and step. No counterfactual path consultation.
For the vote parameters add the score-function gradient (loss minus the
pre-batch moving baseline) times (reverse_indicator-p) to the gradient
through the shared context. Initialize the baseline at log 2, then update
with .95 previous plus .05 batch mean. Inspect gradient correctness by
exact two-path expectation on small artificial data. Initialize local
vote entries as independent centered normal values with standard deviation
1/sqrt(320), intercept zero and the extra context vector zero.

Freeze exactly the 321 vote scalars from A. Reinitialize all remaining
1,638 scalars on B. During B and test use deterministic threshold for
dynamic routing. Share the same initial values, batch order, fixed
controller, wire representation and scalar context across B graph arms:

* Two-step dynamic (primary), fixed forward, fixed reverse.
* Input-independent randomized direction with frequency equal to the
  thresholded A step frequency, using a separately seeded common stream.
* One-round parallel direct send with the same dynamic direction.
* A central dense control with the same frozen scalar context and
  parameter count, using the previous 320 to 5 to 4 to 1 architecture
  with the same additive context at the second hidden layer.
* Extra references, a fully trainable dense 320 to 6 to 4 to 1 network
  (1,959 scalars) and the 1,634-scalar forward ring without voting.

Freeze fit digests and direction frequencies before test. Report the
training and evaluation payload, controller assumption, runtime, per-seed
balance, disagreements, dialog hit/Brier and step-balanced accuracy.
Measure harm from reversing the chosen direction only at evaluation.
Keep per-task costs distinct from any shared controller fit or reuse.

## Joint test

On 4,201 scoring dialogues, require at least .001 reduction in mean
dialog Brier versus each fixed direction, randomized, parallel and
matched dense control, and both directions used on at least 5% of steps
for every seed. Also require at least .001 increase on inversion at
inference. Report both half-panel risks, paired intervals over 4,000
dialog resamples after averaging seeds (seed 2412833), and all failed
conditions. Reversing alone cannot establish transferable specialization.
No claim of network deployment, decentralized consensus, differential
privacy or downstream service success.
