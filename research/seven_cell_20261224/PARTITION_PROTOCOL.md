# Differentiation as a decision over partitions, HAR transfer

Freeze before downloading the UCI Human Activity Recognition Using Smartphones
archive. Only HEAD checks for availability have been performed. Use the released
feature vectors in their original order. No fitting on test before prediction.
This tests calibration of a fixed nearest-neighbor classifier on sensor
features. No claim of learning a feature extractor.

Use 800 initial training rows for reference, 12 consecutive groups of 512
for calibration, 11 test groups of 256 and the remaining 131 as group 12.
Map the integer activity label 1..6 to 0..5. Round each feature times 1024
to nearest integer, ties to even. Use two bases, time columns 1..265 and
frequency columns 266..554, excluding the seven angles. Within each base cycle
through full, first floor-half, remaining half and even zero-based columns by
within-group row position. Same seven-neighbor method, vote confidence, I0,
G1 and G2 as in CROSS_PROTOCOL. Bind all inputs and predictions before
reading the separately archived test-label file.

## Differentiation

Each possible partition of the four views defines a different expert. A
cluster shares the delayed scalar mix from TRACE_PROTOCOL, accumulated from
all its previous member observations. Exactly 15 fixed experts, including
one common state and four private states. Retain only four atomic view
traces and build any requested cluster by exact addition with one prior.
Verify with direct separate histories, including delayed results from
before a change in the selected partition. Compute identical clusters once.
Every method gets a full correctness label after delay 16, before the
prediction at that time. Flush outstanding labels after the stream.

Test a discrete controller that takes the partition with lowest released
cumulative integer Brier loss. Ties go to fewer clusters then lexicographic
restricted growth string. Re-evaluate before every prediction. Also compare
a continuous equal-weight vote over the 15 probabilities and a smooth
controller using weights proportional to exp(−0.5 × released cumulative
Brier), computed stably in float64. Both probability averages round to Q22
nearest, ties to even. Report raw, I0, G1, G2, half mixture, the previous
online empirical control with 16 pseudo-observations per view and vote,
and every fixed expert. Include the best fixed expert in hindsight,
the actual switches, the break-even cost per switch relative to always
pooled, and 12 groups of integer losses per method.

The discrete controller must beat both fixed extremes, both aggregates,
every non-partition baseline on both bases and have at least one actual
partition change per base to support it. All observations use published
feature representations. No independence or accuracy claims from adjacent
sensor windows. Timing, state, shadow evaluation and training cost are
separate from prediction loss. Failure is retained. Do not feed any
result back into a confirmation on the same data.
