# Conditional split or shared state on UCI 275

Supplementary experiment motivated by the training/validation shifts seen during
TRANSFER112. The first seed of all seven methods has returned both decisions.
Future outcomes have not been scored. This study does not modify the primary
test, population, controls or score of TRANSFER112.

## Fixed population and inputs

Use the exact pinned views and original target of TRANSFER112. Warm up on
train1 then train2 in that order. Skip both validation and use blocks entirely.
All methods have 512 labels at the start of the 350 future windows. Derive
keys from the last **observed** row, using only its 24 possible hours, working
day bit and temperature >= 0.5, from the quantized feature grid. Do not infer
hour or working day from the held-out row. Keep all gaps. No optimization of
thresholds, choice of levels or post-hoc relabeling. All models are trained once.

## Comparators and primary test

Each hour is a separate root. It can be left alone or split into two working-day
cells. Each of these can stop or split on temperature. Every leaf and internal
stop model uses the Bernoulli predictive probability (successes + 1/2)/(n+1).
At each internal node the prior puts half the mass on stopping and half on
splitting, independently below splits. Compute the posterior predictive mixture
recursively. A child's score is computed before updating any parameter. A split
routes the event to one child. Nodes not traversed do not see the event.

Use HIA arithmetic for the actual mixture at 20 fractional bits, nearest with
ties up, posterior in [1,2^20-1] ticks. Track an independent exact calculation
using counts and the probability of the observed sequence. Report probability
discrepancies, including effects of posterior saturation. Hard selection splits
only when the corresponding computed split probability is strictly over 1/2.
Report the number of distinct terminal states reachable with this choice.

Freeze the static predictions **before reading any future outcome**. Primary
success requires the HIA mixture to have strictly lower Brier on these 350
cases than each of (a) hour only, (b) hour and working day, (c) full depth,
(d) hard posterior choice, (e) a uniform mean of the three fixed depths, and
(f) the fixed mean/trend ridge of TRANSFER112. Also report calibration,
loss of the exact mixture, sizes and costs. This is one task, no seed replication.

## Secondary, separate prequential replay

Once all frozen forecasts from both studies are on GitHub, score the static
versions and replay each future example with the label arriving immediately
**after** its prediction. Compare all of the above tree choices and a static
baseline. Do not feed outcomes to the original seven-method population.
Retain both parts of the timeline separately. Check that the product of exact
sequential probabilities equals the ratio of final and initial mixture evidence.
Compare exact cumulative log loss to the best of the five possible subtrees
chosen in hindsight per hour on future labels (each initialized on the same
training counts), and report the prior/posterior penalty. Report the observed
regret of the quantized version separately. The theorem concerns the exact
prequential logarithmic loss, not static Brier, long-term task utility, effects
or the existence of autonomous improvement.
