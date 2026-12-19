# Prospective direct four-output generator repair, v1

Status: reviewed prospective contract; root approved standard Colab execution.
This experiment is separate from factor_probe, decoder_affine, v2, and all sealed
legacy tests. The source and this protocol must be hashed and published before
the first scientific run. Changes after review require a new documented version.
Root review approved the fixed arms, data, objective, selection and resource cap.

## Scientific question and existing evidence

The completed factor probe found finite-budget nonlinear readouts of frozen
12-dimensional roots substantially worse than readouts of the original 208
inputs. A finite probe failure does not prove information destruction. Both
learned raw-input probes also failed markedly on the excluded combination.
Original four-output STOP joint correctness remained zero. The affine repair
improved IID proxy utility but did not recover OOD semantics. These observations
motivate an intervention on actual media generation and the trainable initial
chain, rather than another analytic dictionary renderer.

Question: under identical fresh data, update count, initialization, and primary
objective, does restoring gradients through the existing initial chain improve
actual four-output correctness over decoder-only repair; and does a fixed
factor-supervised auxiliary objective improve correctness further without
destroying OOD quality? This is a small synthetic mechanism experiment. It does
not establish foundation-model quality, general alignment, or optimal recursive
NDU training. No frozen critic is reused after changing the generator.

## Fixed cohort and arms

Use the six original width-12 Generator checkpoints:
seed 11, 23, 37 crossed with hepta and ordinary. Read the original checkpoint
without residual adapters. For each base checkpoint, copy identical parameters
into three arms, giving 18 trained trajectories:

1. decoder_only: train all parameters of the four original heads, including each
   12 -> 24 -> D hidden layer and final affine; freeze encoder/fuse/Core.
2. initial_full: train those heads and every parameter that can affect the
   original initial-state output; auxiliary coefficient zero.
3. initial_full_factor: exactly the same trainable graph as initial_full;
   auxiliary coefficient 0.25.

All arms execute the same newly initialized Linear(12,12) auxiliary head at the
root, reshape to three independent 4-way factor logits, and execute its CE
graph. Coefficient-zero arms retain this graph, including zero-gradient
contractions and AdamW decay. Auxiliary outputs never replace generated media
and are not required at deployment. The classifier is discarded for the main
four-output inference contract.

The original Core formula is unmodified. At initial state c=h, v=a=e=0, the
gates/recovery/regeneration terms have zero influence on emitted root z, and
adaptation/decay only affect the unused returned adaptation state. Therefore
core.gates.*, core.recovery, core.regeneration, core.adaptation, core.decay,
and refine.* are frozen in every arm. All other initial-chain parameters are
trainable in the two full arms. This is full training of the initial-output
dependencies, not training of recurrent refinement dynamics.

Parameter counts to assert from actual named parameters:
- Original stored Generator: 11,512.
- Four generating heads: 6,448.
- Initial-output-active encoder/fuse/Core: 3,792.
- Auxiliary classifier: 156.
- decoder_only trainable: 6,604 (6,448 required for generated media).
- Either full arm trainable: 10,396 (10,240 required for generated media).
- Original stored generator plus auxiliary: 11,668 for every arm.

Never replace a learned head output with a known template. Text returns original
32 logits; audio applies original tanh; image/video apply original sigmoid.
The known finite dictionary is permitted only for the pre-existing semantic
measurement of those generated outputs. It is not consulted by training,
inference, or the auxiliary factor classifier.

## Fresh data and training support

Unmodified base.dataset law, including all four noisy input modalities, each
sigma drawn Uniform(0.03,0.45), and independent 15% whole-modality masking.
Continuous template means remain float64 before noise; all tensors become
float32 at the same original final cast. No regenerated old test is opened.

| Split | Requests | RNG seed | Support |
|---|---:|---:|---|
| train | 4096 | 990101 | 60 combinations excluding a=b=3 |
| select | 1024 | 990202 | same 60 combinations |
| IID test | 1024 | 990303 | same 60 combinations |
| OOD | 1024 | 990404 | four combinations a=b=3 |

