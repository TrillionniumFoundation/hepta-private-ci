# HCSN foundation stem: current Cell/Neuron requirements

Audit date: 2026-12-27, America/New_York. Source snapshot:
`hepta-private-ci@beab161a409ec0c621d016065c632a7af905cae3`.

Latest-branch supplement: the unmerged RSI stem at
`143a05e75e0c2bc3bb2b7d23196316dff5968eb0` already implements three full-size
event stems, complete shared latent and typed research runtimes. The absence of
these files on the pinned default branch is not repository-wide absence. See
[BRANCH_FOLLOWUP.md](BRANCH_FOLLOWUP.md) for corrected architecture priority,
actual artifact identities, quality controls and remaining integration gaps.

This review directly read the current execution types, shared encoder and Stem
binding, Agentd composition, plasticity façade, PFT publication types, normative
learning specifications and latest engineering update. Historical experiments
below are identified as repository reports; this review did not rerun Rust tests
or remote experiments. A whole-repository path census is a separate task from
this interface review.

## Architectural decision

The proposed implementation is a shared HCSN temporal stem, independently
editable organ/cell heads, and isolated persistent Cell state. It plugs into the
existing backend-neutral DecisionCell lifecycle. The stem need not be an
autoregressive language model or BERT. Model architecture, logical Cell,
operating-system process, data owner and NDU subject remain distinct identities.

The current development plan already selects shared base + organ adapter + Cell
adapter/head, sparse activation, bounded state, and separate update cadences.
Its initial Laya candidate is explicitly replaceable. Existing Agentd, worker,
OrganHost, TaskFlow, learning-artifact, Memory and NDU owners remain the execution
and recovery infrastructure. The HCSN model supplies numerical representations
and proposals to these interfaces.

Sources: [development plan](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/docs/DEVELOPMENT.md),
[functional biomimicry specification](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/docs/learning/NEURAL_BIOMIMICRY_SPEC.md).

## Seven families and eleven runtime roles

The source enum has eleven roles. Seven research families map to them as below.
Communication is a cross-cutting contract. Seven families do not mean seven
complete language models, and a role label does not establish a learned skill.

| Family | Current role | Required stem output | Directly constructible prior | Capability requiring task evidence |
|---|---|---|---|---|
| PERC | Representation | Source-bound, timestamped features with explicit missingness | Known feature transformations, normalization and time/type encoding | General semantic representation and multimodal transfer |
| MEM | MemoryRead | Short-term state, summary and durable-memory query conditions | Explicit key/value facts, structured associations and revocable memory fields | Semantic retrieval, paraphrase transfer and long-term selective retention |
| PRED | Predictor | Forecast state/distribution and uncertainty | Known dynamics, analytic filters and boundary responses | Unseen environments, multistep forecasting and calibration |
| CTRL | Value, Decision, Planner, Router | NDU-conditioned value, ranking, routing and stopping | Declared costs and solutions of specified finite control problems | New-task net utility, deep credit and efficient resource allocation |
| VERIFY | Evaluator | Candidate score, residual and abstention signal | Numerical residual calculations and declared constraint mappings | Generalized evaluation; independent evaluation ownership stays external |
| ACT | ActionProposal | Typed candidate proposals under a complete legal set | Specified skill/action fields | Real task completion and observed external outcomes |
| LEARN | Plasticity | Editable subspaces, update proposals and retention conditions | Parameter layouts, analytic updates and rollback algebra | Cross-generation improvement and old-task preservation |
| Cross-cutting | Communication | Bounded typed messages, termination and scope | Message layouts and deterministic transforms | Useful circuits at measured communication cost |

Source: [CellRoleV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-types/src/cell_role.rs).
The latest [seven-family review](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/research/cell_system_review_20261227/review/SEVEN_CELLS.md)
separates main from historical research branches. Its branch test counts are not
new test executions in this audit.

## Concrete execution and data requirements

