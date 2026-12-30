# Cell RSI: mechanism, HIA and falsifiable development plan

Baseline: `2b59076f64d65e5068fddbbae5590b07c517368f`. Research date: 2026-12-29, America/New_York.

Role declarations, valid checkpoints, numerical updates, task learning and recursive improvement establish different facts. This plan defines the remaining behavioral experiments; completed repairs and actual executions are recorded separately.

## 1. Common stem and differentiation

Keep one versioned Cell contract, seven default functional families and eleven roles. The families are Perception, Memory, Prediction, Control, Action, Verification and Learning. Control includes Decision, Value, Planner and Router. Communication can bind to every family, giving seventeen permitted family-role bindings. Seven is an engineering starting point, not a biological minimum or seven already distinct learned mechanisms.

The common contract must expose execution state, a bounded transition interface, learnable state and eligible parameters, local eligibility/teaching state, typed observation/teaching/modulation/structure ports, source/profile/schema/generation identity, actual resource costs, and explicit snapshot/restore/edit/split/merge preconditions. A cell's private evaluation state must not become authoritative over the independent evaluator or objective.

Share immutable base parameters where appropriate; keep adapters, dynamic state and statistics individually owned. Evaluate HCSN as a candidate dynamics core alongside Temporal/Sparse control baselines and appropriate conventional learned baselines. Preserve exact memory alongside learned representations. Analytic construction of large weights does not establish language, planning or tool competence. Promotion requires same-information, same-total-cost comparisons on intended tasks.

Differentiate when persistent conflict or capacity deficit is measured: an edit cannot retain protected functions, the recurrent state lacks necessary information, or a local budget is exceeded. A new instance must repay its execution, communication and maintenance cost. Exploration, replay, consolidation and repair should initially be lifecycle states rather than automatically new families.

## 2. Seven-family development matrix

The proposed first operator for every family is specified in [HIA_CELL_OPERATORS.md](HIA_CELL_OPERATORS.md): input/state/output, existing or unresolved writer ownership, fixed pilot types/shapes/budgets, refusal/replay semantics and the first task acceptance. These are development contracts, not implemented HIA instructions or installed capabilities.

| Family / roles | Mechanism | HIA unit and persistent state | Acceptance experiment |
| --- | --- | --- | --- |
| Perception / Representation | Modality-specific encoders/statistics; separate feature and teaching inputs | Shape-tagged observations, local adapters, uncertainty, protected keys | Missing/noisy modalities; new-modality adaptation and old-modality retention; semantic mismatch despite type validity |
| Memory / MemoryRead | Exact episodes, learned compression and distributed replay | Versioned episodes, compressed state, replay priorities and local buffers | Retrieval plus unseen skill compositions; equal-memory central/local/mixed replay |
| Prediction / Predictor | Action-conditioned dynamics and calibrated multi-step uncertainty | Transition state, residual statistics, duration semantics and rollout budget | Unseen actions/shifts; error versus horizon; equal-cost MLP/recurrent/linear/copy controls |
| Control / Value, Decision, Planner, Router | NDU decomposition, localized credit, compositional search and sparse routing | Objective version, eligibility references, vector credit, candidate graph and metered queues | Scalar versus localized/shuffled vector; delayed reward; congestion; unseen compositions |
| Action / ActionProposal | Parameterized skills, preconditions, actual outcomes and procedural replay | Skill schemas, execution identity and measured outcome | Tool success while objective remains incomplete; duplicate/delayed failures; retained skills after edits |
| Verification / Evaluator | Independent behavior evaluation and retention checks | Immutable evaluation profile, evidence references, candidate-parent differences | Wrong outputs, evaluator leakage, false self-reports; candidate cannot redefine test answers |
| Learning / Plasticity | Local projected/recursive updates, persistent normalization, structural proposals | Editing subspace/statistics, admissibility result and lineage | Long edit sequences, retention, exact refusal of infeasible edits, frozen versus adaptive improver |

