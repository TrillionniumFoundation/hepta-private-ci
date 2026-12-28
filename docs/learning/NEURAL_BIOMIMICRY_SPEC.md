# Functional neural biomimicry implementation specification

**Plan:** `HEPTA-GLOBAL-MODULAR-DEVELOPMENT-PLAN` v8.0.0  
**Specification:** `ALG-NEURAL-BIOMIMICRY`  
**Bound modules:** `neuron.runtime`, `intuition.policy`, `learning.operator`, `learning.plasticity`  
**Documentation state:** `closed`  
**Implementation state:** not implied

## 1. Scope, ownership and non-claims

This specification defines a testable functional-biomimicry level for Hepta. `neuron.runtime` produces bounded temporal signals and checkpoints. `intuition.policy` consumes those signals for calibrated fast decisions. `learning.operator` supports replay and prediction-error candidates. `learning.plasticity` proposes next-snapshot parameter or topology changes.

The term “neuron” does not claim biological equivalence. NDU supplies preference, utility and adaptation objectives; actual cellular update mechanisms require their own algorithm and evidence. A local language model, recurrent state or sparse activation alone is insufficient. Neuromorphic hardware, spiking dynamics, timing-dependent plasticity and energy claims remain a separate research level.

### DecisionCell is the common trainable unit

A Hepta DecisionCell is a logical, stateful decision unit within the existing
Neuron/Intuition substrate. Laya is its initial trainable backend candidate;
backend-neutral ports also admit qualified compact/distilled or numerical models.
The stable unit is the decision contract, not the vendor model or Python API.
A cell is not a biological neuron, top-level module, process, database or complete
NDU subject. Its purpose is an uncertain semantic decision that can improve from
experience. Exact arithmetic, schema checks, signature verification, truth
ownership, transaction commit and reflex vetoes remain deterministic.

System 1 comprises cells, temporal state, approved memory features and action
policies. NDU-guided System 2 provides recursive valuation and learning/credit
signals for admissible actions and next-snapshot parameter updates. Cells need
not each instantiate a heavy solver or an independently running trainer.
`NDU_FBSDE_SPEC.md` owns that optimization semantics; `../cns/TECHNICAL.md` owns
organ composition. This extension specifies a target and does not relabel native
sparse kernels, model receipts or fixture tests as a trained cell implementation.

## 2. Symbols, dimensions, units and normalization

| Symbol | Meaning | Pilot bound |
|---|---|---:|
| `x_t` | approved encoded input | `d_x <=256`, normalized |
| `h_t` | bounded temporal state | `d_h <=256`, Q24 in `[-8,8]` |
| `z_t` | pre-competition activation | `d_z <=512` |
| `a_t` | sparse post-competition activation | top-k, `k/d_z in [1%,20%]` |
| `theta_t` | adaptive threshold | one per unit or group |
| `e_t` | eligibility trace | same shape as trainable local weights |
| `m_t` | low-dimensional neuromodulator | `d_m <=8`, each in `[-1,1]` |
| `delta_t` | prediction error | bounded Q24 |
| `W` | selected local adapter/head weights | immutable current-snapshot artifact |
| `Delta W` | proposed update | trust-region bounded, next snapshot only |
| `tau_h,tau_e,tau_theta` | decay constants | positive versioned scalars |

All dimensions, normalization, top-k policy, inhibitory graph, thresholds, decay constants and fixed-point scales are artifact fields. Runtime state is generation-bound. A process may not combine a checkpoint from one encoder or tokenizer with another generation.

## 3. Formal model and invariants

A pilot temporal cell is

\[
\tilde h_{t+1}=\rho_h h_t+F_W(x_t,h_t),\qquad
z_{t+1}=G_W(\tilde h_{t+1})-\lambda_I L a_t-\theta_t,
\]

\[
a_{t+1}=\operatorname{TopKPositive}(z_{t+1},k),
\qquad
h_{t+1}=\operatorname{clip}(\tilde h_{t+1},-H_{max},H_{max}).
\]

`L` is a registered nonnegative lateral-inhibition matrix with zero diagonal. Competition is deterministic for equal activations through canonical unit ordering. Threshold homeostasis is

\[
\theta_{t+1}=\operatorname{clip}
(\theta_t+\eta_\theta(\bar a_t-a_{target}),\theta_{min},\theta_{max}).
\]

The bounded eligibility trace and three-factor candidate update are

\[
e_{t+1}=\lambda_e e_t+\psi(pre_t,post_t),
\]

\[
q_t=B_m m_t,\qquad
\Delta W_t^{(g)}=\Pi_{\mathcal T_g}[\eta_w\,q_{t,g}\,e_t^{(g)}],
\qquad
W_{candidate}=W_{selected}+\sum_t\Delta W_t.
\]

`B_m` is a manifest-bound map from the `d_m<=8` modulator vector to registered parameter groups `g`; every row has `L1` norm at most one. This removes ambiguous broadcasting between a low-dimensional modulator and a weight-shaped eligibility trace.

`m_t` is derived from independently observed prediction error, utility residual and safety/resource modulators. It cannot contain credentials or authority. `Pi_T` is a trust region: per-layer relative norm, global norm, sign/monotonicity constraints and quantization limits are all enforced.

Runtime never mutates selected `W`. It accumulates an immutable proposal or sufficient statistics for a future artifact. Homeostatic state may evolve inside the current temporal checkpoint only within declared bounds; it cannot change model topology or hard constraints.

Replay consolidation uses immutable episodes sampled by a preregistered mixture of recency, surprise, underrepresented objective class and old-task retention. Replay cannot turn deleted or revoked rows back into eligible data. Prediction error is measured against a frozen world-model revision and an independent outcome.

### Cell computation and parameter factorization

For cell i, (h_next, q_i, mu_i)=F_Theta_i(observation, h_i, messages, boundary).
q predicts outcomes or task labels; mu is the deployed policy after complete legal
set admission, masking and any declared exploration. They have separate output
semantics even when sharing features. Abstain, request-more-evidence and request
slow-path are explicit admissible outcomes, not manufactured confidence values.
A hidden embedding is not directly an identified NDU preference state; the
preference filter/head and its uncertainty are explicit.

The default effective model is Compose(base, organ_adapter, cell_adapter, heads).
For a compatible adapted linear layer, W_i=W_base+B_organ*A_organ+B_i*A_i.
Record layer names, shapes, ranks, scaling and composition order; this additive
example is not a valid merge rule for arbitrary adapter architectures. Zero deltas
must reproduce the base profile within its declared numeric tolerance. Different
base/tokenizer/normalizer revisions cannot share an old adapter or checkpoint
without explicit compatibility or a tested state transformation.

Each cell has independently addressable trainable parameters, but shared tensors
are immutable and physically deduplicated where scope and runtime permit. Shared
optimizer mutation during inference is forbidden. Full-model specialization is an
exception justified by task separation, data support and equal-budget benefit.
Data-poor cells may use a shared head plus isolated state indefinitely; no update
is a normal outcome. A default head is not assumed small: count actual trainable
tensors, optimizer memory and activations for the selected profile.

### Cells participate in circuits; not every control node is a cell