| Boundary | Current source fact | Requirement for the new stem |
|---|---|---|
| Executable definition | CellDefinitionV1 contains SparseConfig and no role field | Add a versioned role/kernel/weights/state binding; preserve V1 replay meanings |
| Input | MAX_INPUT_FEATURES = 512; fixed Q24 numerical interface | An internal wider latent needs an explicit, identity-bound projection into V1, or a separately versioned interface |
| Output representation | Drive and prediction are equal-width channels, each 1..256 values in [-8,8] Q24 | Preserve dimensions, scale, overflow and rounding semantics |
| Owner state | Scope, definition, frontier, writer epoch, revision and checkpoint are bound | Keep parameters separate from state; validate migration/reset on a new generation |
| Shared encoder | encode_for_cells performs one real driver encode and shares Arc<[i64]> | Reuse only matching input/encoder/generation; different questions cannot silently reuse embeddings |
| Shared feature view | SharedStemQ24BufferV1 and borrowed request views exist | Reuse this seam; legacy owned materialization still copies |
| Encoder identity | Tokenizer, preprocessing, projection, width and generation are bound together | Weight identity alone is insufficient |
| Runtime observation | Model, weights, preprocessing, quantization, backend, runtime, device, latency and resident bytes are recorded | Report actual observations for the new artifact and forward |
| Decision semantics | Action, abstain and slow path are explicit candidates | Separate forecast distributions, deployed policy, confidence and OOD |
| Physical topology | Cell is a logical unit, not necessarily a process/model replica | Share immutable stem; isolate bounded Cell state and local heads |

Direct source reads:

- [Cell types](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-neuron/src/cell_types.rs).
- [Runtime types](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-neuron/src/runtime_types.rs).
- [Shared encoder](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-neuron/src/shared_encoder.rs).
- [Current Stem binding and borrowed buffer](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-infer-core/src/stem_feature_binding.rs).
- [Execution lifecycle contract](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/docs/learning/CELL_EXECUTION_IMPLEMENTATION.md).

The older [E0-E4 selection document](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/docs/learning/SHARED_ENCODER_STEM_CELL_EXPERIMENT.md)
predates the current borrowed view. The current statement is that an in-process
borrowed seam exists, while an end-to-end zero-copy performance result has not
been established by these source reads.

## Product integration still required

### Canonical invocation provider

Current Agentd main installs the optional intelligence product runner. Canonical
execution checks both runner and invocation provider; partial composition returns
`canonical_composition_required`. The source search and current main read did not
find a production provider installation. New stem output must be supplied through
the real source/model/Memory/NDU/learning owners at this boundary.

Sources: [main](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-agentd/src/main.rs),
[state composition](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-agentd/src/state.rs),
[ingress](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-agentd/src/intelligence_ingress.rs).

### Real task outcome to ordinary learning

AgentdLearningPlasticityProducerV1 is a real non-test façade and forwards to a
long-lived runtime owner. The production entrypoint is not equivalent to a full
task producer: current searches found submit_parameter_plasticity_v1 calls in
lifecycle tests, not an ordinary request's complete outcome-to-next-use path.

The newest engineering update reports that Parameters/Model and Policy differ in
payload kind, support and lineage; the native Observer wire lacks real
CreditAllocator input. Its v5 candidate consists of seven files, +443/-35 and
eight new regression sources, with no new Rust execution or production adoption
claimed there. The recorded CI run remained queued in that source snapshot.

Sources: [producer](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-agentd/src/plasticity_learning_producer.rs),
[latest admission progress](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/research/cell_system_review_20261227/validation/ADMISSION_PROGRESS.zh-CN.md).

One meaningful integration gate is a same-task trace of real input, model forward,
typed Cell output, independently observed outcome, credit, immutable edited
candidate, evaluation, actual acceptance/rejection and cold-next-use. Model
generation and interface fixtures alone do not establish that chain.

## Existing PFT V1 prevents full 0.5B and 1B F32 publication

The current `pft_parameter_shards.rs` requires 2..16 logical owners, exactly one
shard per owner, a maximum 64 MiB per shard, and F32LE or F64LE encoding. Its
manifest compares total real parameter count to the admitted binding.

For the actual direct event models (100,824,092 / 503,687,196 / 996,692,508
parameters), the payload lower bounds are:

