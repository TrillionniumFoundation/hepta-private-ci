# 人工精读路径清单

固定 main：`9b849ab60cb26677831b3fcac409317093e9585e`。共 56 个文件；每行仅声称列出的区间已精读。关键四组名称全部 20 个命中文件的命中行均在阅读范围内。Git blob 与 SHA256 保留于 `READ_PATHS.json`。

| 路径 | 人工阅读区间 | 用途 |
|---|---|---|
| `codex-rs/hepta-agentd/src/neuron_runtime.rs` | 全文 | owner implementation; delegated tick and recovery; test parent |
| `codex-rs/hepta-agentd/src/neuron_runtime_tests.rs` | 全文 | all owner literal references; type-name-only assertion |
| `codex-rs/hepta-agentd/src/lib.rs` | 1–270 | module inclusion and public export |
| `codex-rs/hepta-agentd/Cargo.toml` | 全文 | library, binary, features, dependency parents |
| `codex-rs/hepta-agentd/src/main.rs` | 全文 | daemon executable and configuration entry |
| `codex-rs/hepta-agentd/src/runtime.rs` | 1–310 | startup composition, state attach and tasks |
| `codex-rs/hepta-agentd/src/state.rs` | 1–150 | real owner fields and run coordinator |
| `codex-rs/hepta-agentd/src/state_control.rs` | 425–510 | RunStart, attach, dispatch and cancellation control edges |
| `codex-rs/hepta-agentd/src/lane_b_runtime.rs` | 1–215 | run coordinator scope and admission contract |
| `codex-rs/hepta-agentd/src/shared_terminal_cell.rs` | 1–165, 198–272, 430–500 | existing bounded training, artifact and inference path |
| `codex-rs/hepta-neuron/src/cell_update.rs` | 全文 | proposal trait, bound validation and owner immutability |
| `codex-rs/hepta-neuron/src/cell_tests.rs` | 370–550 | sole explicit learner implementation and all three proposal calls |
| `codex-rs/hepta-neuron/src/cell.rs` | 300–311 | cell_tests cfg parent |
| `codex-rs/hepta-neuron/src/lib.rs` | 1–285, 454–456 | module cfg, trait/function reexports, shared-encoder reexports |
| `codex-rs/hepta-neuron/src/cell_types.rs` | 1–90 | runtime CellDefinitionV1 versus role metadata V2 |
| `codex-rs/hepta-neuron/src/shared_encoder.rs` | 全文 | driver and owner semantics, sharing and validation |
| `codex-rs/hepta-neuron/src/shared_encoder_tests.rs` | 全文 | all three test driver definitions and parents |
| `codex-rs/hepta-neuron/src/cell_head_tests.rs` | 1–100 | head-test driver and finite feature fixture |
| `codex-rs/hepta-neuron/src/cell_head.rs` | 360–362 | head-test cfg parent; literal parent lines |
| `codex-rs/hepta-neuron/src/cell_population_tests.rs` | 115–215 | test IdentityEncoder and native head receipt adapter |
| `codex-rs/hepta-neuron/src/cell_population.rs` | 180–193 | population test cfg and staged module parent |
| `codex-rs/hepta-neuron/src/bin/hepta-cell-population/main.rs` | 全文 | real standalone CLI command entry and scope |
| `codex-rs/hepta-neuron/src/bin/hepta-cell-population/models.rs` | 全文 | concrete IdentityEncoder, cohort validation, actual Q24 head execution |
| `codex-rs/hepta-neuron/src/bin/hepta-cell-population/store.rs` | 全文 | install/open/evaluate, selected versions and durable journal |
| `codex-rs/hepta-neuron/Cargo.toml` | 全文 | Cargo auto-bin eligibility and ordinary dependencies |
| `codex-rs/hepta-neuron/src/inference_control.rs` | 全文 | synchronous feature-port adapter and checked receipt semantics |
| `codex-rs/hepta-neuron/src/cell_inference.rs` | 170–248 | readback-only ReceiptPort and original pending-state checks |
| `codex-rs/hepta-intelligence/tests/cell_circuit_route.rs` | 1–210 | integration-test TypedPort and actual finite head/route fixture |
| `codex-rs/hepta-intelligence/Cargo.toml` | 全文 | Cargo integration-test parent and crate dependencies |
| `codex-rs/hepta-intelligence/src/neuron_runtime.rs` | 全文 | typed wrapper and test cfg parent |
| `codex-rs/hepta-intelligence/src/neuron_runtime_tests.rs` | 225–246 | only in-repository wrapper call; real finite fixture |
| `codex-rs/hepta-intelligence/src/lib.rs` | 53–53, 130–142 | module inclusion and typed wrapper reexport |
| `codex-rs/hepta-infer-worker-host/src/neuron_feature_control_v2.rs` | 1–230 | durable feature admission, worker receipt and recovery boundary |
| `codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs` | 1–200 | actual staged CellPopulation dispatch/readback bridge |
| `codex-rs/hepta-infer-worker-host/src/sequence_reader_provider_v1.rs` | 205–309 | non-test sequence numerical backend and measured resources |
| `codex-rs/hepta-infer-worker-host/src/lib.rs` | 1–90 | provider exports and non-test inclusion |
| `codex-rs/hepta-infer-worker-host/src/neuron_microbatch.rs` | 1–65 | feature control and sequence host module parents |
| `codex-rs/hepta-infer-worker-host/src/sequence_reader_host_v2.rs` | 195–218 | real material dispatch and cell bridge module parent |
| `codex-rs/hepta-types/src/cell_role.rs` | 1–315 | eleven roles, authority-free metadata, capability profile and DefinitionV2 |
| `codex-rs/hepta-types/src/cell_role_gates.rs` | 1–85 | role metrics and explicit state-transform scope |
| `codex-rs/hepta-types/src/cell_role_gates/metric_kind.rs` | 225–310 | all standard per-role metric requirements |
| `codex-rs/hepta-cognitive-types/src/hnmf_learning.rs` | 1–130 | seven engram populations and plasticity classes |
| `codex-rs/hepta-cognitive-types/src/memory_cell_values.rs` | 全文 | three typed memory-cell values and bounded procedure profile |
| `codex-rs/hepta-cognitive-types/src/memory_inventory_values.rs` | 1–95 | inventory kinds including Hold; distinct finite profile |
| `codex-rs/hepta-cognitive-types/src/lib.rs` | 1–190 | HNMF module and legacy MemoryKind taxonomy |
| `qualification/cell_circuit_route_20261208/native_profile.rs` | 全文 | all RecordedFeaturePort hits, retained-feature-only semantics |
| `qualification/cell_circuit_route_20261208/native_driver.rs` | 1–100, 280–304 | module parent, actual profile use and separate executable entry |
| `qualification/cell_circuit_route_20261208/build_native.py` | 全文 | manual qualification link/build parent, not product startup |
| `qualification/head_learning_contract_20261208/native_owner_probe.rs` | 1–95, 230–454 | all ProvidedFeatures hits, explicit research caller and cold-load consumer |
| `qualification/head_learning_contract_20261208/build_probe.py` | 全文 | separate probe and test binaries built from source |
| `docs/modules/neuron.runtime/IMPLEMENTATION_MAP.json` | 145–218 | explicit remaining daemon integration and product claim boundary |
| `docs/modules/runtime.agentd/IMPLEMENTATION_MAP.json` | 170–225, 268–292 | owner entry mapping, daemon and external evidence gaps |
| `qualification/lane-b/LANE_B_NATIVE_CLOSURE.md` | 50–95 | all AgentdNeuronOwner hits and run-lifecycle integration gap |
| `qualification/module-execution-dossiers/IMPLEMENTATION_PROFILES.json` | 1958–2015 | named owner and explicit remaining-work statements |
| `qualification/module-execution-dossiers/detail/neuron.runtime.md` | 全文 | owner scope, compatibility and explicit unactivated claim |
| `docs/learning/NEURAL_BIOMIMICRY_SPEC.md` | 420–465 | proposal target contract and stale non-exported-symbol wording |
