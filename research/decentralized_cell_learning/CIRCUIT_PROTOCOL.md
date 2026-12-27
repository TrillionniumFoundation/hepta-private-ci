# Minimal residual Circuit experiment: fixed protocol

This protocol is written before executing `circuit_growth.py`. It is a small
offline circuit-selection experiment on the same historically reused public
MASSIVE panel, not evidence of independently operated users or a new model.
The primary 114 admitted demonstrations, original 472 development instances and
2,318 duplicate-filtered test instances remain unchanged. No new teacher forward,
encoder training, native residual-head qualification or network measurement is
claimed. Test metrics are computed only after every model and threshold is fixed.

## Frozen components and messages

Use the primary Q24 observations, lambda 4 and zero prior to fit the pooled base
readout and four language-local readouts. All five share the same 63-dimensional
frozen representation and regularized affine bias. Never refit the base while
adding edges. The residual target is the one-hot target minus the base's score.

For each local sender, calculate its largest-minus-second-largest action score.
If this margin is below 0.05, send no message. Otherwise send its top action ID
and confidence `min(1, margin)`. The receiver represents this as a 60-dimensional
one-hot vector scaled by confidence. Ties use the first lexical action index.
This fixed top-action selection and confidence gate are nonlinear. Linear sender
outputs followed only by a linear receiver would merely reparameterize the
original affine function class, not create a richer model.

Each query has a budget of at most two sender messages. Every method calculates
all four local readouts first; no saved forward FLOPs are claimed. Message counts
measure logical traffic, not packets, bytes or physical network latency.

## Closed-form receiver and development-only decisions

Concatenate four 60-coordinate message blocks, zeroing blocks not admitted by the
graph/gate. Allocate the same 240-column receiver for every candidate; unused
blocks remain zero. Fit one ridge receiver to the fixed base residual using
lambda 4 and no extra bias. This uses NumPy binary64; the 240-column residual
problem is not covered by the current 64-feature native statistics contract.

For a fitted circuit, try only receiver fallback-margin thresholds
`{0, 0.05, 0.10, 0.20}`. If no message arrived or the circuit output's top-two margin
is below the threshold, abstain from the residual decision and retain the base
decision. Messages already computed and sent still incur their cost. Select the
threshold using development accuracy minus `0.0025 * mean_messages_per_query`.
Break ties by lower threshold. This is fallback to a base decision, not a claim
that the full system refused to answer.

Start from the empty graph. At each of at most two growth rounds, fit each remaining
single-edge addition and select the highest development utility, breaking ties
by lexicographic sender IDs. Accept the addition only if its utility improves by
at least `1/472`. Otherwise stop. Jointly refit all admitted receiver blocks for
each candidate; retain every candidate, rejected edge and measured fit cost.
No edge, regularizer, threshold or penalty is chosen from test results.

## Required comparisons, fixed before execution

1. Pooled base with no messages.
2. Development-selected growth graph, possibly empty.
3. Dense candidate graph with all four potential senders, but only the two largest
   sender margins may transmit on a query, subject to the same 0.05 gate. Fit its
   receiver once and select fallback threshold using the same development rule.
4. A fixed two-edge random graph, sampled without replacement with NumPy seed 41;
   fit once and select its fallback threshold using the same development rule.
5. Growth graph with each selected sender's test messages independently permuted
   using seed 73, leaving features, base decisions, receiver and threshold fixed.
6. Dense graph with its complete per-query message vector permuted using seed 73,
   preserving the at-most-two-message budget and leaving the receiver fixed.

The dense graph matches the communication ceiling and allocated receiver width,
but may use more distinct effective parameter blocks across requests. Report this
capacity distinction, actual message usage and the number of calibration fits.
The random graph does not receive a search over seeds or test outcomes. If the
growth graph stays empty, its shuffled counterpart is necessarily identical;
this is a null result, not evidence that messages are useful.

After calibration is frozen, compute each final configuration's test accuracy,
MSE, source-language breakdown, fallback use and message count in one final
evaluation stage. Save selected parameters, test predictions and provenance
digests. Retain negative outcomes. Run this protocol once; do not tune it to turn
a failed development or test improvement into a positive claim.