| Encoding | Maximum complete V1 scalar count | 0.1B | 0.5B | 1B |
|---|---:|---|---|---|
| F32 | 268,435,456 | Fits if distributed over at least seven shards | Does not fit | Does not fit |
| F64 | 134,217,728 | Fits if distributed over at least thirteen shards | Does not fit | Does not fit |

Full actual 0.5B/1B F32 needs at least 31/60 physical 64 MiB payload chunks.
These aggregate payload lower bounds exclude format headers and tensor-boundary
packing; the research artifacts use their separately recorded chunk counts.
F16/BF16 is
not a current V1 encoding. These bounds are calculated from source constants and
byte widths, not a measured model performance result.

Sources: [PFT parameter shards](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-learning-artifacts/src/pft_parameter_shards.rs),
[PFT boundary candidate binding](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-learning-artifacts/src/pft_boundary_candidate.rs).

### Versioned chunk schema requirements

A research V2 should separate logical owners from physical tensor chunks. It
must not reinterpret existing V1 persistent records or merely enlarge constants
and assume a compatible publication contract.

1. Bind ordered tensor names, positive shapes, dtype, role and logical owner.
2. Assign each chunk one tensor, a contiguous scalar offset and an exact scalar
   count. Require complete, nonoverlapping coverage from zero to tensor numel.
3. Cap the entire physical chunk file, including its format header, at 64 MiB.
4. Retain each chunk byte length and SHA256 and reject missing, duplicate,
   unexpected, symbolic-link, traversal and noncanonical chunk paths.
5. Validate actual file dtype/shape and payload length; reject object/pickle
   arrays, nonfinite values, unexpected trailing bytes and mismatched counts.
6. Report stored parameter scalars, buffer scalars, materialized scalars and
   nonzero scalars separately. Active-per-forward counts depend on an observed
   workload. Learning/knowledge claims need their own provenance and evaluation.
7. Exclude padding and unused capacity from parameter counts. Repeated/tied
   weights count once as independent parameters; materialized duplicates require
   a separate physical-storage count. A schema can verify numerical storage but
   cannot infer that every declared parameter affects the forward graph.
8. Stream chunks from a bounded generator and stream/mmap reads. Large arrays
   stay out of Git; small manifests and execution evidence remain reviewable.
9. Preserve base/generation/layout/source identities and immutable edit lineage.
   Parent artifacts remain available for exact restoration and comparison.
10. Treat this standalone research serialization separately from integration into
    the native PFT owner. Actual owner publication needs an explicitly reviewed
    V2 decoder/admission implementation and real runtime receipts.

The existing boundary candidate already binds graph, variable/residual metric,
layout, batch measure, base, dataset, boundary, runtime, generation and budgets.
It requires solver completion and independently retained linear and actual
forward checks. A direct-assignment method can reuse explicit layout and forward
verification without claiming an unexecuted solver or a uniquely identified
parameter field.

## Direct weight assignment: useful scope and measurements

Known time constants, reset responses, analytic fields, typed features, explicit
facts and finite control rules can be constructed directly. Closed-form updates
can solve declared interpolation/retention constraints on frozen features. A
large free-parameter count does not identify which values encode arbitrary
semantic knowledge; rank deficiency and unreachable targets must remain visible.

For this prototype, separate the constructed temporal kernel from the knowledge
assignment, and give every edited knowledge target a source and a real forward
test. Check retained keys and complete nonlinear trajectories, not only the
local linear equation. Finite anchor preservation does not establish retention
of every old task. Internal latent width must retain the distinctions needed by
downstream tasks; more heads cannot recover information discarded by an encoder.

The first target should be a MEM/PRED vertical task with actual feedback and
exact-memory, frozen-head, simple forecast and HCSN comparators. Use the same
visible data, allowed actions and total cost. Later tests should cover unseen
compositions, recurring old tasks, calibration, delayed feedback and role transfer.

HIA should implement the same parameter/state semantics in bounded kernels,
starting with state updates, Q24/Q32 heads, array bindings and patch application.
Report the actual compiler/image/input/output path. A historical HIA scalar
experiment is not evidence of a full HCSN foundation forward on HIA.

