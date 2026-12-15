# Prospective generator auxiliary-step projection, v1

Status: design accepted for implementation and cross-review; scientific
execution requires this protocol and all executable sources to be frozen in
Git and independently reviewed. No scientific training has been executed.
This is a new intervention, not an extension of the earlier training duration.

## Motivation and the question this intervention can answer

The previous 18-trajectory experiment is fixed by commit
7926896ab2d42d2070abda1d01a15ce7090387d6 and compact result SHA256
cb388f6202b79f75036cc4a27170411ae67aa8faf49466ef9690c0be825f2aec.
For Hepta, the three-seed mean IID all-four-output correctness rose from
0.0032552083 with decoder-only training to 0.08203125 with initial-chain
training, then fell to 0.0494791667 after adding factor CE with coefficient
0.25. The ordinary-neuron controls showed the same direction. Hepta audio
factor-c correctness fell from about 0.362 to 0.293, while the auxiliary
classifier reached about 0.534 for c. All 18 OOD joint-correctness rates were
zero. These are actual generated-output measurements, not template rendering.

An auxiliary classifier and a media decoder solve different readout problems.
The observed gap does not prove information destruction or a causal decoder
interface defect. It motivates separating raw-gradient conflict, actual
AdamW step interference, accessible factor information, and generated-media
correctness. This intervention changes only the handling of the auxiliary
candidate parameter step. It adds no features, decoder capacity, dictionary
renderer, new controller or further training epochs.

The question is whether protecting the native objective's local first-order
direction allows factor supervision to improve actual four-output generation
under the same architecture and update count. Failure would reject this
particular intervention, not all auxiliary training. Improvement in U alone
does not close either semantic generation or decoder-interface blockers.

## Update definition and limited mathematical guarantee

For one batch, let P(theta)=mean(1-U) and A(theta)=mean three-factor CE.
Compute g=grad P before clipping and h=grad A. To retain the original zero-CE
graph, g is obtained from P+0*A; it has a non-None zero gradient for auxiliary
classifier parameters. The auxiliary-only gradient is None for the four
media heads; it contributes zero when forming g+0.25*h. Frozen generator
parameters are absent from both optimizer parameter lists and receive no
weight decay. A None native gradient in the declared trainable set aborts;
it is never silently converted to zero, which would change AdamW semantics.

Each trajectory maintains two independent native Torch AdamW optimizer states.
Before each candidate calculation their parameter tensors are copied from the
same actual theta. Their own first/second moments and step counters persist.
Apply the original global gradient norm clip of 1 separately to g and
g+0.25*h; perform their AdamW updates including bias correction, eps and
decoupled weight decay. Call the resulting parameter vectors p and m.
These are one-step candidates given the current theta and this arm's shadow
states. They are not reconstructions of independently trained native/factor
trajectories. Only the predeclared candidate is assigned to the actual model.

Write delta=m-p. If g is nonzero, define

    delta_star = delta - max(g dot delta, 0) / ||g||^2 * g.

For g=0 take delta_star=delta. The projected candidate is p+delta_star.
This is the unique Euclidean nearest point to delta in the closed half-space
{d: g dot d <= 0}; for g=0 the whole space is feasible. KKT conditions give
multiplier max(g dot delta,0)/||g||^2 for g nonzero and prove

    g dot [(p+delta_star)-p] <= 0.

Clipping, momentum, adaptive preconditioning, and weight decay have already
been incorporated in p and m. Projecting raw auxiliary gradients before AdamW
would not establish this particular parameter-step inequality. The primary
AdamW candidate itself need not be a descent step because of its momentum.
There is no claim that the projected arm minimizes a fixed combined objective,
follows the native-only training path, or optimizes global NDU.

Even for a beta-smooth native loss, with d=p-theta the finite-step bound is

    P(p+delta_star)-P(p)
    <= g dot delta_star + beta*||d||*||delta_star||
       + beta*||delta_star||^2/2.

Thus the half-space certificate does not imply a finite-step nonincrease,
heldout improvement, semantic improvement, or convergence. Actual finite
native and semantic differences are retained as observations, not guarantees.

Projection and dot products use float64; parameters remain float32. After
casting, a positive measured g dot(candidate-p) triggers at most two float64
corrections along -g. Each uses the conservative float32 rounding margin
4*eps32*sum_i |g_i|*(|candidate_i|+|p_i|+tiny32). A remaining positive
residual falls back to p. Every correction, residual, and fallback is saved.
This fixed guard uses no loss-value feedback. Its certificate is the recorded
float64 inner product, not an exact-real sign proof for a rounded dot product.
The post-assignment actual parameter vector is checked to equal the chosen
float32 vector; the certificate concerns that actual displacement. Nonfinite
values abort instead of changing precision or update rules.

