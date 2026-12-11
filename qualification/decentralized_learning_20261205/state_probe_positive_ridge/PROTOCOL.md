# Sink state versus its three-feature summary: positive ridge V2

## Question and scope

The preceding graph study improved a task-informed sparse graph by bounded local
rewiring, but early-source prediction remained poor in two of three templates.
This study distinguishes information accessible in the sink's existing 28-state
probability distribution from information accessible through its three summary
features. It does not train hidden weights or change the transition law, message
width, message graph, local input ownership, number of Cells or number of steps.

All claims are for this split-information delay-recall task and three frozen
random templates. A larger or nonlinear readout may improve prediction without
showing autonomous organization, foundation-model learning, or BP replacement.
If state28 improves, this supports exposing richer LOCAL sink state to a decoder;
it does not establish that all 28 coordinates must be sent between Cells.


## Why this is a new protocol

The separately frozen V1 (source commit 64bd567be4ef88261e105624b1f01ffcfb671ba8)
stopped at seed 65201 / dense / state28 / lambda=0. Its complete failed attempt
was published at 6d53add8326d1a8114e2613ce0b57fea27e168e3; archive SHA256
aa3b8e10b1dd23615546fb4bd5f28af64c6a1f6356cf40336d318d5e47dae504.
The normalized precast stationarity was 2.16709e-6, exceeding the unchanged
1e-7 gate. V1 took 1.2184 seconds and never generated or read fresh evaluation
data. Completed candidates and the failed solve's exact matrix, target, weights,
singular values and partial-grid record are retained. V1 is a failed study,
not a completed positive result.

V2 removes lambda=0 from EVERY graph/representation grid. It retains the seven
original positive choices, original ordering, normalizers, precision, selection,
graphs, sample counts, failure gate and previously unused fresh seeds. It does
not skip one inconvenient candidate, silently replace a failed solve, or widen
a tolerance. It is a distinct new attempt with distinct source/fit/fresh seals.

For each query branch, let D=[Z,1] and let P penalize only slopes. For nonzero
v=(b,c), v' (D'D+n*lambda*P) v = ||Zb+c*1||^2+n*lambda*||b||^2.
If lambda>0 and the branch has at least one sample, this is strictly positive:
zero forces b=0 and then c=0. Thus positive ridge has a unique exact minimizer
even if probability coordinates are redundant. With both query branches present,
the full disjoint-block objective is strictly convex.

This exact-arithmetic fact is not a guarantee of finite-precision accuracy.
V2 keeps the same stationarity gate for every solve, preserves failure without
retry, and reports ranks, singular values, coefficient sizes and deployed versus
precast prediction differences. The V1 failure did NOT show catastrophic FP32
deployment: its stored FP32/precast training MSE difference was about 1.84e-8.
The precise observed failure was the ill-conditioned unregularized solve's
stationarity. Do not replace that result with a stronger unsupported claim.

## Immutable dependencies

Use query_decoder.py SHA256
94686d588feb9f282f5f1501d890bd3e5aae4bc75a5425722f73ce94cf8ea565,
adaptive.py SHA256
a4a277f0e6127577e33826d90eb3c646beee4b4d708f7ffd6920d969bfaa9010,
and the original 120-file upstream commit
951e6f06b6b5a0595a3714df7767426f8e71c546.
The graph-fit CANDIDATES_SEAL.json has SHA256
fe806a1de1001d210ebc5fa29f50e71a5c21f1e979c57414a18c27988e3a6a46.
The complete graph fit was published at
8c6f18651f96432474dfe085c8e74f543aede0bb before its fresh evaluation.

Verify every dependency and graph candidate before backend import. Models use
seeds 65201/65203/65209 and the same 128 training / 64 old validation examples.
Source 0 sees only A and its marker; source 1 sees only B and its marker; sink 7
sees Q. The sink has Q locally at final step 39. No earlier query or teacher
hidden activation is supplied. All physics, recurrence and candidate predictions
use FP32. The sink state is read only after the same complete forward execution.

## Graphs and representations

Use four already frozen masks per template: no_cross, dense, two_direct2 and
adaptive_swap16. No further edge search or graph selection is allowed.
All messages retain the original three-feature representation and weights.

Each graph receives these four readouts:

1. summary3: the original three sink features; 8 query-gated affine weights.
2. state3: the 28 sink coordinates projected to 3 fixed random coordinates;
   8 query-gated affine weights. Generate a 28x3 Gaussian matrix using
   seed=model seed+904000, take reduced FP64 QR, cast Q to FP32, and store it.
   No data or labels select this map.