Learning coordinates update rules and meta-learning; it does not own every family's plastic state. Perception owns modality statistics, Prediction owns residuals, Action owns skill replay and Control owns eligibility state. Communication is a typed protocol across families.

## 3. Execution spine and missing vertical slice

Preserve canonical module boundaries, authoritative writers, the Codex App Server execution spine and Agentd host. Extend explicit cell seams rather than adding a parallel all-powerful supervisor. Demonstrate the following ordinary request path:

1. An objective selects an installed cell profile and real request.
2. The typed Worker commits its original result and actual cost.
3. An independent observer assigns task outcome and local credit.
4. A learner proposes a candidate under unchanged objective/evaluation authority.
5. The candidate passes retention, behavior and cost comparisons.
6. The existing version owner publishes a successor snapshot.
7. A later ordinary request actually consumes the successor.
8. A new process restores the committed state after an injected failure.

The typed Worker repair addresses step 2 for existing kernels. It does not install a default Agentd cell provider, implement an HCSN durable kernel, or prove the full learner loop. Current Temporal V2 split/genesis support also does not establish a general role-bound mixed/HCSN routing cutover.

Migration must preserve concrete checkpoints. Never reconstruct Temporal V2 Q61 state from its Q24 readout. Float HCSN state needs a separate versioned encoding, finite-value policy and numerical equivalence definition. Different numerical profiles must not inherit qualification merely because tensor layouts match.

## 4. A bounded local editing result

For linear readout W, new input x, target y and protected key matrix K, let P = I - K K^dagger, r = y - W x and z = P x. For eta > 0, consider

    minimize_Delta  0.5 ||Delta||_F^2 + eta/2 ||(W+Delta)x-y||_2^2
    subject to      Delta K = 0.

The unique minimizer is

    Delta = eta r z^T / (1 + eta ||z||_2^2).

Feasible updates act only on the orthogonal complement of span(K). Components orthogonal to z increase the strictly convex regularizer without improving the residual. Solving the remaining quadratic gives the expression. Thus Delta K = 0 and the new residual is `r / (1 + eta ||z||_2^2)`. If z is zero and r is nonzero, the target cannot be reached while retaining protected linear outputs: return an infeasible editing result, not learning success.

This standard constrained linear result does not cover unseen protected examples, nonlinear downstream behavior or HCSN positivity/reset constraints. Those require additional constraints and independent tests. Repeated editing needs persistent local statistics and a numerical rank policy. The finite experiment checks this formula and conflict boundary only; repository repairs separately address readout diagnostics/overflow and DirectProgram source identity.

## 5. Conditional circuit stability

The existing asynchronous checker applies when every allowed graph mode has a justified nonnegative error-gain matrix M, common positive weights w and `M w <= q w` for `0 <= q < 1`. With normalized disturbance at most epsilon, delay at most D and every coordinate updated in each B-step window, the weighted error is bounded by

    epsilon/(1-q) + q^floor(t/(B+D)) * initial_excess.

The checker verifies declared gains and supplied finite traces. Declared matrices are not measured neural Jacobians; stable numerical error is not task quality. Structural changes must preserve a common bound or enter a separately justified profile. A split changes dimension and additionally needs a norm-preserving state map and post-split bound. Small examples do not prove unconditional open-ended stability.

### Fixed-HX binary readiness and normalized lowpass memory

The subsequent main snapshot `14f3088db850d9e957c0adb6a6f9bb6471dfc3f4` already supplies a general finite-bank lowpass/raw comparison gate and a separate finite-bank regeneration argument. The earlier `07111f` missing-document finding is historical. Our [narrow adapter and proof](../hcsn_continuation_20261229_r2/JOINT_LOWPASS_COMMON_NORM_ZH.md) uses the actual fixed HX bound `L = (2189/1600)|W|`, recovery `rho = 1/2` and admitted column sum `s = 2/5`. It applies to binary readiness and `q'_jk = lambda_k (R_j-q_jk)`, with per-cell nonnegative mixing rows summing exactly to one. It does not replace the upstream theory or apply this normalized-memory proof to raw theta convolution.

