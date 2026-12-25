# Native vector readout: frozen development replay and new-domain protocol

Date: 2026-12-25. Base: `68d5180bbc9602e38489528eb76b3cc565b6a800`.
Freeze this file's Git commit and SHA-256 before downloading Tetouan data.
The sealed formal E from the earlier study is not read or modified.

## Question and scope

Test whether the HIA batch readout reproduces a fixed float affine model on
the same features, and measure the cost of sharing one feature buffer across
multiple heads. A separate development replay examines the old Reader's
restricted representation. Neither experiment establishes RSI, autonomous
differentiation, independent cell benefit, or production integration.

The native API is `Readout(so).scores(weights_q24, features_q24)`.
Signed Q24 weights are row-major by head, with each bias last; features are
row-major by observation. Each native call has at most 1024 rows.
Weights including biases must be in [-8,8], inputs in [-1,1]. An out-of-range
fitted coefficient rejects the native candidate before final scoring; it is
not clipped or repaired using evaluation results.

## Tetouan source and time semantics

Use only UCI dataset 849, **Power Consumption of Tetouan City**, DOI
[10.24432/C5B034](https://doi.org/10.24432/C5B034), CC BY 4.0.
Metadata: https://archive.ics.uci.edu/dataset/849/power+consumption+of+tetouan+city
Archive: https://archive.ics.uci.edu/static/public/849/power+consumption+of+tetouan+city.zip
Record archive/CSV SHA-256, actual row count, headers, timestamps and exclusions.
The official metadata reports 52,417 instances; do not assume the file count.

Parse DateTime as the dataset's naive local clock, sort chronologically,
collapse identical duplicate timestamps, and reject conflicting duplicates.
Reject nonfinite/missing required numeric fields. A valid example requires
all 22 timestamps from window start through the furthest target to be exactly
600 seconds apart. Report excluded irregular windows; never relabel the next
file row as the next ten minutes across a gap.

The eight input channels, in fixed order, are Temperature, Humidity, Wind Speed,
general diffuse flows, diffuse flows, Zone 1 Power Consumption,
Zone 2 Power Consumption, and Zone 3 Power Consumption.
At decision t the previous/current load measurements are assumed available;
this benchmark does not establish their real-world reporting latency.

Use 16 history rows ending at t, with globally fixed endpoints t=15,21,27,...
(stride 6). Six targets, in order, are zones 1/2/3 at t+1, then zones 1/2/3 at
t+6: horizons of 10 and 60 minutes. No future measured weather is an input.
Raw errors retain source consumption units; UCI's metadata does not specify
those units, so do not relabel them as kW or kWh.

## Split, normalization and features

For N cleaned rows, b1=floor(0.4N), b2=floor(0.6N).
Fit interval: [0,b1); selection: [b1+22,b2); final: [b2+22,N).
Every example's complete history and both targets must lie within its interval.
Thus at least 22 unused source rows separate adjacent intervals, in addition
to excluding windows that straddle an interval. Publish indices and counts.

Input min/max come only from raw rows in the fit interval. Map each channel
linearly to [-1,1], clip later input values, and report low/high clip counts by
channel and interval. A constant fit channel maps to zero and changes in later
intervals are reported separately. No final-dependent scaling is permitted.

The shared 24-dimensional vector is the eight last values, eight window means,
and eight half differences (last minus first)/2, in that order. Compute these
in float64 from normalized/clipped rows, then quantize the completed features
once to nearest-even Q24. The half difference is not a time derivative.

Each target's min/max comes only from fit examples' target values. Fit the six
heads to these targets scaled to [0,1]. Predictions are clipped to [0,1] and
decoded with the fit-only scales. Final targets are never clipped: publish
their out-of-fit-range counts and score their original values.

## Fixed models and selection

Ridge solves sum of squared residuals plus lambda times squared non-bias
weights, with **lambda=1**, unpenalized intercept, and no hyperparameter search.
Use float64 linear algebra, then nearest-even Q24 coefficients. No refitting
on the selection block and no re-estimation after final scoring.

References: raw last-observed load (persistence), the fit-target mean, and
float ridge using the same 24 features. Report both unclipped float ridge and
the clipped float model implemented by HIA; the unclipped reference is not
claimed to be a representable native candidate.

The selection block chooses one of persistence, fit mean, and clipped ridge
using aggregate mean squared error divided by each head's fit-target variance.
Tie order is persistence, fit mean, ridge. Freeze this choice, all coefficients,
normalizers, and final predictions before computing final scores. Regardless
of the choice, evaluate all predefined references once on final for diagnosis.
A zero fit-target variance rejects the dataset/head configuration.

## Primary verification and cost measurements

Compare all HIA Q24 outputs with an independent Python integer dot product,
one nearest-even division by Q, and clipping to [0,Q]. Require exact equality.
Also compare with the original fitted clipped float model. For d=24, Q=2^24,
|x|<=1, |w|<=8, single quantization of input and coefficients and one final
rounding give absolute prediction error at most
(9d+2)/(2Q)+d/(4Q^2). Report the observed maximum and this bound. Target scaling
multiplies the bound in original units; it does not alter the normalized check.

On the first at most 128 selection examples, warm each path once and measure
five repeats. Compare batch native calls, one-row/one-head native calls, and
float NumPy matrix evaluation. Record all times, medians, dimensions, native
call counts, Python/NumPy versions, platform, native image hash, and thread
environment. Native timings include adapter packing, guarded allocations and
copies; they exclude compilation, download, training and persistent host I/O.
These are adapter-level results, not an end-to-end Agentd speedup claim.

## Final scoring and artifacts

Before reading final targets for scoring, write model/selection metadata and
final predictions and record their SHA-256. Create an exclusive scoring-start
marker, then produce final metrics once. If scoring fails, retain the failure;
do not tune a method and silently restart the final assessment.
Report per-head and aggregated normalized MSE, original-unit RMSE/MAE,
out-of-range targets, input clipping, and exact/native-float differences.
The three regions and two horizons share a city and observations; they are
correlated outputs, not six independent domains. No significance claim is
made by treating overlapping windows as independent experimental replicates.

## SITE development replay

Use the already-exposed UCI 864 Occupancy Estimation archive pinned by the old
`site_data.py`: archive SHA-256 a0db79ee96ea297c22458ac77a28fba20d41246e75d24b2655ca3ab624cc08fd,
CSV SHA-256 c090ee5c94b61762bfec9d22767864490b51030f98cca030f02822468db25d9c.
Recreate its original six causal channels and 16-row/17-stride windows.
Fit on a1+a2 (window numbers 0..127 and 192..319); b1+b2 are development
selection windows; C starts at row 6528 and is exposed development data.
Target is occupancy at the next row. Retain the old channel construction and
quantization, map its known bounded channel grid to [-1,1], and compare a
mean-only head with mean-plus-half-change and last/mean/half-change heads.
Ridge lambda=1 and the same coefficient-domain check apply.

Recompute the old 49-parameter lower bound from its published integer moments
and tangent witness, recording the source artifact hash and exact rational
value. This verifies the existing arithmetic, not a new proof or independent
future performance result. Report actual old Reader predictions only when
their pinned artifact and sample order can be matched; do not substitute the
lower bound for an observed model score. All SITE results are development.