The [Neural Circuit contract](../modules/automation.taskflow/TECHNICAL.md#41-neural-circuit-target-and-legacy-boundary)
connects cells to deterministic guards/transforms, waits, joins and organ calls.
A routing/termination decision may itself use a DecisionCell, but event eligibility,
deduplication, budgeting, checkpoint CAS and effect authorization remain deterministic.
Keep cell memory, circuit activation cursor and organ membership with their existing
owners. Multiple circuits can reuse a cell implementation while isolating scoped
state and run-specific activations; they cannot concurrently overwrite one shared
mutable checkpoint or trained tensor without the owner's admitted policy.

Record the actual effective model and policy for durable choices. Recovery consumes
committed results instead of recomputing historical decisions with new parameters.
Pure local rebuildable activations may use bounded checkpoints, but persistent
progress cannot depend on an output lost before an effect-relevant choice commits.
Future updates improve both the cell and the circuit policy against named versions;
a more accurate cell alone does not prove better routing or termination.

### Capacity model and conditional approximation statement

A DecisionCell is a parameterized vector map or stochastic kernel, including input
combination and memory. Treat `(G, Theta, rho, S)` as the meta-network and distinguish
inference `x -> F_(G,Theta,rho)(x)` from training evolution of `(Theta,rho,G)`.
Every expressivity claim declares input domain, observable encoding, target class,
output/action space, norm, history horizon and capacity/precision growth variables.
Existence of approximants, an algorithm finding them and generalization are separate.

**Conditional static sufficient condition.** Let K be a compact subset of R^d,
and f:K->R^m continuous. Suppose the allowed family can realize affine maps with
bias, a fixed continuous nonpolynomial activation sigma, arbitrary finite parallel
width and affine readout, without intermediate information loss. Then it contains
all finite sums `sum_i a_i sigma(w_i^T x+b_i)` componentwise and is uniformly dense
in C(K;R^m). Proof: embed such a feedforward network as a finite acyclic subcircuit
and apply the classical nonpolynomial-activation approximation result. If local
kernels only approximate these operations, use the finite-composition error bound
below and allocate local tolerances on compact reachable tubes. This is a
conditional containment argument, not a new theorem about a fixed Laya backend.

Trainable biases, input access, independent coefficient freedom and readout are
substantive premises. A frozen tokenizer/encoder can identify distinct inputs;
a fixed adapter rank and parameter mask can restrict the function family. Finite
bit width introduces quantization floors. Arbitrary accuracy refers to a family
whose relevant capacity/precision can grow; current finite resource limits are not
silently lifted. For variable legal-action masks, declare each continuous mode or
an appropriate distributional criterion; no uniform continuous approximation of
arbitrary discontinuous authority logic is claimed. Existing exact guards remain.

**Information bottleneck.** If all downstream access factors through a fixed
encoding q and q(x1)=q(x2), deterministic output g(q(x)) has worst-case error at
least `||f(x1)-f(x2)||/2` on that pair, by the triangle inequality. For identity on
[0,1] and at most M possible reconstructed scalar values, uniform error is at least
`1/(2M)`: M radius-epsilon intervals must cover an interval of length one. More
downstream nodes cannot recover lost distinctions. This statement assumes no
side channel, source reread or additional queries; those mechanisms change the
information budget and must be counted. Finite-label circuits are not universally
incapable; the fixed bottleneck is the restriction.

**Dynamic target.** For a fixed finite horizon, analyze the policy as a function
of an explicitly bounded encoded history or a justified sufficient state. Infinite
history requires a restricted class such as fading-memory filters, a declared
history norm and stability assumptions. Fixed finite state does not represent
arbitrary history dependence to arbitrary accuracy. Memory-owner access may expand
available information but does not make a fixed summary automatically Markov.

### Representation transport and measurable depth

Separate the non-authorizing representation output from the discrete action output.
Representation contracts specify tensor dimensions, precision, normalization,
source scope, missingness, approximation tolerance and the compatible parameter
bundle. A reference permits reread only through its owning source/freshness checks.
No latent or gradient field may encode authority, reinterpret a typed command or
cross a principal boundary implicitly. Message-budget exhaustion is observable:
use declared compression/reread/abstention, never a silent label substitution.

Unroll feedback into the observed causal activation DAG. For activation v define
`d_cell(v)=is_cell(v)+max_parent d_cell(parent)` with empty maximum zero; report
maximum and workload quantiles over completed runs, with censored/cancelled runs
separate. Count reactivation in later rounds, but report transport retries and
waits separately rather than calling them extra learned depth. A parallel fork
uses maximum path depth, not the sum of sibling depths. Graph nesting adds none.
Causal activation depth, sequential Cell depth, model-internal operator depth,
contiguous differentiable depth and training unroll/truncation length are distinct
metrics; annotate a nondifferentiable boundary rather than summing a fictional
end-to-end gradient chain. Shared weights count once as independent parameters
and once per actual invocation as computation.

### Compositional approximation and feedback stability

Let `f=f_D o ... o f_1` and an approximate composition use `fhat_i`. On common
compact reachable tubes that contain both trajectories, assume
`sup ||fhat_i-f_i|| <= epsilon_i` and f_i is L_i-Lipschitz. Starting at the same
input, `e_i <= epsilon_i + L_i*e_(i-1)`, hence

\[
 e_D\le\sum_{i=1}^{D}\epsilon_i\prod_{j=i+1}^{D}L_j.
\]

This follows by adding/subtracting f_i at the approximate preceding state and
induction. It requires the tube/domain premises at every stage, not just training
samples. For a DAG apply the same recurrence over the declared joint parent norm;
aggregation and skip-path gains are included. If L_i<=1, errors add; for constant
L<1 and epsilon_i<=epsilon, they are bounded by epsilon/(1-L). These are conditional
bounds, not a measured Hepta global stability certificate. Estimated Jacobian
norms are diagnostics unless an enclosing bound is established.

Hard routing needs a margin or a probabilistic wrong-branch bound; the smooth
composition bound alone does not cover branch changes. For feedback, choose an
explicit finite unroll bound, suitable contraction, Lyapunov or input/output gain
condition on the operating region. Forcing every memory channel to contract can
lose long-horizon information; preserve registered memory paths and test retention.
Stop on no-progress/budget/freshness failure without treating unknown effects as
pure repeatable computation. No general efficacy follows from increased depth.

### Heterogeneous state and delayed circuit updates

Choose a kernel independently of the functional lineage. The common stem is the
lifecycle and typed computation contract; a shared encoder is a separately
measured implementation choice. A memory register, temporal predictor and
deterministic verifier need different state semantics under the same contract.
Keep the Laya candidate, frozen shared encoders and small numerical heads in the
same measured backend comparison.

For fixed inputs and parameters, assume component gain bounds
`||F_i(x)-F_i(y)|| <= sum_j A_ij ||x_j-y_j||`, with `A >= 0`.
If `w > 0` and `q < 1` satisfy `A*w <= q*w`, the weighted maximum norm
`max_i ||x_i-y_i||/w_i` contracts at a synchronous update. The bound must cover
the operating tube and admitted routing modes, not just a sampled Jacobian.
Switched modes need a common bound or a separate switched-system argument.

Asynchronous comparisons must fix the update schedule and read timestamps,
bound read age, and require every component to update within a finite window.
Contraction then applies over complete epochs that flush stale history and update
every component, not to each individual cell call. Independent schedule or branch
changes need additional timing/routing error terms. Quantization, message
compression and kernel approximation enter as per-update disturbances.

Precisely, index completed updates by `k -> k+1`, with initial history `[-D,0]`.
Let every sliding window of `M` steps update each dynamic component, and each read
have age at most `D`. Legal mixed snapshots must remain inside the gain-bound
domain. Define `E(k)=max_i ||h_i(k)-g_i(k)||/w_i`,
`V(k)=max_{k-D <= s <= k} E(s)`, and `L=M+D`. For the same inputs, kernel/profile,
schedule and read versions, `V(k+L)<=q*V(k)` and
`E(k)<=q^floor((k+D)/L)*V(0)`. Each updated component first falls below `q*V(k)`;
within `M` steps all have updated, and another `D` steps remove stale history.
This proves the epoch inequality; induction gives the stated rate. No completed
update or uniform wall-time bound follows from a queued or pending call.

If the total residual difference between the compared updates is bounded by
`epsilon_i`, put `epsilon=max_i epsilon_i/w_i` and `R=epsilon/(1-q)`. Then
`E(k)<=R+q^floor((k+D)/L)*max(V(0)-R,0)`: the positive excess over `R` satisfies
the same homogeneous comparison. Residuals include all arithmetic and coding
errors; two independently perturbed trajectories generally require both bounds.
Do not replace this with `V(k+L)<=q*V(k)+epsilon`: repeated updates inside an
epoch can add disturbances repeatedly. For two independent scalar cells with
gain `1/2`, disturbance `1`, schedule `(1,1,2)` and zero initial state, `M=3,D=0`
but `V(3)=1.5`, exceeding that incorrect formula's value `1`.

A persistent MEM hold has self-gain one. Treat its committed output as an
explicit bounded input to the contracting subgraph, or use a hybrid invariant
preserving its state. Do not introduce decay merely to satisfy contraction.
Zero elapsed-time temporal dynamics preserve the numerical hidden state exactly;
discrete memory commands and counters follow their own operation contracts.
Positive-time steps declare rounding and overflow semantics.

Wrap the existing Sparse V1 path in a compatibility adapter that preserves its
persisted encoding, then add one HIA
persistent or temporal state layout. The common envelope binds owner/run/cell,
epoch/revision, predecessor, kernel/state ABI, parameter version, event and
availability times, and state/message limits. Kernel-specific codecs validate
payloads. Prepare/step proposes; the existing owner checks and commits. Migration
uses a versioned mapping, never reinterpretation of old bytes. Both kernels must
reach the real consumer and cold recovery before the heterogeneous path passes.

Begin composition with a serial macro-step whose consumed read set is frozen.
Record consumed output versions and availability times. Independent cell CAS
operations do not make a seven-cell step atomic. An unknown native call retains
its original intent and reservation. Matching headers or digests do not replace
validation of the operation's complete state-transition semantics.

## 4. Deterministic reference algorithm

```text
validate exact encoder, head, threshold, inhibition and checkpoint generation
encode approved input with frozen local encoder
update bounded temporal state in fixed-point arithmetic
subtract lateral inhibition and adaptive threshold
select deterministic top-k positive activations
update activation-rate moving average and bounded threshold
update eligibility trace from registered local pre/post rule
compute OOD, confidence and abstention signals
append checkpoint and signal receipts atomically
if a low-dimensional independent modulator exists:
  accumulate trust-region-bounded next-snapshot update proposal
never replace current model or topology
```

Golden vector `BIO-GV-001` uses two units, `z=[0.8,0.6]`, `k=1`, inhibition `L=[[0,1],[1,0]]`, prior activation `[0,1]`, `lambda_I=0.2`, thresholds `[0.1,0.1]`. The adjusted values are `[0.5,0.5]`, or `[8388608,8388608]` in signed Q24; canonical ordering activates unit `0`. With `a_target=0.5`, `eta_theta=0.1`, and per-unit activity `[1,0]`, the next thresholds are `[0.15,0.05]`, or `[2516582,838861]` in Q24. With `lambda_e=0.5`, prior eligibility `[1,-1]`, and zero local increment, the next eligibility is `[0.5,-0.5]`. The selected weight digest must remain bit-identical.

## 5. Trainable or estimated algorithm

The encoder is frozen during a runtime generation. Pilot trainable candidates are small adapters or heads, not unrestricted full-model retraining. Training separates:

- representation reconstruction or contrastive objective for approved local features;
- prediction-error head for expected next observation/outcome;
- calibration/OOD head;
- sparse competition and activation-load regularizers;
- temporal stability and state-recovery loss;
- eligibility-alignment loss comparing local proposals with a bounded offline gradient oracle;
- old-task retention and subgroup safety losses.

The loss is

\[
L=L_{task}+\lambda_pL_{prediction}+\lambda_cL_{calibration}
+\lambda_sL_{sparsity}+\lambda_hL_{homeostasis}
+\lambda_eL_{eligibility}+\lambda_rL_{retention}.
\]

A local three-factor rule is not assumed equivalent to backpropagation. Its cosine agreement, utility effect, stability and retention are measured. Candidates with high agreement but poor causal utility fail. Hyperparameters and replay mixture are immutable manifests and evaluated on future windows.

### Local Laya adaptation and consolidation

The source-review candidate is NandhaKishorM/laya at
`c7527708f9f5220c669d8aa385077cd28d04708a`. Its `DecisionModel` exposes an encoder,
typed head, scorer and act head; `Agent.system_one` is a no-gradient inference
entry. Local training must use the underlying tensor model rather than returned
JSON. The input sequence jointly contains question, options and state, so a
state-only embedding cache cannot silently replace its question-conditioned
encoder. These observations identify an integration surface, not an installed
Hepta backend or a measured speed/calibration result.

Begin with a frozen base and registered trainable heads/adapters. A shared trainer
serves bounded jobs with per-cell/organ scope; do not create a trainer service per
cell. Bind fixed datasets, optimizer configuration, random streams, model code,
selected precision/device, normalization and parameter masks. An actor objective
uses NDU-consistent advantages or an explicit distilled policy target. Prediction,
calibration, retention and uncertainty losses retain their own semantics; an
internal utility increase cannot label a prediction correct. Critic targets are
frozen/cross-fitted. Training/calibration/evaluation/future data splits are disjoint
at the correlated episode and source-group level.

Three-factor eligibility updates remain a candidate mechanism for bounded local
heads. They are not the exact gradient of a full Transformer. Measure alignment
with a bounded gradient oracle, organ utility and retention before use. Larger
Laya updates use conventional local tensor training through learning.operator;
learning.plasticity bounds candidate parameter groups and structural proposals.
NDU's stochastic Z is not a weight gradient. Selection remains outside the trainer.

Specialization inherits a compatible base/organ bundle. Organ consolidation can
distill supported behavior from several cells, followed by local readaptation and
retention evaluation. Do not blindly average arbitrary fine-tuned weights or
interpret parameter averaging as knowledge transfer. Cell, organ and base update
cadences are independently scheduled against named compatible reference bundles.
Sharing updated parameters across principals requires explicit data-use policy;
shared infrastructure does not authorize pooling private replay or gradients.

### Shared weights with independent working memory

Common/domain/Agent parameters are immutable shared artifacts; h, recurrent gates,
eligibility/fast-adaptation state and run-local caches belong to the local Agent
or explicitly scoped episode. Common weights do not imply shared hidden state or
permission to pool private gradients. A new clean Agent gets admitted initial state,
not a live clone of another's context. Shared serving must reset and namespace
mutable buffers and KV by consumer/workspace/purpose/bundle; reuse only declared
safe immutable computation, with scope/freshness checked.

Experience affects broader parameter scopes only through permitted training views
and evaluated compatible candidates. Keep local adaptation local until broader
source/consumer use is explicitly allowed. Any prospective test-time fast-weight
memory needs its own scoped mutable-state profile and checkpoint/recovery rules;
it cannot write selected common weights in place. Data/model leakage and negative
transfer are evaluated separately from prompt isolation. Source facts and current
permissions still come from owner reads, never solely from learned parameters.

## 6. Data, protocol and lineage schema

The following records are canonical cross-module protocols registered in `docs/contracts/CONTRACTS.json` and `docs/contracts/PROTOCOL_SCHEMAS.json`:

```text
NeuronCheckpointV1 {
  checkpoint_id, predecessor, generation, encoder_digest,
  head_digest, temporal_state_digest, threshold_digest,
  activation_summary, eligibility_digest, logical_sequence,
  normalization_digest, expiry
}

NeuronSignalReceiptV1 {
  signal_set_id, checkpoint_before, checkpoint_after,
  model_runtime_digest, input_feature_digest,
  signals, activation_sparsity_ppm, inhibition_residual,
  prediction_error, confidence_ppm, ood_ppm, abstain
}

PlasticityProposalV1 {
  proposal_id, selected_artifact, dataset_digest,
  update_rule_digest, modulator_digest, eligibility_digest,
  parameter_delta_digest, trust_region_metrics,
  retention_metrics, evaluator_receipts, rollback_predecessor
}

TopologyProposalV1 {
  proposal_id, predecessor_topology, operation,
  typed_nodes_edges, compatibility_plan, resource_delta,
  security_review, lesion_plan, rollback_plan
}
```

### Internal plasticity proposal compatibility profile

The Rust `hepta-plasticity` records described here are internal deterministic records, not replacements for the canonical JSON `PlasticityProposalV1` or `TopologyProposalV1` protocols above. The legacy internal record uses domain `hepta.plasticity.proposal.v1`. It remains available only through explicit version-1 read dispatch. Its historical digest cannot be fully recomputed from the stored record because the old preimage included `maximum_absolute_delta` but the stored record omitted that field. Consequently, a V1 read may validate bounds, ordering, lineage, nonzero digests and deny-all authority, but it treats the historical digest as opaque. New V1 creation and append fail closed, and V1 is never silently converted or relabeled as V2.

The only new-write profile is the parameter-only `ParameterProposalV2`. It contains no topology operation and uses domain `hepta.plasticity.parameter-proposal.v2`. The exact SHA-256 preimage is:

| Ordinal | Source | Canonical bytes |
| ---: | --- | --- |
| 0 | domain | literal UTF-8, unframed |
| 1 | version | `u16_be(2)` |
| 2-4 | proposal, proposer and evaluator IDs | each `u32_be(UTF-8 length) || UTF-8` |
| 5 | selected artifact digest | raw 32 bytes |
| 6-7 | window ID and window digest | framed ID, then raw 32 bytes |
| 8-9 | baseline and candidate generations | each `u64_be`; candidate is the exact successor |
| 10-16 | dataset, update-rule, modulator, modulator-broadcast, eligibility, evaluation and rollback-predecessor digests | each raw 32 bytes in the stated order |
| 17 | norm-profile digest | raw 32 bytes |
| 18 | candidate count | `u32_be`, in `[1,32]` |
| 19 | candidates | canonical candidate sequence described below |
| 20 | status | `u8(0)` for `requires_independent_acceptance` |
| 21 | authority mask | `u8(0)`; every authority bit is false |

Caller-supplied candidates are sorted by candidate ID and exactly one is `no_change`. A candidate encodes framed candidate ID, kind code (`0=no_change`, `1=update`), `u32_be` delta count, sorted deltas, `u32_be` layer-metric count, sorted layer metrics, global delta squared norm and global baseline squared norm. A delta encodes framed layer ID, framed globally unique parameter ID, signed Q32 delta/lower/upper raw values as `i64_be`, then its raw 32-byte evidence digest. A layer metric encodes framed layer ID, delta squared L2 norm and baseline squared L2 denominator as unsigned `u128_be`. Global squared norms are also `u128_be`. `no_change` has no deltas and zero delta norms; every update candidate has at least one nonzero delta. The envelope contains one bounded supplied candidate set, not several selected or final proposals, and contains no selection field. At most 4,096 deltas may occur across that supplied set, and a norm profile contains `1..256` layers.

The norm profile uses domain `hepta.plasticity.parameter-norm-profile.v1` and encodes selected artifact digest, `u32_be(5000)` per-layer maximum relative norm in ppm, `u32_be(2500)` global maximum relative norm in ppm, `u32_be` sorted layer count, each framed layer ID plus nonzero baseline squared L2 Q64 denominator as `u128_be`, and the checked sum of those denominators as global baseline squared L2. For every candidate and layer,

\[
\frac{\lVert\Delta_l\rVert_2}{\lVert W_l\rVert_2}\le 0.005,
\qquad
\frac{\sqrt{\sum_l\lVert\Delta_l\rVert_2^2}}{\sqrt{\sum_l\lVert W_l\rVert_2^2}}\le 0.0025.
\]

Checks compare squared integer ratios and fail on overflow. The global denominator is the sum over the complete declared layer profile, so a small layer can pass the global aggregate while failing its own layer gate; the `0.5%` layer constraint is not rendered redundant by the `0.25%` aggregate constraint. The profile digest binds denominators to the selected artifact identity, but does not prove that a caller supplied a complete or truthful artifact profile. Likewise, structural checks over the supplied candidate sequence do not prove generator-relative candidate completeness; unequal proposer/evaluator ID strings do not authenticate independent identities; and nonzero artifact, window, dataset, update, modulator, eligibility, evaluation or per-delta evidence digests do not authenticate their provenance, freshness or completeness. Independent consumers must verify those external facts before any selection or acceptance. This internal record alone cannot support either decision.

Registry identity is `(selected_artifact_digest, window_id)`. Re-appending byte-identical V2 semantics is idempotent; any other record for the occupied slot conflicts, including a changed window digest. Proposal IDs are unique independently of slot identity. Capacity is caller-configured and capped at 4,096; it counts distinct retained V1 records plus inserted V2 slots. Rejected conflicts and idempotent retries consume no capacity.

Golden migration vector `PLASTICITY-V1-GV-001` has a 307-byte legacy preimage and digest `a143a54a94d60d2734237612f1c2e0af4b4d986ea52efa6099765b83442dedb4`. It is read-only and cannot be upgraded. Golden vector `PLASTICITY-V2-GV-001` uses proposal `proposal:2`, proposer `proposer:1`, evaluator `evaluator:1`, selected-artifact seed `selected-artifact`, window `window:1` with digest seed `window`, generations `7 -> 8`, digest seeds `dataset`, `update-rule`, `modulator`, `broadcast`, `eligibility`, `evaluation`, rollback equal to the selected artifact, layer denominators `layer:a=1000000` and `layer:b=4000000`, and two candidates. `candidate:no-change` has no deltas; `candidate:update` has `(layer:a, parameter:a, 2, -10, 10, SHA-256("delta-a"))` and `(layer:b, parameter:b, -3, -10, 10, SHA-256("delta-b"))`. The norm-profile preimage is 156 bytes with digest `d31bd6f69d36817557272d747e5209d431e3ef3058e6f415dc57da4f8f98fb97`; the complete V2 proposal preimage is 898 bytes with digest `e2ecdc9e0fd3278865665a2b0b168a3048919e86e8979e2e90bc6e5db9ab357c`. These are independently encoded fixed oracles, not values captured from the Rust implementation.

Checkpoints are append-only and generation-specific. A compact checkpoint may summarize eligibility but must preserve replay-equivalent recovery within tolerance. Artifact lineage includes encoder, tokenizer, preprocessor, quantization, license/SBOM, device/runtime, dataset, training code and real consumer evidence.

### Decision-cell design records and owner mapping

The following names are design records, not registered wire IDs or Rust API
claims. Extend existing contracts only where semantics fit; otherwise register a
new producer/consumer version before implementation admission. Never reinterpret
existing NeuronTickInputV1, NeuronSignalReceiptV1 or BodyGraphSnapshotV1 bytes.

| Design record | Required semantic contents | Existing owner responsibility |
| --- | --- | --- |
| cell declaration | scoped cell and organ IDs; NDU subject reference; typed input/output/termination contracts; state schema; effective parameter bundle; permitted action templates; budget and fallback | neuron.runtime for local configuration; existing organ composition for membership |
| cell step | run/objective/body and cell generations; exact predecessor; source-bound observation and message IDs; causal sequence; monotonic deadline; complete candidate set/order; omissions; current resource allocation | neuron.runtime checkpoint writer; inference.control supplies authenticated model result |
| cell result | proposed state successor; typed prediction distribution; actual action policy/propensity or deterministic-policy identity; abstention/OOD/calibration disposition; consumed resources; effective bundle identity | neuron.runtime state; intuition.policy action; no effect authority |
| learning example | cell/organ decision IDs; joint or sequential behavior law; critic/objective/bundle revisions; independently observed outcome/watermark; credit/support diagnostics; deletion lineage | learning.ledger canonical facts; utility.ndu/learning.operator derived values |
| parameter bundle | base code/weights, tokenizer and preprocessing; organ/cell deltas and heads; shapes/order/precision; state compatibility; calibration and policy digests; predecessor; source dataset and optimizer artifact references; revocation lineage | learning.artifacts immutable bytes/manifests; existing selector admits adoption |

The checkpoint key adds a scoped cell slot beneath the existing owning subject;
it is not a new global owner. Existing single-writer CAS and outbox semantics
apply. A model reply cannot commit state or execute its proposed action by itself.
Model replacement drains in-flight work and publishes a coherent compatibility
bundle; independent unrelated organs need not change simultaneously.

The existing internal ParameterProposalV2 permits at most 4096 scalar deltas.
Retain it for bounded local updates. Larger adapter/full-model candidates must use
a versioned artifact-level delta reference with validated tensor inventory, bounds,
source/target identities and lineage; do not inflate the scalar protocol or claim
that an arbitrary nonzero digest proves a complete trained artifact. Such a new
adapter is a remaining implementation task, not introduced as an accepted wire
format by this documentation amendment.

## 7. Numerical stability, complexity and resource bounds

Pilot runtime cost is bounded by `O(d_h*k_f + |E_I|)` for sparse fan-in `k_f` and inhibitory edges `E_I`. No dense `d_h^2` path is allowed above `d_h=256` without qualification. p95 signal latency is `<=3 ms`, p99 `<=8 ms`, transient allocation `<=512 KiB`, active checkpoint `<=1 MiB`, and checkpoint write amplification `<=4x` logical bytes.

State norm, activation rate, threshold, eligibility norm, modulator norm and update norm are hard bounded. Pilot values are `H_max=8`, eligibility norm `<=4`, modulator absolute value `<=1`, per-layer relative parameter delta `<=0.5%`, global relative delta `<=0.25%` and at most one proposal per artifact/window.

Replay batches are bounded by rows, bytes, objective classes and age. Consolidation has a declared resource budget and cannot starve foreground operation. A missed replay window is observable degradation, not permission for an unbounded catch-up queue.

### Bounded cell adapter contract for implementation

The target internal interface separates prepare, inference, policy and commit:
`prepare_cell_step` validates a frozen definition and owner inputs without writes;
`infer_cell` consumes an admitted inference reservation and returns tensors with
runtime identity; `decide_cell` returns a complete legal behavior policy and state
proposal; `commit_cell_step` CAS-publishes state/receipt through the existing owner.
`propose_cell_update` consumes an immutable dataset, fixed value/credit profile,
trainable-parameter mask and budget and returns only a candidate artifact.
These names describe implementation work, not existing exported Rust symbols.

Use existing exact stable IDs/digests/generations for identity fields and monotonic
logical deadlines for ordering. Bound observations by the admitted tokenizer/input
profile and log actual truncation. Bound candidates by the legal-set profile,
state by the registered Neuron checkpoint profile, messages by per-port count/byte
limits, and training by job byte/step/time quotas. Each deployment must provide
nonzero maximums before admission; no unconstrained default or implicit unlimited
batch is allowed. Numeric tensors carry dimension, units, normalization and
precision; identity, authority and deletion fields never pass through learned
embeddings or approximate conversion.

Reject typed InvalidDefinition, ScopeMismatch, IncompatibleBundle,
IncompleteCandidates, StaleSource, DeadlineExceeded and CapacityExceeded before
state mutation. BackendUnavailable and UnsupportedEstimator permit only the
registered abstain/slow-path/no-update fallback. CommitUncertain requires
owner reconciliation by exact semantic operation identity; it is not retryable
as a new action. Unknown critical fields and ambiguous parameter tensor inventory
reject. These are target error semantics to map into existing owner error types,
not additions silently accepted by old wire decoders.

### Shared serving, bounded activation and measured scaling

Logical cells share resident inference workers and read-only bases. Group work by
compatible model/tokenizer/adapter/shape/precision while preserving per-request
scope, deadline and exact policy identity. Admission happens before queueing;
queue overflow and expired work produce explicit fallback without hidden retries.
Training uses a separate bounded resource allocation and cannot steal reserved
foreground/safety capacity. Adapter eviction never erases durable state or lineage.

Cache keys include complete question/option order, source frontier, scope, model,
adapter, tokenizer, normalizer and calibration generations. Check current deletion
and revocation before reuse. Shared base weights save residency, not automatically
FLOPs: different question-conditioned sequences still require computation. Never
claim all cells execute for the latency of one forward pass.

For planning, resident weight bytes are B_base + sum(B_resident_organ_delta) +
sum(B_resident_cell_delta); add state, caches, activation peaks and concurrent
optimizer jobs separately. Compare logical-cell counts 8/64/256/1024 while holding
active concurrency and workload fixed, then vary concurrency separately. These
are experiment points, not demonstrated capacity or new runtime limits. Record
p50/p95/p99 end-to-end latency, queue age, rejected work, GPU/RSS peaks, adapter
miss cost, storage growth and crash-recovery time. Existing sparse-tick latency
targets do not include an unmeasured full Laya inference/training invocation.

## 8. Failure detection, fallback and rollback

Failures include model/tokenizer/preprocessor mismatch, invalid checkpoint generation, state explosion/collapse, activation collapse, all-unit activation, threshold saturation, eligibility overflow, modulator provenance failure, replay lineage violation, OOD false acceptance, trust-region breach and attempted current-run weight/topology mutation.

Fallback order is valid temporal candidate → stateless selected head → deterministic calibrated rule → slow-path request. A corrupt or incompatible checkpoint is quarantined; the process may reconstruct from the last valid checkpoint and ordered events. Rollback selects the exact predecessor artifact and topology snapshot and verifies checkpoint compatibility. No partial layer mix is allowed.

## 9. Security, authority, privacy and unlearning

Neural state carries no authority and never stores raw credentials, secret values, unrestricted prompt text or external instructions. Local-model output is advisory. `intuition.policy` cannot bypass a hard veto, and `learning.plasticity` cannot select or install its proposal.

Feature admission is purpose- and principal-scoped. Checkpoint inspection exposes bounded summaries, not raw private content. Unlearning traverses inputs, feature caches, checkpoints, replay eligibility, world-model rows, adapters, proposals, artifacts and backups. A checkpoint depending on deleted content is revoked or rebuilt before reuse.

## 10. Verification, golden vectors and property tests

Required tests cover deterministic top-k ties, lateral inhibition, target activation rate, threshold recovery, eligibility decay, zero modulator, positive/negative modulator, trust-region clipping, state checkpoint/reopen, encoder mismatch, OOD/abstention, replay scheduling, deleted-row exclusion and predecessor rollback.

Ablation families include full mechanism, no inhibition, no homeostasis, no eligibility, no replay, shuffled modulator and frozen temporal state. Lesion tests remove registered units or edges and measure utility, stability, calibration, forgetting and resource change. Property tests enforce bounded state, bounded sparsity, deterministic tie-breaking, zero current-artifact mutation and replay lineage closure.

### Cell-specific executable tests to implement

Cover zero-delta/base equivalence; wrong-base or wrong-shape adapter rejection;
cross-principal state/cache isolation; candidate-order permutation mapping;
complete-set omission and truncation; runtime logits versus recorded behavior
propensity; deferred outcome handling; expired queued work; adapter eviction and
reload; cancellation before/after checkpoint commit; acknowledgement loss; shared
base replacement with old adapters; deletion reaching replay/optimizer/checkpoint
and restore; and no-data/no-update. A frozen observation with two choices and
known value difference supplies a hand-computed policy-gradient direction test.
Model these as tests in existing owning packages, not per-cell global CI gates.
Their definition here is not a test-pass receipt.

## 11. Quantitative acceptance gates

| Gate | Required threshold |
|---|---|
| Temporal recovery parity | max component error `<=2` Q24 units |
| Activation sparsity | within registered target ±`2 percentage points` |
| Dead-unit fraction | `<5%` after warm-up |
| Always-active fraction | `<1%` |
| Threshold saturation | `<0.1%` updates |
| State/eligibility overflow | `0` |
| OOD false acceptance | `<0.5%` |
| Calibration ECE | `<=0.03` |
| Three-factor/oracle cosine | lower 95% bound `>0` on supported slice |
| Parameter proposal | within every trust-region bound |
| Current-run parameter/topology mutation | `0` |
| Full mechanism versus each ablation | preregistered utility/stability benefit or claim withheld |
| Old-task degradation | no worse than `2%` per slice |
| Rollback/reopen | `100%` mandatory fault suite |
| Deleted-row replay | `0` |

Functional biomimicry requires the full ablation and longitudinal evidence set; passing runtime unit tests is insufficient.

## 12. Paper traceability and Hepta extensions

`PAPER-NDU-EU-2025` informs bounded temporal preference/utility semantics, not the local neural update. `PAPER-HOLDER-Q-2026` informs the slow value/operator candidate, not biological plasticity. Sparse competition, lateral inhibition, eligibility, homeostasis, neuromodulation, replay consolidation, lesion/ablation and trust-region next-snapshot updates are Hepta hypotheses requiring direct evidence.

No cited paper is used to claim spiking neurons, synaptic biological identity, consciousness, neuromorphic energy efficiency or safe autonomous evolution.

### Engineering references and limits

Source review: [Laya DecisionModel](https://github.com/NandhaKishorM/laya/blob/c7527708f9f5220c669d8aa385077cd28d04708a/laya/common.py)
and [inference boundary](https://github.com/NandhaKishorM/laya/blob/c7527708f9f5220c669d8aa385077cd28d04708a/laya/agent.py).
The [model card](https://huggingface.co/convaiinnovations/laya) identifies open
weights and task specialization. Runtime admission still needs an exact weight
revision, digest, dependencies and license/SBOM review; a Git code pin is not a
weight pin. No model-card accuracy or latency is a Hepta qualification result.
[LoRA](https://arxiv.org/abs/2106.09685) motivates low-rank parameter sharing;
[S-LoRA](https://arxiv.org/abs/2311.03285) motivates bounded multi-adapter serving.
Neither proves native Laya compatibility or multiscale efficacy. These are
engineering references, not additions to the NDU theorem-evidence claim ladder.

### Delivery through existing packages

The DecisionCell requirements are planned `designExtensions` of existing
`../delivery/WORK_PACKAGES.json` entries. Earlier source-complete package state
never certifies the new extension. Implement in this dependency order: BIO-0
contract integration and NEU-1 real backend profile; NEU-2 scoped state plus
NDU-1 utility/gradient reference; C1 read-only retrieval-organ baseline; bounded
local adaptation and NDU-2 organ credit; ART-1/ART-2 compatible bundle lifecycle;
PLS-2/PLS-3 structural changes; BIO-2 slower shared consolidation. Evaluate through
LRN-2 and LONG-1/2/3 throughout, not only after rollout. INT-2 remains the single
product-composition boundary. Runtime adoption must wait for its existing data,
authority, artifact and lifecycle predecessors even when source coding is parallel.

No new global work-package DAG, per-cell module registry or duplicate training
framework is introduced. Ordinary documentation and owner-authorized source
changes use affected checks; target-host, learning-efficacy and production gates
apply when that boundary is actually exercised.

### Approximation and depth references

[Leshno et al. (1993)](https://doi.org/10.1016/S0893-6080%2805%2980131-5)
supports the conditional continuous nonpolynomial/bias approximation argument;
[Telgarsky (2016)](https://proceedings.mlr.press/v49/telgarsky16.html) proves a
particular depth separation, not monotone improvement on all tasks.
[Grigoryeva and Ortega (2018)](https://arxiv.org/abs/1806.00797) treats bounded-input
fading-memory systems, not arbitrary infinite histories.
[Wagstaff et al. (2019)](https://proceedings.mlr.press/v97/wagstaff19a.html) shows
latent-dimension restrictions for a specific continuous sum-aggregation family;
it is not a universal lower bound for every typed graph. These conditions must
be matched to the declared backend/profile before any theorem attribution.

### Capacity work sequencing

Use the planned meta-network design extensions in existing work packages:
BIO-0 defines the capacity/representation contract; NEU-1 measures the backend;
NEU-2 and TASKFLOW-1 implement observable state/depth; HBO-2 and LRN-1/2 connect
credit and evaluation; C1 exercises matched panels; NDU-2 tests field/compute
control; ART-1/2 carry compatible profiles; PLS-1/2 compare adaptation/structure;
LONG-1/2 retain future and memory tests. Source-complete parent package status
never certifies these new requirements. The first acceptance is a declared narrow
function/history class plus actual owner-path evidence, not universal/meta-RL/scaling
branding. No new global plan, model server, database or per-cell gate is required.

## 13. Implementation sequence and completion rule

### Product consumption before heterogeneous expansion

At the audited `e551400` implementation, Agentd's `collect_neural_signal`
directly calls `sparse_tick`, discards its next checkpoint, and returns a digest.
The staged SequenceReader Cell bridge and the NDU continuation exist, but their
presence does not establish a normal Agentd consumer. The intuition request is
also prepared before the neural stage; changing the envelope digest alone does
not make the computed values affect candidate scores.

First connect one actual ObjectiveStart neural slot through the existing
continuation, ordinary inference owner, Cell journal and readback. Preserve the
original run identities and absolute deadline. A host completion stage must let
the real scoring owner consume the committed cell output and produce its own
bound scoring evidence before intuition authentication. Do not re-run the NDU
prefix, extend the deadline, or substitute test admission fixtures. Keep the
composition in the existing upper host boundary: promoting Agentd's worker-host
development dependency to a normal dependency would introduce a cycle.

The configured Cell path must bind the witnessed checkpoint to the original
canonical input, operation scope and full scoring template. Scoring must use
that committed checkpoint. A candidate change from A to B requires independent
evaluation material for the actual selected B and compiled context; prebuilt A
material cannot be relabelled. An installed post-selection material port must
fail explicitly if its exact use is unavailable, without silently returning to
the legacy prebuilt path. Verifier configuration and current owner freshness
remain outside that port. A concrete default provider, qualified scorer and
final product admission are separate from the existence of this host interface.

Convert the original retained deadline conservatively: capture the monotonic
anchor before the wall sample and round sampled wall time up at the conversion
precision. Sampling delay must never extend the original admission/auth window.
A timed-out caller does not erase a completed durable Cell transition, and an
unknown operation remains subject to its original readback/recovery contract.

Then add a second typed persistent kernel alongside a Sparse compatibility
adapter. Request, full state, output receipt, record validator and owner must all
carry its actual semantics. A separate journal version can retain the V1 reader
and its original `HPTACJ03` meaning; an unconsumed V2 module is not product
integration. The initial pair/ring memory slice must persist the real native
terminal frame, retain unknown calls as pending, and recover without physical
reexecution. Readback values must reach the subsequent scorer. No implicit
pending-state migration or reinterpretation of feature Q24 words is permitted.

### Seven functional lineages and HIA delivery

PERC, MEM, PRED, CTRL, VERIFY, ACT and LEARN are an initial research division of
responsibilities, distinct from biological taxonomies and the eleven-value
`CellRoleV1` enum. Keep lineage, kernel, continuous profile, logical instance and
serving process separate. Communication is a typed cross-lineage function.
Deterministic VERIFY and ACT adapters need not acquire trainable weights.
A functional lineage may compose DecisionCells and fixed services; the
seven-lineage partition does not create seven trainable cell kinds.

The common stem is an execution contract: typed ports, private state, parameter
and code identity, complete transition validation, bounded resources, causal
read provenance and owner-controlled lifecycle. Use four initial computational
families under it: semantic heads, temporal dynamics, persistent memory and
deterministic services. Sharing this contract does not require identical state
layouts or one universal neural update rule. Continuous profiles and additional
instances specialize a family without automatically adding a functional lineage.

Strict locality has a communication cost. In a fixed radius-r synchronous graph,
equal update rules, parameters, schedules/time inputs, coupled random choices,
initial state and all subsequent exogenous inputs throughout an output's
backward dependency cone imply equal output after T rounds. For r>=1, a changed
source at graph distance d needs at least ceil(d/r) rounds to influence that
output; unreachable sources and r=0 remain separate cases. Real asynchronous
execution needs an event dependency graph that includes routing, shared encoder
reads and parameter publication. A static adjacency list cannot certify that
cone when those dependencies change. Measure communication and extra iterations
when comparing cellular and centralized architectures.

The following are implementation targets, not exported HIA instructions. Every
kernel first declares shapes, fixed-point format, rounding, overflow, time units,
state codec and complete input/output mutation rules. Independent reference
semantics check both normal and failing executions. Native execution, owner
integration and task improvement have separate acceptance results.

| Lineage / role mapping | Next implementation slice | Acceptance and causal comparison |
| --- | --- | --- |
| PERC / Representation | Shared encoder ABI, private projection, masks, calibration | Frozen shared representation, private learned head and controlled unfreezing; unseen quality and full encoder cost |
| MEM / MemoryRead | Complete WRITE/HOLD/READ/RESET frame validation; persistent pair/ring; bounded retrieval/replay | Exact values and read provenance, cold recovery, unknown-call retention; no/random/relevant/order-shuffled replay at equal reads |
| PRED / Predictor | Real-time temporal kernel and calibrated multi-horizon head | GRU, diagonal SSM and frozen temporal baselines; irregular time, missing inputs, future error and retention |
| CTRL / Value, Decision, Planner, Router | State-aware belief and memory-risk control through the common owner | Strong stateful control at equal total budget; belief/state/risk interventions and tail cost |
| VERIFY / Evaluator | Independent transition/evidence checks connected to admission | Reject bad state and accept legal boundaries; diagnostics versus blocking, including false-positive cost |
| ACT / ActionProposal | Typed intent through the existing effect owner and observed outcome | Retry, pending, unknown, restart; correct versus shuffled action/outcome attribution |
| LEARN / Plasticity | Bounded eligibility and group-specific credit; compatible next-generation adoption | Small-system exact-gradient reference; scalar/vector/shuffled credit; retention and full search/feedback cost |

Differentiate profiles within these boundaries: state/eligibility time scales,
sparsity, private head rank, replay ratio, routing fan-out and update cadence.
State-layout or port changes require a new ABI and migration. Split, maintain,
merge and retire are all candidates. Select by marginal task benefit after
training, inference, communication, evaluation, migration, failed candidates and
recovery costs. Count cells, trainable parameters, state bytes and processes
separately; seven responsibilities do not establish an optimal population size.

### Mechanism experiments and recursive improvement

Vectorized dendritic teaching motivates routed local credit; one broadcast NDU
scalar does not by itself determine every parameter direction. GLE is an online
approximation to temporal backpropagation, to compare with truncated BPTT at equal
state and total compute. The E/I model's analytic feedback and separately learned
offline feedback are distinct arms; charge the latter's controller, noise,
filters, optimizer and normalization. Replay, unit refresh and critical-dynamics
regulation each receive a separate intervention and retained negative outcomes.

Online trace implementations need their own error and resource contract.
Under frozen within-sequence parameters and parameter-independent inputs,
compare exact eligibility `E_next=J*E+B` with the declared approximation
`Ehat_next=D*Ehat+B` on the same forward trajectory. The omitted term is
`(J-D)*Ehat`, not zero merely because the forward dynamics are stable. Keep
parameter-shaped, block-sparse and input/output-factorized trace costs separate.
Check small-system gradients independently before measuring training gains;
sequence-wide activation savings do not imply low total parameter memory.
Parameter-version changes, feedback error and integer-kernel derivative
semantics require explicit handling rather than inheriting the frozen-parameter
claim. BrainTrace's current D-RTRL and pp-prop documentation provide useful
implementation comparisons, not a universal replacement for BPTT.

Finite parameter edits require replay under the actual rounded/clipped candidate
from the same initial state and fixed exogenous context. A declared trace is a
proposal signal; it is not automatically the ordinary derivative of an integer
program. Bind all evaluations to the context, parameter version and actual
candidate. Strict comparison of the replayed integer loss can ensure same-task
non-increase even when the proposal is inaccurate. It cannot ensure discovery
of every improving discrete neighbor, generalization or a training speedup.
The retained Q24 example has zero full trace but an improving one-LSB neighbor;
keep that failure when changing candidate or exploration rules. Predetermine
budgets and selection order, retain unsuccessful candidates and count actual
native calls. Pure deterministic replay caching must key the complete context,
version, actual parameters and kernel identity; a cache hit is not a new native
execution or an independent observation.

For memory control, a better predictive log loss does not ensure a better
action loss. The same-training and scale-mixture development results retain
this distinction. A finite future-value reference must merge hidden paths that
share the same visible future observation before choosing a future action.
Otherwise it gives the controller information that will not actually be
available. Complete finite belief and the existing moment representation need
separate sufficiency/approximation analysis. Freeze horizon, future payload
model, branch budget, tie rule and total compute before opening new development
streams; record observed-state persistence and the full policy cost.

The finite passive reference admits seven unnormalized moments per hidden tag
only under its declared external kernel K(next_tag,event,payload,observation|tag),
synchronized first/latest validity, separable quadratic/validity loss and
action-independent environment. Linear HOLD/WRITE/RESET moment transport must
commute with visible-branch aggregation before Bellman minimization. Validate
integer-payload moment feasibility, not just a continuous variance inequality.
Preserve tag-memory association: seven global moments are insufficient in
general. Memory-dependent observations, cross-slot loss or an omitted correlated
nuisance state require a new closure or approximation argument. Per-tag moment
closure does not remove the future policy tree, Fraction temporary storage or
the need to qualify a separately quantized HIA implementation.

Compare four differentiation arms: one computational body serving seven typed
ports; fixed seven lineages; continuous profiles; profiles with split/merge.
Keep deterministic checks, effect ownership, parameter/state limits, bandwidth
and external-call budgets in every arm. The one-body control needs a separate
experimental adapter where the production schema requires seven instances.

To test recursive improvement, clone the same target `M_b` for each future task
batch. Give evolved improver `I_g`, frozen initial improver `I_0`, and a strong
archive/external baseline the same data, tools and total budget `B`. Define
`G(I,M_b,B)` as independently evaluated offspring quality minus common-parent
quality. Add a standard retraining control with the initial architecture and
update rule fixed, using the same cumulative development data and meta-compute.
The paired contrast `D_(g,b)=G(I_g,M_b,B)-G(I_0,M_b,B)` measures improvement
of the improver. Rising scores of successive targets alone cannot identify it.

Separate training, calibration, selection and future evaluation. Any score fed
back to a candidate becomes selection information. Confirmation uses new tasks,
paired task-batch sampling units, and a frozen effect-threshold, multiplicity and
stopping plan. Pilot variance estimation is not confirmation. Charge failures,
rejected proposals, evaluation, feedback fitting, migration and rollback. Report
retention, adaptation time, failure rate and fixed-cost quality with the paired
contrast. Separate deployment-time improvement cost from total meta-development
cost. Multiple targets within one improver lineage are clustered observations;
general claims about the recursive development process require independent
complete meta-runs. An unevaluated future split remains unevaluated.

Primary references: [vectorized teaching](https://doi.org/10.1038/s41586-026-10190-7),
[GLE](https://doi.org/10.1038/s41467-025-66666-z),
[E/I local errors](https://doi.org/10.1038/s41467-026-79423-7),
[hippocampal replay](https://doi.org/10.1038/s41593-026-02291-3),
[plasticity loss](https://doi.org/10.1038/s41586-024-07711-7),
[critical dynamics](https://doi.org/10.1038/s41467-026-79645-9),
[BrainTrace](https://doi.org/10.1038/s41467-026-68453-w),
[D-RTRL implementation](https://brainx.chaobrain.com/braintrace/tutorials/drtrl.html),
[pp-prop implementation](https://brainx.chaobrain.com/braintrace/tutorials/pp_prop.html),
[behavioral-timescale credit](https://doi.org/10.1038/s41467-026-79000-y),
[astrocytic modulation](https://doi.org/10.1038/s41586-025-10068-0),
[cellular bricks](https://doi.org/10.1038/s41467-026-75166-7),
[reasoning NCA preprint](https://arxiv.org/abs/2609.36126), and
[DGM](https://openreview.net/forum?id=pUpzQZTvGY). None establishes Hepta-specific
efficacy or a universal advantage over other agent architectures.

Implementation order is exact local-model manifest → deterministic temporal cell and checkpoint → sparse competition/inhibition → calibration and OOD → eligibility/homeostasis → independent modulator → bounded proposal artifact → replay consolidation → prediction-error world model → ablation/lesion qualification → future-time retention → optional topology proposal and canary.

Documentation closure means the mechanism, state, tests and thresholds are specified and machine-gated. Source implementation, `N1` real consumer evidence, `N2` temporal recovery and `N3` functional-biomimicry evidence remain separate. This file does not by itself advance `N0_METAPHORICAL`.

### Seven-family implementation checkpoint, 2026-12-27

The fixed-main inventory, source audit, primary research review and retained
experiments are in
[`research/cell_system_review_20261227/README.md`](../../research/cell_system_review_20261227/README.md).
The inventory baseline is `0de78184cdf6892155b0ca6e9b15789409c3c99c`;
subsequent implementation and evidence commits are identified in that report.
Its [`BLOCKERS.json`](../../research/cell_system_review_20261227/BLOCKERS.json)
records closure scope separately from the remaining system goals. This
checkpoint uses the work packages above and adds no new owner, scheduler,
publication authority or per-cell acceptance mechanism.

Keep **PERC, MEM, PRED, CTRL, VERIFY, ACT and LEARN** as the initial functional
families. They map to the existing eleven `CellRoleV1` descriptions as follows.
Communication is a cross-family contract. A family, an executable kernel,
a parameter block, a running instance and an OS process are different objects.
The V1 executable cell definition still has a fixed `SparseConfig`; descriptive
role metadata alone does not select a different kernel on that execution path.

| Family | Existing role descriptions | Next implementation through existing owners | Functional comparison |
| --- | --- | --- | --- |
| PERC | Representation | Bind the actual encoder and adapter versions to typed features, missingness and event/availability times; retain shared immutable base parameters and bounded private state. | Same-budget shared versus separate representations on downstream noise, missing-modality and transfer tasks. |
| MEM | MemoryRead | Connect consumed memory versions, source lineage, delayed outcomes and replay snapshots; preserve exact retrieval beside compressed or learned readouts. | Exact-key and frozen-reader baselines; delayed recall, corrections, retention and total replay cost. |
| PRED | Predictor | Bind a versioned temporal kernel to its checkpoint and event/reset semantics; compare affine/residual, GRU/SSM and HCSN implementations behind the same ports. | Calibrated action-conditional predictions and resulting action loss, with event-time and reset-gradient checks for the selected dynamics. |
| CTRL | Value, Decision, Planner, Router | Keep value, action policy, planning and route outputs typed separately; connect utility credit and real resource/deadline limits. | Fixed policy, conditional policy and planning at matched total cost, including communication and waiting. |
| VERIFY | Evaluator | Retain a trainable critic separately from independent terminal observation, evaluation data, costs and adoption decisions. | False acceptance/rejection, future-task regressions and the originally declared joint delivery event. |
| ACT | ActionProposal | Carry the admitted candidate through existing dispatch, FinalUse, durable intent, readback and reconciliation; return the observed external outcome. | Actual task completion, duplicate/partial effects, timeout and cold recovery. |
| LEARN | Plasticity | Connect authentic outcomes to versioned credit, immutable candidates, independent evaluation, selected bundles and cold next-use; start with MEM/PRED parameter blocks. | Frozen parent, no update, fixed update and reset controls; future learning efficiency and old-task retention. |

The stem is the common DecisionCell lifecycle plus parameter/state/message
contracts. Preserve the existing semantic and temporal templates as baselines.
HCSN is a temporal-kernel candidate whose value must be measured against other
kernels; this checkpoint does not designate one architecture as the universal
best foundation model. Role splitting or merging must preserve public organ
ports and show benefit after parameter, communication, evaluation and recovery
costs. The initial seven families do not imply an optimal number of instances.

The native sequence remains: exact scalar arithmetic and rounding semantics;
bounded batch/buffer ABI; existing worker and owner integration; checkpoint and
parameter publication; then the required floating-point, special-function and
derivative kernels. Current retained NDU studies execute the Q32 parameter
delta in a real HIA-produced image while forward, credit and evaluation remain
host computations. They do not establish full HIA training or a production
learning consumer. A new HIA binding must preserve the admitted model, input,
state, budget and rounding identities and reject an incompatible profile.

T4 and T5 expose update-scale and tied-parameter-capacity confounds. T6, frozen
before execution at `9f1ae4287ce04762858634d5551618aa94c6cfb4`, demonstrates
strictly improving accepted transitions on all three disclosed old cycling
regressions. The independent directed-rounding review checks the exact
saved-coefficient objective and retains every rejection and cost. All 24 fresh
family comparisons tie and one assessment family worsens. Accordingly,
training monotonicity is a local acceptance property; it does not establish
new-task superiority, an exact stationary point, generalization monotonicity
or improvement of the learning mechanism itself.

For an RSI claim, compare parent model and improver versions in a fixed-budget
2-by-2 exchange on future task families. Include frozen, reset, fixed-rule and
same-budget search controls, and account for every rejected candidate and
evaluation. Parameter adaptation, topology changes or selection among fixed
rules do not by themselves show that a successor improves the efficiency of
future improvement. Existing objective, authority and external evaluation
contracts remain fixed throughout that comparison.
