# Testing a lower-dimensional readout and an outcome-driven selector

Prior UCI 864 data, labels and all reported losses are known. Any reuse
of them is diagnostic. Before acquiring UCI 374, specify a new task on
a different building and different outcome. No occupancy or general
agent transfer claim from the appliances task.

## Data

Use the UCI Appliances Energy Prediction file in chronological archive
order. Require 19,735 rows. Report timestamp exceptions, no interpolation.
Partition into 1,160 disjoint 17-row windows and report the final 15
unused rows. In each window use 16 rows to predict whether the 17th row's
Appliances reading is at least 100 Wh. No current or past energy, lights,
weather, date, future channels, history of known labels inside a window
or random channels. Use only T1, RH_1, T2, RH_2, T3, RH_3 in this order.
Temperature transform (T-20)/10 and relative humidity transform (RH-50)/50.
Clip to [-1,1], multiply by 174762, round ties to even and double, using
rational arithmetic. First 512 windows train, next 256 validate, last 392
test. Use a separate view for test labels. Use all time periods.

## Fixed candidates

Use the same Q24 profile, projection, queries, keys and temporal distance
as the prior site. Compare the complete factorial of training the 25
coefficient constrained least-squares surrogate with the original feature
gain or a factor of 48 on the first 24 columns, and bias either constrained
to [1/4,3/4] or widened to [0,1]. Coefficient bounds [-1,1] unchanged.
Cross-check original scores against a new physical CPU Reader execution.
For this comparison deploy all four affine surrogate heads with the
same clipped output rule. Only the original physical Reader has exactly
the old forward. The gain factor changes the readout, not the attention
kernel. Treat off-domain candidates as new research formats, never load
them into the original model schema.

Also fit ridge predictors with a single unpenalized bias, penalty 1 in
summed squared loss, using the six normalized final channels, their six
temporal means, or the six means and six last-minus-first differences.
Keep all three. Include zero and the training frequency with one positive
and one negative pseudo-count. Each arm has its own named identity.
Total nine arms, no search for features, threshold, coefficient budget
or number of arms after evaluating. Quantize all affine coefficients to
Q22 nearest even, bound magnitude by 16, log any clipping. Use integer
native HIA accumulation and half-up clipped probabilities. Require parity
with exact integer reference at every step. Check the rank, range, cost
of projections, prediction sums, future losses, arm ordering and lifecycle
bytes separately. Do not report a scalar loop as a speedup.

## Selector and scoring

In addition to the nine fixed arms, choose the lowest validation loss
arm, ties by listed order (original, bias, gain, both, last, mean, trend,
zero, frequency). Compare three more arms on the 392 future outcomes:

1. Uniform average of all nine fixed forecasts.
2. Online cumulative exponential weighting (learning rate 1/2), reset to
   uniform at the start of the test. Predict by the current convex
   combination. Only after its recorded prediction may a row's outcome
   change any weight.
3. The same rule with old losses multiplied by 15/16 after each row.

Round all mixed forecasts to Q22 nearest half up. All per-arm streams
and selection, source and setting hashes must be frozen before any test
scoring. The experimenter's forecasting process must not open test labels.
For the online arms, the outcome owner and predictor communicate one
round at a time. Store the predictor's output before opening that round's
feedback. Use a new process after 196 rounds and verify weight and receipt
continuity against independent replay. Verify regret to every fixed arm
for cumulative weights, including quantization, without assuming i.i.d.
data. This bound does not apply to discounted weights. Score all arms,
including failures. Primary criterion: the validation winner must beat
the original, frequency, zero, and last-sample ridge on future Brier
loss strictly. A self-comparison tie fails. Secondary criterion:
one or both online rules beat both the validation winner and fixed
uniform averaging. The second criterion is exploratory, no statistical
claim across two correlated arms. No inference of a self-rewriting
learning algorithm or formal E from weight adaptation.

## Previous-site comparison

Apply the identical affine families to the two original UCI 864 training
roles jointly, leaving out both validation roles. Use their known future
windows only to decompose the prior failure. Record the comparison as
post-hoc, including small and adverse differences.