All arms and base checkpoints share these request arrays. Factors used by the
auxiliary loss are the first three clean text tokens and contain no extra OOD
support information. Three independent 4-way argmax decisions impose neither
a 60-combination mask nor an OOD-specific prior. Shared labels do not prove
conditional independence or compositional generalization.

## Fixed optimization and selection

20 epochs, batch 256, 16 batches per epoch, 320 AdamW updates per trajectory.
AdamW lr 0.001, weight_decay 0.0001, betas (0.9,0.999), eps 1e-8,
foreach=False, amsgrad=False. Clip global trainable gradient norm at 1.0 and
save the pre-clip norm and clipping flag for every step.

Primary training loss is mean(1-U), where unchanged terminal proxy
U = 0.55 * mean_m exp(-L_m) + 0.45 * product_m exp(-L_m).
L_text is four-token CE divided by log(8); audio is mean squared error;
image/video are mean squared error divided by 0.25. This is the original
terminal utility, not a newly proved dynamic NDU objective.
Add lambda * mean CE of the three factor logits, with lambda 0 or 0.25 as
specified above. Factor CE is not divided by log(4). The coefficient is a
single prospective choice, with no tuning grid and no result-dependent change.

Auxiliary initialization seed is 991000 + base_seed. Use the same seed for both
neuron modes and all three arms within each base seed. Save the exact initial
auxiliary state and hash. The original generator initialization comes solely
from its checkpoint, with no random replacement.
Epoch e in 1..20 uses NumPy default_rng(992000 + base_seed + e).permutation(4096).
The exact same permutations are used across arms and neuron modes within seed.
Save permutation hashes and generator/auxiliary state hashes.

Candidate epochs are 0,5,10,15,20. Complete all 18 training trajectories before
evaluating any candidate on select. Select the candidate with maximum mean
select U; exact ties select the earlier epoch. All 18 choices and all candidate
scores must be written to selection_freeze.json before generating test or OOD.
Evaluate exactly the selected checkpoint on fresh IID test and OOD once. Do
not use a test-gated choice of arm, checkpoint, coefficient, or hyperparameter.
Recompute the six original STOP baselines on both same heldout arrays.
All candidate outputs, labels, scores, selected epochs and negative results
remain available. A resource failure retains partial artifacts and never
promotes the completed subset to a positive whole-cohort conclusion.

## Endpoints and interpretation

Primary scientific endpoint: fraction of requests for which all four actual
generated outputs independently decode to the true (a,b,c) under the existing
64-template factor metric. Also report per-modality factor and full-factor
correctness, all-four agreement, four primitive losses, U, auxiliary-factor
accuracy and CE, and the complete per-request arrays.

Predeclared paired contrasts, each split separately:
- decoder_only minus original STOP;
- initial_full minus decoder_only;
- initial_full_factor minus initial_full.
Report all base seed/mode rows, per-request paired deltas, and means across the
three base seeds within each mode. Three base seeds are the training replication
unit. The same requests and pretrained seed pairs induce correlation; do not
call 18 arms or request counts 18/1024 independent trained models.
No significance gate is added. Descriptive IID semantic improvement and OOD
retention are reported independently; IID U alone cannot close the semantic or
OOD blocker. Finite-budget failure does not prove architectural impossibility.
Selecting on proxy U while reporting semantics is intentional and exposes
whether a fixed semantic auxiliary term repairs that mismatch.

The four-output decoder metric has ambiguity/ties; preserve first-minimum
template ID as in prior work, full per-modality decoded IDs, and scores needed
for independent argmin replay. Shared factor renderer is never used.

## Exact compute accounting and feasibility contract

This is an equal-data, equal-update-count comparison, NOT an equal-training-MAC
comparison. No meaningless work is added to claim equivalent training budget.
All 18 use the same 20 epochs; report actual differing gradient contractions.