Required result columns include exact model scalars and files, physically stored
bytes, actual forward coverage, active work per event, edit targets, retained-task
drift, held-out task quality, unknown-input behavior, CPU/GPU test cost, restoration
and Cell ABI compatibility. Construction, direct editing, evaluation, production
integration and foundation-level generalization are separate completion states.

## Independent review of the proposed large materialized fields

The implemented fields use seven role tensors, four input coordinates and fourteen
output channels. The scale labels describe the following exact lattice sizes
before 1,372 head coefficients, two physical-profile coefficients and nine
explicit rectifier coefficients are added:

| Label | Grid | Lattice vertices per family | Stored field scalars across seven families |
|---|---|---:|---:|
| 0.1B | 32 x 32 x 32 x 31 | 1,015,808 | 99,549,184 |
| 0.5B | 48 x 48 x 48 x 46 | 5,087,232 | 498,548,736 |
| 1B | 57 x 57 x 57 x 55 | 10,185,615 | 998,190,270 |

These counts are exact products, not claimed learned knowledge quantities. The
final interpolation uses local cubic stencils in signal and target, with linear
interpolation in uncertainty and physical budget. The budget nodes are the square
of a uniform grid. Up to 4 x 4 x 2 x 2 = 64 vertices supply 896 field coefficients
per query; zero-weight vertices are skipped. Nine explicitly assigned ReLU
coefficients supply the absolute-innovation crease outside the smooth table.
Including the selected 14 x 14 head, two profile values and nine crease values,
the declared upper bound is 1,103 coefficients per single-family event. Adjacent
physical chunks may split a channel row, so the storage reader must transparently
span chunks for a fourteen-value corner.

Every lattice coefficient is reachable at its corresponding vertex and output
channel at the field interface. This is a structural reachability argument; it
does not claim that a finite benchmark consumed every coefficient or that every
coefficient independently influences the final action under every state. The
default identity head makes all fourteen field channels observable, while only
drive and boundary-logit channels directly drive the current temporal transition.
The other channels require their own typed consumers and evaluations.

### What scaling means for this initialization

Analytic initialization uses a compact rule program. Increasing the lattice size
refines its numerical approximation. It does not add facts, language knowledge,
new observation modalities or independent task supervision. After construction,
separately editable table entries permit a much richer local tensor-product
polynomial
function class than the initializer; initialization degrees of freedom and future
editable parameter-space dimension are different quantities. Both should be
reported without treating either as measured semantic capability.

The compact analytic evaluator must be an explicit comparison arm. It could be
both faster and more accurate than the large table before editing. If so, the
large artifact remains useful as independently editable local capacity, but
memory expansion has not demonstrated a foundation-model scaling advantage.

Four coordinates—signal, target, uncertainty and budget—give the prototype a
bounded structured input space. The same wrapper can serve seven role labels,
but these four numbers alone cannot supply the full text, image, audio, memory,
tool-history or NDU state required by production Cells. Learned or constructed
frontends, additional state/ports and task-level composition remain explicit
next components. A name such as belief_score describes a designed score, not
an empirically calibrated posterior. A local quadratic running utility is not
the complete recursive global NDU.

### Evaluation interpretations

1. Compare table output to the compact analytic rule to measure discretization
   and serialization error. When the reference calls the same rule function as
   the compiler, this is internal consistency, not independent model quality.
2. Independently test physical HCSN residuals, admissible boundaries and state
   continuation against the existing scalar implementation. Equality of numeric
   implementations does not establish a better policy.
3. Exercise a genuinely edited field/head through the full next-state and output
   path. Measure local target success, retained anchors, whole retained
   trajectories, outside-support behavior and restoration from immutable parent.
4. Hold fixed task information and total budgets in comparisons. A fine lattice
   should not receive a larger target or retained sample set than another arm.
5. Test new structured tasks with outcomes not defined solely as agreement with
   the initializer. Only these can measure the usefulness of encoded rules.

The parameter-field connection is concrete when the implementation binds the
coordinate chart, field values, interpolation, editable subspace and boundary
constraints. It is not automatically the repository's full coupled PFT/FBSDE
solver. Reusing the physical HCSN operator and existing publication contracts
should be reported separately from new mathematical analogies.