3. summary_expand28: 28 fixed random tanh features of the original summary;
   58 query-gated affine weights. Compute a query-independent mean/std from
   training summaries only (FP64 statistics cast to FP32; floor 1e-6). Generate
   a 3x28 Gaussian matrix with standard deviation 1/sqrt(3), then 28 uniform
   biases in [-1,1], using seed=model seed+905000. Cast both to FP32. Apply
   tanh to the ordered FP32 dot product plus bias. This control has the same
   final feature count as state28 but can only use the original summary.
4. state28: all 26 active and 2 refractory sink probability coordinates;
   58 query-gated affine weights. No other Cell's state is exposed.

Projection products use explicit left-to-right FP32 multiply/add over input
coordinates so row batching does not select a different reduction order.
Random coefficients are shared across graphs of the same template. Each graph
gets its own train-only summary input normalizer for summary_expand28.

For every representation, use separate per-query training means/scales on its
features (FP64 statistics, FP32 storage, floor 1e-6). Build two disjoint affine
blocks selected by Q. Penalize all slopes and leave both intercepts unpenalized.
For d features there are 2(d+1) fitted weights and 4d normalization scalars;
summary_expand28 additionally has 6 fitted input-normalizer scalars and 112
fixed random coefficients; state3 has 84 fixed random coefficients. Report these
differences explicitly. Equal final dimension does not equate the two hypothesis
classes or remove all capacity confounding.

## Fitting and numerical gates

For each graph/representation independently, solve the same seven strictly positive
ridge choices 1e-12,1e-10,1e-8,1e-6,1e-4,.01,1. Use the reviewed adaptive solve implementation:
FP32 design cast to FP64, augmented SVD with relative cutoff
eps64*max(augmented_shape), objective mean squared error plus lambda times slope
norm squared, precast normalized stationarity <=1e-7. Cast weights to FP32 and
select the first minimum of actual FP32 prediction MSE on old validation.
Store all solutions, ranks, singular values, stationarity, coefficients and
validation predictions. Do not clip, increase lambda budget, retry a failing
solve or repair a candidate after evaluation. A failure stops the attempt and
preserves completed artifacts plus best-effort failure diagnostics.

At each template, test no-cross full sink-state invariance to changing A and B
on eight development episodes; also test a dense mask with all outgoing B edges
removed against B changes. Save the actual 28-state arrays for these five
forward executions. Require identical arrays, finite FP32 values, mass error
<=1e-4 and minimum state>=-1e-7. All hidden parameters must remain exactly the
published random initializers. These checks do not prove the sink retains the
source when a path exists.

Expected fit cost: 39 forwards / 2424 forward episodes / 336 task head solves.
This includes 15 information-gate forwards, 12 training and 12 validation
forwards, sharing each graph's physics across its four readouts. Fresh cost:
24 forwards / 24576 episodes / zero fits. Each process also performs one fixed
4x4 SVD warmup; count its time in whole-process cost, separately from task fits.

## Fresh evaluation and reporting

Before any fit, publish sources, this protocol and an independent design review.
After fit, publish every candidate and all raw fit artifacts before fresh access.
Then use a separate process and new seeds:
ID 171601/171603/171609; OOD 181601/181603/181609, 1024 episodes per split.
OOD scales A, B and target by 1.5; Q and timing remain unchanged. Do not use the
previous graph study's fresh arrays for selection or as this experiment's new
holdout. Fresh evaluation freezes all masks, maps, statistics, weights and lambda
choices. Save full sink states, summaries, predictions, errors and source identities.

Report all 96 template/graph/representation/distribution scores, A/B conditional
errors, 72 paired state28-minus-other differences, weight magnitudes and exact
resource receipts. Episode-wise normal intervals are descriptive within a fixed
template; three templates do not support broad population inference. Report
negative outcomes and the 8-versus-58 head parameter distinction. Improved loss
with extra local state does not prove superiority of the physical neuron over
other architectures or an end-to-end BP speed advantage.

Use one numerical thread, no GPU/API/remote worker. Each fit/evaluation has a
150-second internal deadline, 180-second CPU limit and 180-second outer wall
limit. Ordinary exception diagnostics are best effort and must not mask the
primary exception. Hard kill or filesystem loss can prevent a RAM prefix from
being saved. Subsequent independent replay must not refit or change candidates.
