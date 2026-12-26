# Predict before labels with incremental, single-use communication credits

Use the six matched pair panels of [teacher transfer](../teacher_transfer/README.md).
Use training tasks only. Match by the prior complete trial availability,
so this is a simulation on a known corpus, not causal sampling of users.
Each whole task stays at owner i modulo 8, where i is its prior index.
Use four waves, first with wave floor(i/8) modulo 4 and then with this
order reversed. Measure both orders, never select a winner. Use the same
eight independent local workers and native images as in
[the fixed-batch replay](../direct_socket/PLAN.md).

## Data and decisions

Begin each panel and order with intercept .5 and all other coefficients
zero. At every wave, send each owner only the new features and wait for
all eight predictions under the previously installed model. Only then
deliver this wave's labels, append rows and optimize the entire prefix
with ridge penalty 4. Retain the last actual accepted model across
waves. Require all eight installed coefficients and every returned
probability to match an arbitrary-integer reference, with separate
diagnostic traffic. Keep the final update in the bill and never score
it as having affected earlier predictions.

Compare the original integer, packed v9 inline HIA and packed C kernels
on the same eight-bit solver. Use root-zero direction scaling by
4 plus eight times the root's local Gram diagonal, with no unreported
remote statistics. No previous-wave gradient may be reused. Keep each
full exact objective-decrease test and all endpoint decisions. Score
task-equal Brier and strict .5 hits on pre-update predictions, all waves
and the later three separately. Add prior cumulative positive rate and
centralized prefix ridge as descriptive baselines on identical labels,
both starting at .5, plus a constant .5 control.

## Byte accounting

Credit each panel only the shortest of the original four lossless
frames per remote owner for that wave's new rows. Do not credit
cumulative replays. Retain unspent balance within the same panel only.
Charge eight one-byte scheduling values sent with the existing feedback
frames. Reserve 147 bytes of final remote state confirmation whenever
a wave updates, then buy as many complete 5,845-byte rounds as fit.
A wave too small for one round leaves the model unchanged. Account for
all client features, labels, predictions, configuration, confirmation
and diagnostic bytes separately from owner traffic. A trusted client
calculates this simulation budget and owns the public rows. These
credits are a comparison ceiling only. They carry no asset or reward.

Freeze the source and compiler identities, then produce and separately
freeze the integer reference before running the actual worker trials.
Use one warmup and three measured repetitions per path with cyclic
order and two independent cluster runs. Report full cost and latency,
including failed timing and quality contrasts, kernel calls, actual
feedback schedule, unconsumed final versions and order sensitivity.
