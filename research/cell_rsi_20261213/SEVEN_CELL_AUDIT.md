# Seven-lineage implementation audit and exact-source validation

Audit performed 2026-12-13 America/New_York. Source snapshots are explicit; this document does not call historical evidence a current production result.

## 1. Source boundaries

- Current main: `e76b324a27d8fdb4a3aeddbf2794123c860c48d5`.
- Seven-lineage experimental owner: `research/seven-cell-owner-closure-20261209-36b8`, head `962e8614fc5e94861a31db8925b08f995adb5cf6`, committed 2026-12-10 02:14:12 UTC.
- Historical native-validation branch: `codex/seven-cell-61217-native-validation`, head `cbc5562b5793889950c55b2ec1e9cad0442e7201`, committed 2026-11-09 13:13:43 UTC. Its name must not be interpreted as a December 17 date.
- Historical task-byte-binding branch: `codex/seven-cell-task-byte-binding-cfe0b879`, head `9613d62b0485b549b4845ad20724cf0cff9a56a2`.

The GitHub compare from main to the experimental owner returns diverged, 242 ahead / 15,309 behind, merge base `da959a4f229bf042310cef10e2827edfb453464a`. It is unsafe to treat this entire old-rooted branch as a ready-to-merge successor of current main. Preserve research source and import only reviewed, dependency-complete stages.

Current main has native cell inference, shared encoder/head, scoped owner CAS and journals, plasticity statistics, and numerical router composition. Its tracked tree does **not** contain `scripts/hepta_cells`. Searches of the checked-out main neuron/intelligence/agentd/runtime/plasticity/learning-artifacts modules found no `CellRoleV1` or `CellDefinitionV2` consumers. This supports a split between semantic descriptions and those execution components; it is not a claim that every other crate was searched.

## 2. Disambiguate three different sevens

The intended seven functional lineages are explicitly declared in [population.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/962e8614fc5e94861a31db8925b08f995adb5cf6/scripts/hepta_cells/population.py):

`PERC, MEM, PRED, CTRL, VERIFY, ACT, LEARN`.

The current main `CellRoleV1` instead has eleven semantic roles: Representation, MemoryRead, Predictor, Value, Decision, Evaluator, Planner, Router, ActionProposal, Plasticity, Communication. These are not evidence of eleven trained cells.

HNMF also has seven functional **memory populations**: Sensory Trace, Episodic Binding, Semantic Concept, Procedural Skill, Predictive World, Utility/Salience, Meta-Memory. This is a separate taxonomy inside memory, documented at [HNMF technical specification](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/docs/hnmf/TECHNICAL.md). The canonical intelligence composition's seven authoritative owner ports are another distinct engineering count.

Do not collapse these counts, equate an enum variant with learned competence, or equate a successful owner call with a task-quality result.

## 3. What the actual seven-lineage code implements

The [population specification](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/962e8614fc5e94861a31db8925b08f995adb5cf6/scripts/hepta_cells/POPULATION.md) defines **one lifecycle contract, two trainable producer families, seven responsibilities**.

- Shared semantic family: a frozen LLM/VLM feature provider, optional frozen projection, private dense/low-rank head; MSE or cross-entropy updates to the private head.
- Temporal family: the PRED-1 GRU with BPTT/Adam, plus a simple diagonal recurrence control. The latter is explicitly not S4D or Mamba.
- Deterministic retrieval, rule verification, numerical algorithms, and host-injected tool wrappers use the same owner lifecycle without neural training.
- HCSN is explicitly unadmitted in this producer registry.
- Logical populations contain 7–128 instances, preserve all seven lineages, and default to two plastic logical cells (MEM and PRED). A declared cap can range 0–3. The count is independent of run partitions.
- State is principal/agent/cell/run scoped; adopted parameter versions belong to logical cells; reopening retains the policy. Updates consume unused committed observations and advance the logical epoch.
- Separate-process evaluation in the Python harness is a consistency boundary under a trusted host, not independent authenticated evaluator custody.
- No automatic split/merge/population search occurs in this version. A changed population is a new reviewed configuration.

### Per-lineage evidence matrix

