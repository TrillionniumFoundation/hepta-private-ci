# PFT-13: proposed natural-text, same-information readout experiment

Status: execution protocol amended after independent root/theory review; no candidate fit or final-test observations have been run.
This is a distinct small-model profile, not a reproduction of the archived
Pythia-70M result. It uses real cached book text, not invented labels/templates.

## 1. Identities and pre-execution gate

The archived R1 task is available: Git blob
88b3475d9d06ac9f17ef37fd2d6fab2b0e3b0741 at repository commit
6b6cb63eeefb81cce3a7f1e1be4f62664fca62d3. It contains 16 artificial key/code
associations, 64 training prompts/244 positive teacher-forced prefix states,
32 calibration prompts, 64 original held-out prompts and 24/64/128 negative
prompts. That archive can support a separately labelled replication diagnostic.
It is not the natural-task data for this protocol. Its historical 0/64 result
must not be relabelled as new.

ROG resource discovery found an existing public Pythia-14M artifact:
model.safetensors SHA256
116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1,
28,143,920 bytes, 76 F16 tensors, original revision
cf967c0a9a04383db6f7b1108d86b2962634b4ac.
This differs from R1's Pythia-70M checkpoint. Configuration, tokenizer, original
Frankenstein and Time Machine text paths/hashes must be bound in the execution
manifest before running. An input mismatch rejects this profile, never silently
substitutes another checkpoint or synthetic data.

Use the existing small-model inference implementation only after its source
pin, actual tensor shapes, untied bias-free output head and a canonical
GPTNeoX/golden parity record are checked. If a canonical loader is available,
prefer it. Missing loader qualification is a declared execution blocker.
Cast the pinned stored tensors to FP32, model.eval(), eager attention, TF32 off.
All arms use the same model instance/settings, with exact parent restoration.
A new FP32 parent-weight digest is expected; it is not the stored F16-file hash.

Colab/Kaggle remain first priority when a healthy route is actually available.
Keep all prior request identities; do not resubmit unknown provider executions.
Current observations report Colab AUTH_KEYRING_LOCKED and existing Kaggle
unknown/HTTP_ERROR. A qualified ROG execution is an explicit alternative,
not a cloud-success claim. Separate environment setup and data transfer costs.

## 2. Real data and fixed split rule

Use cached Project Gutenberg Frankenstein as the adaptation text and Time
Machine as the protection text. Record each original file SHA256, bytes and
provenance. Strip only the uniquely matching Gutenberg START/END wrapper
markers using a frozen source rule; no content-based example filtering.
Tokenize with the byte-pinned tokenizer, no added special tokens, no padding
or truncation during corpus tokenization. Record body hash and full token-ID
array hash. Canonical tokenization may run on Mac and transfer the frozen IDs
to ROG if the latter lacks tokenizers; record that stage and its bytes/time.

For each book, split its token sequence at floor(0.6L) and floor(0.8L).
Each prompt has exactly 128 preceding tokens, wholly within its own partition.
The endpoint target is the actual next source token. No future token is
provided to the method when predicting. Sample deterministic, uniformly spaced
target positions within [partition_start+128, partition_end-1]:

  position[j] = first + floor(j*(last-first)/(N-1)), j=0,...,N-1.

Reject insufficient-length partitions or duplicate target positions.
Do not change sample counts in response to model results.

Frankenstein: 2,048 training endpoints, 512 calibration, 512 final held-out.
Time Machine: 256 protection-training, 128 protection-calibration,
128 final protection endpoints. All three partitions within each book remain distinct.
For trajectory retention, predeclare 32 uniformly spaced protection-test
prompts, greedy generation for 12 tokens or EOS. Report full generated IDs.

These are held out from this adaptation fit. Pretraining overlap of these
public books is not ruled out. In-domain next-token adaptation is the claimed
task; this is not new factual knowledge or broad instruction following.

## 3. Shared information and writable parameters