Prior art: gradient-conflict projection is described by Yu et al.,
"Gradient Surgery for Multi-Task Learning", NeurIPS 2020,
https://proceedings.neurips.cc/paper_files/paper/2020/hash/3fe78a8acf5fda99de95303940a2420c-Abstract.html.
AdamW's decoupled decay is described by Loshchilov and Hutter,
"Decoupled Weight Decay Regularization", ICLR 2019,
https://arxiv.org/abs/1711.05101.
The present shadow-step construction and its local bound are derived above;
neither paper is cited as proving this experiment's result.

## Cohort, arms, data and optimizer

Reuse the six original width-12 Generator checkpoints with base seeds
11/23/37 crossed with hepta/ordinary. Start all three arms from identical
original generator and auxiliary parameters within each base seed/mode.
There are 18 trajectories:

| Arm | Candidate assigned once to the actual model |
| --- | --- |
| native | p, the primary shadow candidate |
| factor | m, the factor-augmented shadow candidate |
| factor_projected | float32-guarded p+delta_star |

All arms calculate both gradients, both candidate optimizer states and the
projection for causal diagnostics. Only the predeclared arm candidate is
applied. Neither unused candidate affects the actual model. Shadow states
are saved. Additional calculations are executed work, not an efficiency
advantage over the previous experiment.

The original initial-output-active graph is unchanged. Freeze refine.*, all
core.gates.* and core.recovery/regeneration/adaptation/decay as before. Train
10,396 parameters: 10,240 initial-chain/media parameters plus 156 auxiliary
parameters. Total stored generator plus auxiliary remains 11,668. No state
other than the original initial state is trained or sampled.

Use the unmodified dataset law with 208 noisy inputs, independent sigma in
Uniform(0.03,0.45) and independent 15% whole-modality masking. Training and
IID selection/test use the 60 combinations excluding a=b=3.

| Split | Requests | RNG seed | Support |
| --- | ---: | ---: | --- |
| train | 4096 | 12000101 | the same 60-combination support |
| select | 1024 | 12000202 | the same 60-combination support |
| IID test | 1024 | 12000303 | the same 60-combination support |
| OOD recheck | 1024 | 12000404 | the already observed a=b=3 hole |

OOD requests are fresh but their support structure is already known. This is
not a new unseen benchmark or evidence of broad compositional generalization.
No old heldout array is opened or used for selection. The prior compact result
is motivation, not a new validation set.

Auxiliary initialization seed: 12001000+base_seed. Epoch-e permutation:
NumPy default_rng(12002000+1000*base_seed+e).permutation(4096), e=1..20.
Exact arrays, auxiliary initialization and permutations are shared across arms
and neuron modes within a base seed. Each original generator checkpoint is
shared only by the three arms with the same base seed and neuron mode. All
arrays, auxiliary states and checkpoint identities are saved with hashes.

20 epochs, 16 batches of 256, 320 actual updates per trajectory. AdamW
lr=0.001, weight_decay=0.0001, betas=(0.9,0.999), eps=1e-8,
foreach=False, amsgrad=False, clip norm=1. The coefficient is fixed at 0.25.
Native U=.55*mean_m exp(-L_m)+.45*product_m exp(-L_m). Text L is mean
four-token CE/log(8), audio L is MSE, image/video L is MSE/0.25. Factor CE
is the mean over three independent 4-way labels, without division by log(4).
Computing g and h separately and combining them is mathematically equivalent
to differentiating P+0.25*A; float32 summation order need not be bitwise equal
to the old single-backward implementation. This round's arms all use the same
decomposition. No hyperparameter or duration search is performed.

## Selection, finite-step diagnostics and endpoints

Save candidates at epochs 0/5/10/15/20. Complete all 18 training trajectories
before evaluating select. Select maximum mean select U, earliest exact tie.
Write all 18 selections and candidate scores to selection_freeze.json before
constructing test or OOD data. Evaluate each selected checkpoint on both
heldout arrays once, plus the six original STOP baselines.

At predeclared update numbers 1/80/160/240/320, retain the current full batch
and its outputs before the step, then evaluate p, m and the projected candidate
with a separate diagnostic model. Save their four raw media outputs, root,
auxiliary logits, native per-request U, four primitive losses and true factors.
The diagnostic model never updates the real model. All arms execute the same
three extra forward passes. No diagnostic is used for acceptance, coefficient
tuning or checkpoint selection. Only after all scientific training finishes,
construct the existing 64-template measurement dictionary and decode the saved
finite-step outputs. No dictionary is constructed or consulted while training.
Retain finite native and joint-correctness changes, including regressions.