| Lineage | Real implementation available | What the latest reproduced owner test actually exercises | Remaining capability evidence |
|---|---|---|---|
| PERC | Shared semantic provider/private head; optional MLX Llama full hidden-feature path; deterministic adapters | Numeric feature path and fixed identity head feed the downstream circuit | Real multimodal sensor-to-representation transfer, media confirmation, calibrated OOD, same-budget stem bakeoff, native HIA backend |
| MEM | Private semantic association/ranking head; retained source memory/retrieval work | 64 actual SGD steps, immutable candidate, held-out numeric cue evaluation, owner adoption, fresh-process use | Real memory advantage over lexical/RAG/event store controls; deletion/freshness and retention under realistic workloads; joint benefit with PRED |
| PRED | GRU recurrence, prediction/readout heads, complete-episode BPTT/Adam, optimizer recovery; diagonal control | 64 actual updates, checkpoint and optimizer restoration, two-event cue memory, candidate adoption and next-run prediction | Robust future-window gain vs GRU/SSM/simple linear controls, longer horizons, counterfactual uncertainty, true task benefit |
| CTRL | GRU policy/decision route in registry; NDU and numerical routing elsewhere | In the closure harness it is an exact numeric combination of MEM/PRED margins, not a trained controller | Task-level regret/success, well-calibrated stopping/abstention and compute allocation, complete policy-evaluation semantics |
| VERIFY | Shared semantic assessment head plus deterministic rule verifier | Exact numeric action check bound to the later local action operation | Independent verifier error/false-accept measurements, evaluator custody separate from proposer, actual equal-budget benefit |
| ACT | GRU skill route and separately injected host tool capability; native registered execution work on other branches | One local recorded numeric action; exact replay without a second tool invocation | Qualified effects on real tasks, reusable learned skills, terminal outcomes, same-budget improvements; the closure run has zero external effects |
| LEARN | Deterministic ToolCell workflow orchestrates candidate producers and asks for evaluation | Two producer calls, source-bound records, lost-ACK readback, candidate publication/adoption requests | A demonstrably improving improvement procedure on unseen task families; it is not currently a learned recursive improver |

Potential mapping for future integration (proposal, not current source fact): PERC→Representation; MEM→MemoryRead; PRED→Predictor; CTRL→Value/Decision/Planner/Router; VERIFY→assessment Evaluator role; ACT→ActionProposal; LEARN→Plasticity. Communication is a cross-cutting role. VERIFY's learned assessment must remain separate from the independent EVAL acceptance authority.

## 4. Fresh exact-source validation in this session

Downloaded all 54 files from `scripts/hepta_cells` and `scripts/hepta_pred1` at `962e8614...` into:

`/tmp/hepta-seven-audit-0a09960735c7`.

All 54 local Git blob identities match GitHub exactly. `SOURCE_MANIFEST.json` also records byte lengths and SHA-256. NumPy is 2.3.5, exactly the retained requirements version. No production source was altered.

### Regression suite

Executed:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=scripts python -B -m unittest \
  hepta_pred1.test_models hepta_cells.test_dependency_integration \
  hepta_cells.test_semantic_numerics -v