Every arm receives exactly the same training prompt IDs, next-token labels,
parent last-hidden states, parent output logits and protection-training data.
No cohort mean, per-key lookup, test-batch information, future token, held-out
state, held-out label or hidden reference trajectory enters candidate fitting.
Training hidden states must be newly observed in this execution, not imported
from R1 NPZ. Calibration observations are permitted only for fixed selection.

Freeze the entire backbone. Let H be the N by d last-hidden feature matrix.
Let C be the sorted union of next-token IDs occurring in the training labels.
Only these K<=2,048 output rows may change. All arms share the same C and write
the same d*K parameters; no new bias, adapter, tokenizer or backbone change.
The base model's full output vocabulary remains in the evaluated softmax.

Reuse the audited HeadInstallation pattern from
static_live.py blob 6634da4861e6b6042fba294a5e01f67cf4bfe140:
actual FP32 weight installation, exact word readback, context/finally restoration,
full restored parent-head digest, and unchanged non-target parameter hashes.
A logit-only correction is not accepted as a weight-edit execution.

## 4. Methods and objective functions

No nuisance directions are inferred from book text. Use the existing rank-0
fixed-readout problem; do not invent same-key equivalences.

Let Delta be d by K; original target rows are W0[C]. Let P be protection-
training hidden states. For each training endpoint y, set
S[i,y]=max(0,max_v z[i,v]-z[i,y]+3), zero elsewhere. This retains the archived
static-head gap-3 target convention.

D: closed-form ridge weight edit:

  J_D = ||H Delta-S||_F^2/(2N)
        + beta*||P Delta||_F^2/(2M) + lambda*||Delta||_F^2/2.

Form A=H^T H/N+beta*P^T P/M+lambda*I and R=H^T S/N.
Solve A Delta=R by FP64 Cholesky, never explicit inverse. For n>d, the primal
solve avoids the unnecessary size of the archived small-n dual matrix.
Require true relative gradient residual <=1e-8 and retain objective and
conditioning diagnostics. Round only W0[C]+Delta^T to FP32 for installation.

B: conventional supervised head training with full-vocabulary cross-entropy,
identical writable rows/features, and identical protection and regularizer:

  J_B = mean_i[-log softmax(z_i + target_rows(H_i Delta))[y_i]]
        + beta*||P Delta||_F^2/(2M) + lambda*||Delta||_F^2/2.

The non-target vocabulary contributes its exact frozen parent log-sum-exp.
It is not discarded or replaced by target-only classification softmax.
Use standard FP64 full-batch L-BFGS with strong-Wolfe line search, zero Delta
initialization, history size 20. Record true initial/final gradient, objective,
iterations, function/gradient evaluations and time. Predeclare a maximum of
2,000 iterations / 10,000 evaluations. Convergence requires
||grad_final||/max(1,||grad_initial||)<=1e-7. An unconverged baseline prevents
a claim of strong-baseline quality advantage or same-quality speedup.
No held-out feedback triggers solver changes.

B is a strong conventional baseline for the same frozen-feature parameter
subspace, not full-backbone SFT or LoRA. Different training losses are explicit;
same information and common retention/evaluation do not make the losses equal.

Both methods have nine fixed candidates:
rho in {1e-6,1e-3,1e-1}, beta in {1,16,256},
lambda=rho*trace(H^T H/N)/d.
No candidates are changed using final held-out outcomes.

C: a numerical control solves exactly J_D using preconditioned CG for D's
selected hyperparameters (rho=1e-3,beta=16 if D selects parent).
Direct and CG receive the SAME A and R. Jacobi-preconditioned CG should not
be disadvantaged by recomputing the original row products each iteration.
Retain the audited independent-per-column/true-residual discipline from
static_head.py blob 99b588c4c4af2dafe3ee10133c6b6a9ba4d5e998.
Cap at 4,096 iterations, true relative residual <=1e-8. Record objective,
FP64 parameter differences, actual FP32 installed differences and predictions.
Use 15 paired timings with randomized order, seed=20261217, OMP/MKL/OPENBLAS and Torch intra-op threads=4, Torch inter-op=1. The same CPU/device/threads apply to every method.
Charge common Gram formation separately. A failed common tolerance invalidates
a same-quality numerical solver speed comparison.