Per request, original initial four-output inference is 10,368 Linear MAC:
latent 4,224 and heads 6,144. All arms have the same inference dimensions.
Auxiliary diagnostic adds 144 MAC, total 10,512.
There are 18 Linear forward calls without the auxiliary head, 19 with it.

Count forward Linear MACs using actual hooks. Register an output-gradient hook
on every differentiable Linear output; charge backward only when this hook
actually fires. For each reached output, count input-gradient contraction if
input.requires_grad and weight-gradient contraction if weight.requires_grad.
Thus unused returned nv/na subgraphs do not receive fictional backward charges.
Retain per-layer forward/reached-gradient counts and the first-step actual
non-None parameter-gradient witness. Training dense contractions are forward
plus those actually reached input/weight-gradient contractions. This is an algebraic count of eager dense
Linear contractions, including zero-valued connected gradients. It excludes
bias, elementwise operations, normalization, special functions, CE, optimizer,
clipping, memory movement, and hardware-specific kernel optimization.

With the frozen parameter set above, assert:
- decoder_only per train request: 21,792 MAC.
- either full arm per train request: 28,464 MAC.
- all training forward: 15,500,574,720 MAC.
- all training forward+backward: 38,692,454,400 MAC.
- 18 * 320 = 5,760 optimizer steps, 52,600,320 parameter-update entries.
- training Linear calls: 109,440.
- five candidate-select plus two selected-heldout passes:
  1,356,300,288 forward MAC, 9,576 calls at batch256.
- six original baselines on two heldout splits:
  127,401,984 forward MAC, 864 calls at batch256.
- complete planned workload:
  40,176,156,672 forward+backward Linear MAC and 119,880 forward calls.
  Total executed forward Linear MAC: 16,984,276,992.

No latency/speed claim follows from MAC counts. Save synchronized per-stage
wall times, CPU process time, GPU peak memory, actual device/runtime versions,
thread count, and operator profile for a predeclared training step if inexpensive.
Any profiler repetition must be separately counted; none is necessary for the
core contract. Save aggregate clipping, loss and norm traces, and optimizer
state to expose numerical failures.

Expected workload is roughly 4.3 times the preceding 9.25 billion-MAC factor
probe in dense contractions, but Core special-function backward and launch
overheads differ. This estimate is not a runtime guarantee. Scientific source
cap 480 seconds on one actual T4; supervisor total cap 600 seconds excludes
normal setup/transport only as recorded. CUDA is required; do not silently
fall back to CPU. torch float32, TF32 disabled, deterministic algorithms true,
CUBLAS_WORKSPACE_CONFIG=:4096:8, torch threads1. Record actual settings and
whether every deterministic requirement succeeded. No torch.compile/AMP.
Inputs and output artifacts remain on managed cloud/ROG, not the small local disk.

## Evidence, hashes, and abort rules

Pin original base source SHA256
9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804,
original result SHA256
4b2f011a81c2ce97ea4d1166ef5abd73a5bca0abe3f6ecde8d2358051c5f2138,
and original manifest SHA256
520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d.
Verify the six checkpoint bytes against that manifest and record all parameter
hashes. Do not load residual weights, any old critic, or any old test arrays.

Retain all four fresh input/target/factor arrays; every epoch candidate
generator and auxiliary state; final optimizer states; all batch training
loss components/norms; raw candidate-select outputs and metrics; raw selected
heldout outputs/metrics and six paired original baselines; full auxiliary logits;
64-template metric dictionary; selection_freeze; source/protocol/input hashes;
actual named trainable/frozen parameter lists; counted costs and times; and a
manifest with byte size/SHA256 for every artifact.

At every batch boundary enforce source elapsed-time guard; preserve partial
files and complete=false on any timeout, nonfinite loss/gradient/parameter, or
count/hash mismatch. The source must not evaluate heldout until all18 training
and all18 selection choices finish. Any post-freeze implementation fix is
recorded with source diff/new hash and the reason. Numerical thresholds or
hyperparameters are never adjusted after opening heldout.