```

Result: **17 tests passed**, zero failures, 2.008 seconds. Includes all-parameter BPTT finite-difference checks, optimizer checkpoint equivalence, shared/deterministic and mixed temporal population steps, cold replay, stable semantic loss/gradient tails, immutable dense/low-rank candidates, and actual default MEM/PRED adoption followed by a new process.

The checked-in README still says 16 tests; the new closure integration test brings the current count to 17. CI's floor may need updating if it also still says 16. This is a small documentation/coverage-count drift, not a new competence blocker.

### Retained owner reproduction

Executed `python -B -m hepta_cells.population_closure --output .../owner-result`; exit 0.

Actual report:

- MEM held-out numeric-cue NLL: 0.6931471805599453 → 0.1640689840064376.
- PRED NLL: 0.7633060857223191 → 0.00027536574765332284.
- MEM 64 SGD steps, PRED 64 Adam updates; 24 committed original observations consumed.
- Two actual learning tool calls, one actual local action call, three exact receipt replays without another tool call.
- Separate evaluator/resume processes exited 0.
- Old parameter versions rejected for new-run admission.
- External effects: 0.
- Measured wall 0.812578489 s, parent CPU 0.271713104 s, child CPU 0.53 s in this environment.
- Same-task fresh cue 0.8 is not a new task family.
- Original current state, SQLite journals, checkpoints, parent/candidate tensors, trainer receipts, evaluations and resume artifacts are retained in `owner-result`.

This closes a bounded Python-owner mechanism reproduction. It does not establish seven learned competencies, native daemon adoption, independent evaluator credentials, atomic joint adoption, physical split/migration, or RSI.

### Retained differentiation layout reproduction

Executed `python -B -m hepta_cells.differentiation_reference --output .../layout-result`; exit 0.

- Seeds 17,29,43; two disjoint linear tasks; frozen, shared-bank, routed-head arms.
- 12 fits, 288 optimizer steps.
- Shared-bank and routed-head parameters and predictions are bit-identical for every seed.
- Active arithmetic and input exposure match; each arm has ten private scalar parameters.
- Old-task predictions remain identical after the second task.
- Full physical compute/memory/energy costs remain unknown, explicitly not equal-budget hardware evidence.
- Scientific decision: **REFERENCE_EQUIVALENT / HOLD / NoUpdate**.
- Independent real tasks: 0; learned routing and negative-transfer hypotheses were not tested.

This is a useful null result: relocating disjoint task-conditioned parameters into different cell objects gives no new function class. The computational saving against evaluating all heads comes from selected execution, which an ordinary conditional monolith can also implement. A future differentiation experiment needs interference in shared computation, identical task information, and a strong routed/shared baseline.

## 5. Prior scientific evidence that must remain visible

The [historical stage status](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbc5562b5793889950c55b2ec1e9cad0442e7201/qualification/cell-research-stages-20261108/followthrough-20261108/STAGE_STATUS.json) is dated November 8 and records all stages HOLD. It must not be silently described as the current December test result, but it is relevant evidence:

- MEM-1: structured dynamic joint-constituent accuracy 0.45 vs RAG 1.0 in retained historical panel; NoUpdate.
- PRED-1: mean net gain 0.01913140196, below frozen 0.02 threshold; one seed contributes about 91.4% of gain.
- PERC-1: 190 reported native/24 Python engineering tests and 32 synthetic traces, but zero real-model training and zero real-media confirmation runs in that report.
- VERIFY-1: 108 trajectories, 652 forwards, 43 independent audit checks; physical costs/equal budget and superiority unestablished.
- ORG-1: real paired structural organization comparison, migration/relearning costs and successor use missing.
- IMPROVER-1: 12 historical synthetic runs, zero fully qualified runs.

The newer [integrated research README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/962e8614fc5e94861a31db8925b08f995adb5cf6/qualification/cell-integrated-research-20261207/README.md) preserves a decision-relevant negative result: selected-only credit and ordinary same-mask SVD lower prediction MSE but worsen DEV chosen errors from 2/12 to 4/12; full-feedback has 5/12. Repeated exposures/recovery do not create new independent task units. The finite two-level outer search does not show that the improvement operator improves recursively.

Implication: next experiments must evaluate the deployed selector's utility, ranking margin, regret/abstention and target-policy coverage, not select weight edits solely by average regression loss.

## 6. Priority actions and acceptance criteria

1. **One current integration candidate:** inventory source identities across main and research; import a minimum dependency-complete seven-lineage slice with current native owner contracts. Keep Python numerical references until HIA parity passes; a historical branch merge is not a migration strategy.
2. **Make roles operational:** a versioned many-to-many lineage/semantic-role/owner map and explicit call paths. Avoid rewriting the eleven-role ABI into seven labels or using HNMF counts as agent architecture.
3. **Decision-aware training:** reproduce original selected-credit negative result, then preregister ranking/decision-risk alternatives against the same-mask SVD and no-update controls. Train-only selection, independent future-window confirmation, and retained-cost denominators are required. Do not tune on the already observed 12 DEV tasks and call them a new confirmation.
4. **Joint deployment criterion:** individually improved MEM and PRED can interact badly through CTRL. Add a frozen joint circuit evaluation and sequential-vs-atomic publication policy before claiming global NDU improvement.
5. **Target host/HIA port:** fixed byte-level input/output/state/parameter ABI; numerical parity and ordinary baseline performance; source/binary pins; fail/restart/consumption behavior. Implement shared tensor arenas/batched heads and logical per-cell state, not one process/model per cell.
6. **Structural differentiation trial:** split only for repeated interference, incompatible objectives/representations, timescale differences or necessary state/permission isolation. Compare 1/3/7 logical units under identical model/data/tool/information/tuning budgets with learned routing costs. Allow the evidence to prefer fewer units.
7. **RSI test:** freeze old and candidate improvers; give both identical initial agents and unseen task families; compare gain per total cost across multiple generations with an untouched evaluator. Changes to the base model, human tuning, external judge upgrades and data growth must be separated as confounders.

### Candidate metadata issue for review

Current `hepta-types/src/cell_role.rs` `CellDefinitionV2.validate()` verifies role/state schema/owner/fallback consistency with `capability_profile`, but not equality of their two `objective_digest` fields. The golden fixture deliberately carries different values (7 vs 14). Determine whether they are distinct intended semantics. If same-objective semantics are intended, make the invariant explicit and version any incompatible schema/digest migration rather than silently breaking existing accepted objects. This is a contract review observation; no exploit or production misuse is asserted.

## 7. Important limitations of this audit slice

This audit read current main's named native cell files and branch-specific seven-lineage code/evidence. It did not execute the full Rust workspace or every historical branch, call real model-serving providers, launch Colab/Kaggle jobs, or establish production-quality comparative gains. Fresh tests were bounded CPU numerical/owner checks; a GPU would not add value to these tests. Fresh measured results are retained separately from cited historical results. No source was pushed or merged by this subagent.