## 5. Calibration and sealed selection

Fit receives only training and protection-training files. Select within D and
B separately using actual installed FP32 heads and new calibration states.
Eligibility requires declared numerical convergence; adaptation calibration
NLL at least 1e-4 nats/token below parent; protection mean KL(parent||candidate)
<=0.01; protection NLL increase<=0.01 nats/token; and at most 1 of 128
protection top-1 decisions changed.

These are frozen task-specific tolerances, not a production guarantee.
Retain every candidate. Minimize eligible adaptation calibration NLL, then
actual installed Delta Frobenius norm, then larger rho, then larger beta.
If none qualifies, select parent for that method.

Persist all candidate files, complete calibration table, selected matrices,
hashes and a selection-frozen event BEFORE loading final labels or acquiring
any final test hidden states. Final evaluation accepts these immutable
artifacts and cannot call fit. Post-test selection changes invalidate the run.

## 6. Final outcomes and actual weight execution

Report parent, selected D, selected B and the predeclared C diagnostic matrix.
C is not promoted using test performance. Each final arm executes NEW complete
model forwards on all final prompts under its actual installed weight matrix.
No cached final logits or old R1 0/64 result substitute for this execution.

Primary outcomes: full-vocabulary mean next-token NLL, perplexity and top-1
accuracy on 512 held-out adaptation endpoints. Retain per-example D-parent
and D-B differences. Held-out target IDs absent from editable C still count;
report their number and never filter them from the main metric.

For 128 protection endpoints report NLL change, KL, full-vocabulary maximum
absolute logit change and top-1 changes. For the fixed 32-prompt generation
subset retain complete 12-token/EOS sequences, first divergence and changed-
sequence count. First-state preservation is not whole-trajectory preservation.

Use a fixed uniformly spaced 16-prompt adaptation-test subset for physical
batch-1 versus batch-16 checks in every final arm. Record any decision or
sequence difference; bitwise FP32 equality across batch shapes is not assumed.

Primary results are the frozen selected arms. Final results are not a tuning
pool. Keep parent fallback, worsened quality, failed convergence, out-of-support
target IDs and all other negative outcomes. Exit 0 is not scientific gain.

Predeclare the interpretation: an observed adaptation benefit requires final
NLL at least 0.001 nats/token below parent while final protection NLL increase
and mean KL each remain <=0.01 and at most one protection first-token changes.
For a same-quality cost comparison to B, D must additionally be no worse than
B by 0.01 nats/token on adaptation NLL, with the same protection limits and a
converged B. Report exact numerical deltas and both costs regardless of whether
these criteria pass. These fixed corpus-level thresholds are not confidence
bounds or population safety claims.

## 7. Cost accounting and conclusion boundaries

Shared feature acquisition uses 2,944 length-128 prompts: 376,832 input-token
visits. Four final arms, 512 adaptation and 128 protection prompts per arm,
32 protection trajectories per arm up to 12 tokens, 16 batch-1 audit
prompts per arm, and an independent batch-16 audit of those 16 prompts per arm give a no-KV-cache upper budget of 925,952 backbone input-token
visits. EOS can reduce this. Record actual tokens, physical batches, decoder
steps, synchronization and wall time. This is the scientific workload bound, not a runtime prediction; separately count any loader-parity or warmup forwards.

Charge separately: environment/setup and cold start; model hashing/load;
corpus/tokenizer preparation and transfers; shared backbone acquisition;
moment formation; all nine candidate fits per method and line-search calls;
calibration/selection; serialization and physical installation; final forwards
and generation; restoration, verification and failures.

Each method's complete cost includes the common feature acquisition plus
its own fits/selection/installation. Do not give one method cached features
while charging extraction only to the baseline. Fifteen paired direct/CG
timings compare equal-accuracy quadratic solvers; they are not a whole-model
backpropagation or full training speed comparison.

The verified 14M config has hidden width 128. At most 2,048 output rows change,
so FP64 Delta has at most 262,144 coefficients (~2 MiB). No new model bias or
backbone parameter is introduced. This profile does not exercise the bounded
native 65-wide ingress or recover a general historical parameter field.
Two machines used for tokenization and inference are not evidence of
efficient decentralized training.

