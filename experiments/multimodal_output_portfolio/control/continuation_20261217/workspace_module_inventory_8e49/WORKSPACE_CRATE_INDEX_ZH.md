# 52 个 Hepta workspace crate：完整声明盘点

固定 ref：`8e49e8b6d8ce994d898e19e336b2aa9c6884374c`。依赖为 Cargo 声明的去重 Hepta 包名，保留 build/dev/target 原边见 JSON；不是实际动态调用图。全文栏只计本轮 repo_audit，另外的 control_theory 全读见账本。

| Crate | Rust 路径 | 入口数 | 本轮全文 / 部分文件 | 声明 Hepta 依赖 |
|---|---:|---:|---|---|
| `codex-rs/hepta-agent-protocol` | 6 | 1 | 0 / 0 | automation, contracts, fleet |
| `codex-rs/hepta-agentd` | 165 | 3 | 4 / 1 | agent-protocol, authbus, automation, bellman-operator, codex-adapter, cognitive-read, cognitive-store, cognitive-types, compact-engine, context-compiler, contracts, control-plane, evidence, fleet, infer-core, infer-worker-host, intelligence, intelligence-eval, intuition, learning-artifacts, learning-ledger, memory, memory-extension, memory-retrieval, ndu, neuron, objective, operations, paths, plasticity, prompt-optimizer, prompt-registry, supervisor, types |
| `codex-rs/hepta-automation` | 48 | 2 | 0 / 0 | contracts, fleet, operations, paths, types |
| `codex-rs/hepta-compiled-use` | 4 | 1 | 0 / 0 | types |
| `codex-rs/hepta-contracts` | 46 | 1 | 0 / 0 | 无 |
| `codex-rs/hepta-evidence` | 37 | 1 | 0 / 0 | authbus, contracts, types |
| `codex-rs/hepta-authbus` | 22 | 1 | 0 / 0 | types |
| `codex-rs/hepta-authbus-p1-3-qualification` | 2 | 1 | 0 / 0 | authbus, types |
| `codex-rs/hepta-bao-adapter` | 11 | 1 | 0 / 0 | authbus, contracts, types |
| `codex-rs/hepta-codex-adapter` | 12 | 1 | 0 / 0 | prompt-extension, types, wire |
| `codex-rs/hepta-cognitive-read` | 9 | 1 | 0 / 0 | cognitive-types, types |
| `codex-rs/hepta-cognitive-store` | 7 | 1 | 0 / 0 | cognitive-types, memory, types |
| `codex-rs/hepta-cognitive-types` | 19 | 1 | 0 / 0 | types |
| `codex-rs/hepta-compact-engine` | 25 | 1 | 0 / 0 | cognitive-types, types |
| `codex-rs/hepta-context-compiler` | 14 | 1 | 0 / 0 | contracts, types, wire |
| `codex-rs/hepta-control-plane` | 61 | 1 | 0 / 0 | contracts, ndu, operations, types |
| `codex-rs/hepta-infer-core` | 22 | 2 | 0 / 0 | types |
| `codex-rs/hepta-inferd` | 3 | 1 | 0 / 0 | types |
| `codex-rs/hepta-intelligence` | 44 | 1 | 1 / 0 | cognitive-read, cognitive-types, context-compiler, contracts, infer-core, intelligence-eval, intuition, learning-artifacts, learning-ledger, ndu, neuron, objective, plasticity, prompt-optimizer, prompt-registry, types |
| `codex-rs/hepta-kg` | 7 | 1 | 0 / 0 | prompt-registry, types |
| `codex-rs/hepta-memory-federation` | 5 | 1 | 0 / 0 | types |
| `codex-rs/hepta-memory-retrieval` | 17 | 1 | 0 / 0 | cognitive-types, types |
| `codex-rs/hepta-bellman-operator` | 17 | 1 | 3 / 1 | learning-ledger, types |
| `codex-rs/hepta-infer-worker-host` | 38 | 4 | 0 / 0 | agentd, codex-adapter, contracts, infer-core, neuron, types |
| `codex-rs/hepta-intelligence-eval` | 65 | 1 | 2 / 0 | learning-ledger, types |
| `codex-rs/hepta-intuition` | 13 | 1 | 2 / 0 | types |
| `codex-rs/hepta-neuron` | 100 | 1 | 13 / 0 | infer-core, types |
| `codex-rs/hepta-plasticity` | 23 | 1 | 0 / 1 | types |
| `codex-rs/hepta-prompt-optimizer` | 24 | 1 | 0 / 0 | contracts, kg, learning-ledger, prompt-registry, types |
| `codex-rs/hepta-prompt-registry` | 12 | 1 | 0 / 0 | contracts, types |
| `codex-rs/hepta-learning-artifacts` | 63 | 1 | 2 / 0 | types |
| `codex-rs/hepta-learning-ledger` | 44 | 1 | 0 / 0 | intuition, memory-retrieval, types |
| `codex-rs/hepta-ndu` | 56 | 6 | 0 / 0 | contracts, types |
| `codex-rs/hepta-objective` | 23 | 1 | 0 / 0 | types |
| `codex-rs/hepta-fleet` | 21 | 2 | 0 / 0 | contracts, paths |
| `codex-rs/hepta-matrix-store` | 18 | 1 | 0 / 0 | contracts, matrix-protocol, paths |
| `codex-rs/hepta-matrix-sdk` | 29 | 1 | 0 / 0 | contracts, matrix-protocol, matrix-store, paths |
| `codex-rs/hepta-supervisor` | 77 | 9 | 0 / 0 | agent-protocol, contracts, control-plane, fleet, intelligence-eval, matrix-protocol, memory, paths, types |
| `codex-rs/hepta-memory` | 90 | 1 | 0 / 0 | cognitive-read, cognitive-types, contracts, kg, memory-federation, memory-retrieval, operations, paths, types |
| `codex-rs/hepta-operations` | 20 | 1 | 0 / 0 | contracts, types |
| `codex-rs/hepta-types` | 38 | 2 | 0 / 0 | 无 |
| `codex-rs/hepta-wire` | 15 | 1 | 0 / 0 | types |
| `codex-rs/hepta-matrix-protocol` | 2 | 1 | 0 / 0 | contracts |
| `codex-rs/hepta-matrixd` | 32 | 4 | 0 / 0 | agentd, contracts, fleet, matrix-protocol, matrix-sdk, matrix-store, paths, supervisor |
| `codex-rs/hepta-native-gateway` | 2 | 1 | 0 / 0 | paths, runtime, wire |
| `codex-rs/hepta-operator-acceptance` | 29 | 2 | 0 / 0 | 无 |
| `codex-rs/hepta-paths` | 4 | 1 | 0 / 0 | contracts |
| `codex-rs/hepta-runtime` | 7 | 1 | 0 / 0 | contracts, control-plane, intelligence, learning-ledger, paths, plasticity, types, wire |
| `codex-rs/hepta-shadow-qualification` | 47 | 2 | 0 / 1 | bellman-operator, intelligence-eval, learning-artifacts, learning-ledger, ndu, objective, types, wire |
| `codex-rs/ext/hepta-governance` | 15 | 1 | 0 / 0 | contracts, evidence |
| `codex-rs/ext/hepta-memory` | 22 | 1 | 0 / 0 | contracts, memory, paths |
| `codex-rs/ext/hepta-prompt` | 2 | 1 | 0 / 0 | types |

未列为全文的 crate 仍已完成 manifest 身份、包/feature/target/dependency 元数据和入口声明盘点，不能据此称其全部源文件已审。