For fixed rates and mixing, set `c = min(1/20, min(lambda)/20)`, `b_jk = alpha_jk s/(lambda_k-c)`, `g_j = rho-c-sum_k lambda_k b_jk`, and `v_jk = b_jk + g_j/(2 m lambda_k)`. Here `g_j >= 11/380`, so all weights stay strictly positive even when mixing coefficients or HX columns vanish. With readiness weights one, the resulting weighted L1 norm satisfies the joint comparison inequalities and a decay bound with rate c. Its weights do not depend on W; the same bound therefore covers simultaneous exogenous switching among admitted W values at fixed rates/mixing. Different trajectory-dependent learning updates, changed mixing/rates, state dimension changes and numerical process implementations require separate bounds.

Slow memory forces a small full-state c; no readiness-only `1/10` claim transfers to that state. The exact-rational adapter validates supported real inputs without lossy binary64 conversion and rejects invalid or unbounded shapes before conversion. Corrected v2 passed the same 15 test methods locally and independently on Colab CPU, with no failures, errors or skips and unchanged frozen source identities, including three independently discovered v1 conversion failures, slow-memory counterexamples, comparison semigroup and generator checks, and one shared-positive-bank cross-check against the pinned upstream gate. The preserved v1 nine-test pass is not final acceptance. These checks establish this conditional mathematical boundary; production wiring, stochastic-process numerical error, task retention and recursive improvement remain separate work.

## 6. HIA work packages

The live default backend observed here targets Linux x86_64 and exposes integer/bool and explicit byte-buffer interfaces. It reports no independent native refinement for borrowed byte snapshots, and its opcode manifest does not provide a float/tensor HCSN path. Other source profiles/targets must be qualified separately from the installed default.

| Order | Deliverable | Exit evidence |
| --- | --- | --- |
| H0 | Frozen Cell ABI, typed checkpoint, pure reference transition | Incompatible schemas/epochs rejected; reproducible transitions; full state round-trip |
| H1 | Q61/finite numeric primitives and rounding/overflow semantics | Boundaries and nonzero low bits; independent high-precision references; explicit failures |
| H2 | HCSN affine, duration, reset and first-passage profile | Long-duration/small-gap/derivative tests; state encoding; error bounds; exact source identity |
| H3 | Projection, rank-aware readout and recursive-statistics editing | Protected outputs, rank deficiency, finite diagnostics, overflow refusal, repeated edits |
| H4 | Seven-family adapters and typed circuit scheduler | Different tasks/signals; actual latency/memory/communication; delayed and missing inputs |
| H5 | Native emit/verification/evaluation and existing-owner installation | Exact candidate/compiler/target identities; native/reference comparison; unchanged claim set |
| H6 | Ordinary Agentd learner/adoption/successor/cold recovery | Later ordinary request uses retained candidate; failures around commit cause no duplicate effects |
| H7 | Multi-generation improver evaluation | New task families; frozen-improver and equal-budget search controls; complete-cost gain and retention |

H0-H3 can progress in parallel once interfaces are fixed. H5 cannot be inferred from a Python interpreter or source file. If a native profile rejects a workload, implement the missing feature or keep the blocker open; do not obtain a green result by weakening the requested claim.

## 7. Experiments that decide the architecture

All architectural arms must retain the same tasks, observations, tools and permissions. Vary parameter sharing, state partitioning and routing rather than removing necessary capabilities from a control arm. Freeze editing/training, candidate-selection and independent task-family tests. A test set used to tune a later design becomes development information thereafter. Include failed candidates, evaluation, compilation, replay, communication and storage in total cost.