The books are archival public inputs that may have been used before or during
pretraining. The claim is a newly frozen adaptation/evaluation procedure with
new model observations, not an independently sourced corpus or population-wide
language guarantee. Positive evidence narrows PFT-13 for this model and task;
the original large-model/general-weight claim remains outside this scope.

## 8. Current concrete prerequisites

Raw cached books have been rehashed by the resource agent:
- frankenstein.txt: 448,885 bytes,
  SHA256 2b97b7f8aad508649481d8dd4f6b54f9b965ddb3ba634e9151c815f537b49e42.
- time_machine.txt: 204,384 bytes,
  SHA256 2892e919000e17c83e1dac51b30f4675db50536b644d7579fe8a89bb399a9bdc.
Both are under ROG
/home/qian-qi/HeptaRuntimeTasks/pft-native-transfer-20261214-065e51657624/offline_v2/.

The 14M config SHA256 is
f97f966a66c444890ed461fff2a51eefb15d74303df05b948124719f199b0b17,
with hidden size 128, six layers, four heads. Its original path is
/home/qian-qi/HeptaRuntimeTasks/pft-original-core-recovery-20261214-065e51657624/run02/core_extracted/models/pythia-14m/config.json.

Pending gates: rehash the actual 14M tokenizer, bind/qualify the model loader,
and freeze the executable source/exact split files before new forwards.
The tokenizer's recorded prior pin is
870f4e2baa6b683221fa52004d5d6f40ab8c9d31961617304b78c910c2c3caf2
(2,114,042 bytes); this prior record alone is not a current qualification.
Existing offline transformers 4.57.3, huggingface_hub 0.36.0 and tokenizers
0.22.2 wheels may enable a canonical loader in an isolated environment.
Their existence is not proof of successful import or model execution.

The pinned original 70M weight and required Keras H5 reconstruction anchor
were not found in the resource agent's completed narrow cache search.
The 70M path remains explicitly unavailable; no 14M result will be relabelled.
The SST-2/WikiText Arrow caches exist, but no current pyarrow reader was found.
Real text files therefore provide an executable data route without inventing
synthetic replacements. No model fit or forward has yet been executed here.


## 9. Binding execution amendments

These amendments supersede any less specific wording above. D and CG use ||A Delta-R||_F/max(1,||R||_F), and also retain each column's true residual. B uses Frobenius norms, a single L-BFGS step with global iteration and closure budgets, and independent accepted-point objective/gradient recomputation; its step return value is not a final loss. Zero-update compressed CE is checked per example and in gradient against real parent full-vocabulary logits in float64. Every planned B candidate must converge before a complete-grid strong-baseline search or same-quality search-cost advantage is claimed. The grid remains nine rho/beta combinations per method, 18 total fits; this is not a claim about all CE algorithms or hyperparameter grids.

For every matching rho/beta, report both training objectives at D and B, final-gradient norms, and ||gradient||_F^2/(2 lambda), with cross-objective strong-convexity checks. Re-evaluate these quantities at the actual FP32 installed updates as well. These are floating-point diagnostics, not interval certificates. Hash the immutable head complement and all non-head parameters, not merely the writable rows. If D selects parent, C compares with the independent D diagnostic at rho=1e-3,beta=16. Calibration observes the actual installed head. Selection is create-only, hash-bound, and precedes all final-test acquisition. The separate evaluation entry contains no fitting or selection code.

The batch audit concerns the immediate next-token output only. Independent batch-16 execution contributes another 8,192 backbone input-token visits and is included in the 925,952 upper bound. Loader qualification/warmup are separately charged. Repeated contexts anywhere across the six sampled sets reject preparation; no silent resampling. Fixed bounds and counts may only change through a new recorded pre-fit amendment after preserving the failure. Current tokenizer bytes have now been independently rehashed by hia_systems and match 870f4e2baa6b683221fa52004d5d6f40ab8c9d31961617304b78c910c2c3caf2.
