# Deployment-matched head calibration on frozen ingress candidates

## Decision and data separation

This follow-up was requested after examining the first ingress fit and its
independent audit, before the implementing reviewer read any first-study fresh
scores. That reviewer has not read those scores. The mechanism motivating the
follow-up is a possible mismatch between very small FP64 training features and
FP32 deployment arithmetic, with a frozen 1e-6 scale floor and sensitive heads.
No result of the first fresh evaluation may alter this protocol or its theta
pool. This experiment changes only the head calibration arithmetic at stride 1.

Parent fit publication: 5b6aec2971b1a75e3132296e32867f23453e79c4.
Parent source freeze: 4b5dc247e6e5eebe2e39fb84a876ed8f48a21012.
Parent CANDIDATES.json SHA256:
69a6526c0616442a11f01ecf8e311919a1c9fc56c58922b65c9a59b2c1a6c0ed.
Parent FIT.json SHA256:
aae7ca99a288fd8695447a74a3cde496597166846144571110fe9138f823551e.

All six parent study sources, the entire sealed parent fit, and all seven
upstream Git blobs must verify before model import. The parent sources and
artifacts are read-only. The new script and this protocol must be published
before calibration fitting. New candidate artifacts must be published before
the separate fresh process. Command-line commit labels are recorded claims;
remote commit readback and publication are a separate orchestration obligation.

## Fixed candidate pool and calibration

Use exactly the six original hidden baselines and all 288 sealed parent search
candidates. Templates remain 65201,65203,65209,65311,65317,65323. Do not propose,
resample, optimize or otherwise change any theta, input gain, bias, graph,
state, message representation, query feature, or source data. Keep the exact
FP32 hidden parameters, center32 and scale32 from each parent artifact.

For every one of these 294 fixed parameter settings, newly execute the original
research FP32 runtime on its original 128 training rows at stride 1. Construct
the eight-column query-selected design in FP32 using the original frozen
center32/scale32, then cast this completed design to FP64 for the same augmented
SVD ridge solve. Lambda is still 1e-6, only six slopes are penalized, both
intercepts are free, cutoff is eps64*max(shape), stationarity must be <=1e-7.
Finally cast the fitted head to FP32. No derivative or hidden update is run.

Each candidate receives a new FP32 validation forward on the same original 64
validation rows, followed by FP32 design and FP32 head prediction. New validation
features and the old head's predictions are retained so any replay difference
against the parent can be inspected. Training features, new and original head
predictions, ridge singular values, stationarity, and train/validation state
invariant summaries are stored. Compare the original head on the exact same
training rows using saved FP64 features and newly computed FP32 features; this
measures the arithmetic/deployment change without confounding it with a new
sample set. Head casting and input casting are included in deployment arithmetic.

The five reported arms are:

1. original_frozen: unchanged parent hidden baseline and parent head, retained
   as a reference. Its validation predictions are recomputed on the new baseline
   FP32 forward, with no additional hidden forward or head fit.
2. matched_frozen: unchanged hidden baseline with the newly calibrated head.
3. program16: the same 16 parent program candidates, each with a calibrated head.
4. random16: the same 16 stored random candidates, each with a calibrated head.
5. adjoint16: the same 16 stored Adam proposals, each with a calibrated head.

For each of the last three pools, select with B validation MSE <= matched_frozen
B MSE+0.005, then the lowest combined validation MSE using strict `<`, original
candidate order, and matched_frozen as the initial eligible fallback. Exactly
16 recalibrated candidates are observed per pool. Use the parent per-template
rotating method order. Preserve all candidates and failed attempts. No first-study
fresh value selects any head, candidate, scale, lambda, or acceptance threshold.

This is a cached-pool calibration comparison. In particular, adjoint16's theta
trajectory was generated for the parent's FP64 training objective, and is not
an optimizer of the new FP32-calibrated objective. Do not describe this follow-up
as a new fair optimizer contest or as evidence that one search algorithm has
beaten another at the deployment-matched objective. The pools have different
original generation costs, which remain part of their cost history.

## Costs

Expected incremental fit cost is 294 FP32 training and 294 FP32 validation
forwards, 56,448 forward episodes, 294 head solves, zero backward calls and zero
FP64 physical forwards. Extra matrix products for the original-head diagnostics
are included in measured wall/CPU time. No source download, development,
qualification or previous parent search cost is removed by calling this
calibration cheap. Retain the parent execution receipt and report incremental
calibration cost separately from the full combined history. No GPU or external
model API is used. The execution wrapper records whole-process resource costs.

## Independent fresh evaluation

After publishing the complete calibrated candidate pool, run a separate process.
Fresh ID seeds are 196201,196203,196209,196311,196317,196323. Fresh OOD seeds are
206201,206203,206209,206311,206317,206323. Each contains 1024 episodes. OOD scales
A, B and target by 1.5, with unchanged query and timing. No data from these seeds
is generated by the fit process.

Evaluate all five selected arms at cross-message hold strides 1,2,4,8, keeping
source self-feedback current. All heads were calibrated at stride 1. No stride
adaptation, re-normalization, head fit, theta selection or further optimization
is permitted during fresh evaluation. The exact original runtime and its
probability gates are reused. Expected fresh coverage is 6*2*5*4=240 rows, 240
FP32 forwards and 245,760 episodes, with zero head solves or backward calls.

Report all combined/A/B errors, actual fresh retention against matched_frozen
at the same distribution and stride, selected parent candidate IDs, and each
state gate. Logical payload remains 960,480,240,120 bytes per episode. It does
not represent measured WAN latency, bandwidth, decentralization or real users.
Publish both earlier-three and additional-three template summaries as well as
all-six results. Neither six templates nor this synthetic task establishes a
foundation-model scaling law or a universal replacement of backpropagation.

All output directories are create-only. CANDIDATES.json seals all files present
at fit completion before the final process EXECUTION.json receipt; the published
outer archive additionally binds that receipt. A separate independent audit
must recheck all stored predictions, parameter identity, head stationarity and
exact selection without refitting.