Cost accounting begins with the first data encoding, feature/statistics construction and candidate generation, and includes all training, search, compilation, verification, rejected candidates, rollback and persistence. Shared parameters, preparation and caches require explicit cost attribution; compare both first-use/cold-recovery costs and repeated use under the same amortization count.

| Question | Arms | Outcomes |
| --- | --- | --- |
| Are seven families useful? | K=1, 3, 7 and adaptive K; matched active parameters, compute and communication | New-task success, transfer, tail latency and total cost |
| Does localized credit matter? | Global scalar, localized vector, shuffled vector | Delayed-reward learning and prior skill retention |
| Does event-triggered plasticity help? | No updates, random events, error/eligibility events | Useful improvement per example and unit cost |
| Does distributed replay help? | Central, local and mixed at fixed total memory | Unseen compositions, recovery and communication bytes |
| Can editing remain useful? | Independent edits, projected/RLS edits, normalized lifelong edits | New targets, old behavior, rank/churn and learning speed |
| Is improvement recursive? | Frozen initial improver, adaptive improver, equal-budget random search | Future-task improvement produced by the improver itself after all search costs |

Cross-swap solver and improver generations: new improver on original solver, original improver on new solver, then their combined successor. This distinguishes solver improvement from a better improvement procedure and exposes interactions. A long fixed-optimizer run or repeated candidate selection does not establish this result.

Predeclare task families, resource costs, retained capabilities and failure limits; report paired differences and uncertainty. The milestone is reproducible improvement on the declared domain followed by harder independent domains, not assumed positive return on every possible task.

## 8. Primary research and specific mechanisms

These sources motivate experiments; none validates Hepta itself.

| Source | Supported mechanism and engineering use |
| --- | --- |
| [Yao et al., Nature 2023](https://www.nature.com/articles/s41586-023-06812-z) | Hierarchical mouse brain taxonomy; choose software type count by functional experiments |
| [Inhibitory specificity, Nature 2025](https://www.nature.com/articles/s41586-024-07780-8) | Cell-type and compartment-specific inhibition; test target ports and sparse competition |
| [Francioni et al., Nature 2026](https://www.nature.com/articles/s41586-026-10190-7) | Dendritic instructive signals; test separated feature and localized teaching channels |
| [Yaeger et al., Nature 2026](https://www.nature.com/articles/s41586-026-11327-4) | Plateau-associated rapid plasticity; test event-triggered edits and eligibility windows |
| [Liebana et al., Cell 2025](https://www.sciencedirect.com/science/article/pii/S0092867425005756) | Heterogeneous teaching signals; compare localized credit to uniform reward broadcast |
| [He et al., Nature Neuroscience 2026](https://www.nature.com/articles/s41593-026-02291-3) | Human replay/planning coordination; evaluate unseen skill compositions |
| [Thompson et al., Nature Neuroscience 2026](https://www.nature.com/articles/s41593-026-02362-5) | Procedural replay independent of hippocampus; test local replay buffers |
| [Sancho et al., Nature 2025](https://www.nature.com/articles/s41586-025-09770-w) | Active circuit maintenance; test homeostatic learning and resource control |
| [Tang et al., ICML 2025](https://proceedings.mlr.press/v267/tang25g.html) | Plasticity loss and churn; measure future learnability and retention |
| [Li et al., ICML 2026](https://proceedings.mlr.press/v306/li26ji.html) | Modality-decoupled recursive editing; compare local statistics and protected subspaces |
| [Ma et al., ICML 2026](https://proceedings.mlr.press/v306/ma26f.html) | Lifelong normalization; persist statistics and measure editing interference |
| [Zhang et al., ICLR 2026](https://openreview.net/pdf?id=pUpzQZTvGY) | Self-modifying coding agents; compare existing self-improvement approaches and separate workflow from foundation-model improvement |

Rapid biological plasticity and model-editing results do not establish a general replacement for backpropagation. The near-term choice is a measured combination of analytic dynamics, local edits, replay and learned representations, with each component evaluated against appropriate alternatives.