Every batch saves raw-gradient norms and dot/cosine, separately clipped norms
and coefficients, group-wise contributions (encoder/fuse, Core, media heads,
auxiliary), candidate step norms, g dot each displacement, half-space residual,
projection coefficient and numerical corrections. Every diagnostic point also
retains pre-update parameters, both candidate vectors, projected vector, g/h,
and before/after shadow optimizer states for independent update replay.

Primary endpoint: all four actual media outputs independently decode to true
(a,b,c). Report native U, primitive losses, all-four agreement, per-modality
full/per-factor correctness, auxiliary accuracy/CE, and conditional gaps between
auxiliary-c correctness and media-c correctness. The auxiliary head is discarded
for deployed four-output generation.

Paired contrasts on each split: factor-native, factor_projected-factor,
factor_projected-native. Keep every seed/mode row and paired request array.
Three base seeds are training replication units; neuron modes, arms and
requests are paired. Do not treat 18 trajectories or 1024 requests as independent
trained-model replications. No post-hoc threshold or significance gate is added.

Interpretation: improved U with unchanged joint semantics leaves the semantic
blocker open; improved auxiliary c with unchanged media c leaves conversion
of accessible factor information to output unresolved; retained auxiliary c
and recovered media c supports this step-interference remedy within this
fixed-budget setting but does not establish exclusive causation. Lack of
native-gradient conflict does not rule out actual AdamW step interference or
loss mismatch. Shrinking the auxiliary step is a possible contributor; without
a norm-matched direction-preserving control, do not attribute any improvement
uniquely to projection direction. No outcome proves a globally optimal portfolio.

## Executed work, resources and evidence

Each train request executes 10,512 forward Linear MAC, 17,952 reached native
backward MAC and 5,664 reached auxiliary-only backward MAC: total 34,128.
The auxiliary-only backward does not reach media heads. Actual forward and
reached-gradient hooks are saved; unused nv/na paths receive no fictional
backward charge. Each extra finite-step diagnostic request includes the
auxiliary head: 10,512 forward MAC with 19 Linear calls.

The ledger in projection_contract.py gives 5,760 actual model updates,
11,520 shadow AdamW steps, 119,761,920 shadow parameter-update entries and
59,880,960 actual parameter assignments, plus 5,760 projections of dimension
10,396. Training forward/backward Linear MAC total 50,323,783,680;
finite-step diagnostics add 726,589,440; selection/heldout plus original
baselines add 1,483,702,272. Total: 52,534,075,392 Linear MAC and 125,010
forward Linear calls. Vector projections, dot products, optimizer arithmetic,
clipping, bias, activations, special functions, semantic scoring, data movement
and storage are excluded from Linear MAC and are not declared free. Save their
counts, synchronized stage wall times, process CPU time and peak memory.
Engineering preflight is logged separately from scientific work. Artifact hashing
and final result/manifest writes are included in the cooperative source cap.
If the cap is reached during finalization, complete=false is persisted with a
matching result hash in the manifest; any unhashed remaining artifacts are
listed explicitly. Cleanup writes after expiry remain over-budget failed work.
The stdout completion receipt reports the observed completion time after writes.

Use normal HeptaRuntime Colab first, one actual T4, torch float32, TF32 off,
deterministic algorithms on, CUBLAS_WORKSPACE_CONFIG=:4096:8, one Torch CPU
thread, no AMP/compile. Source cap 480 seconds, provider cap 600 seconds;
setup/transport are separately recorded. No silent device fallback or duplicate
submission of a possibly started job. Route blockage remains an execution
blocker while derivation, static review and preparation continue.

Bind the original base source/result/manifest and all six checkpoint bytes by
existing SHA256. Pin the old helper and all new sources, including this protocol.
No old critic or residual adapter is loaded. Save all fresh data, candidates,
both final shadow states, per-batch traces, finite-step witnesses, raw selection
and heldout outputs, selection_freeze, cost/time records and a byte/SHA256
manifest. Abort with complete=false for nonfinite values, hash/cost mismatch,
source cap, incomplete cohort or failed preflight. Preserve partial evidence
without promoting a completed subset to a whole-cohort finding. Post-freeze
fixes require new hashes and a documented reason, never silent protocol changes.
