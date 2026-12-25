# Main source and module inventory

Pinned main: `e76b324a27d8fdb4a3aeddbf2794123c860c48d5`. 12548 tracked paths; 49 Hepta Cargo packages; 40 declared architecture modules.

This is a complete tree and module mapping, not a semantic correctness proof for every source line. Detailed seven-lineage behavior is reported separately.

| Module | Owner | Bound tracked files | Rust files | Source root |
|---|---|---:|---:|---|
| platform.types | kernel-contracts | 52 | 36 | `codex-rs/hepta-types` |
| platform.wire | kernel-contracts | 18 | 15 | `codex-rs/hepta-wire` |
| kernel.authority | security-authority | 53 | 46 | `codex-rs/hepta-contracts` |
| kernel.operations | durability-kernel | 24 | 20 | `codex-rs/hepta-operations` |
| kernel.evidence | qualification-plane | 50 | 34 | `codex-rs/hepta-evidence` |
| runtime.supervisor | runtime-control | 80 | 73 | `codex-rs/hepta-supervisor` |
| runtime.fleet | fleet-runtime | 23 | 21 | `codex-rs/hepta-fleet` |
| runtime.agentd | agent-runtime | 170 | 165 | `codex-rs/hepta-agentd` |
| runtime.codex | codex-integration | 17 | 12 | `codex-rs/codex-app-server`, `codex-rs/hepta-codex-adapter` |
| auth.authbus | identity-access | 33 | 24 | `codex-rs/hepta-authbus`, `codex-rs/hepta-authbus-p1-3-qualification` |
| secrets.heptabao | secrets-platform | 21 | 11 | `external/HeptaBao`, `codex-rs/hepta-bao-adapter` |
| inference.control | inference-platform | 26 | 22 | `codex-rs/hepta-infer-core`, `codex-rs/hepta-inferd` |
| inference.worker | inference-platform | 41 | 38 | `codex-rs/hepta-infer-worker-host` |
| objective.compiler | intelligence-platform | 25 | 23 | `codex-rs/hepta-objective` |
| utility.ndu | intelligence-platform | 58 | 54 | `codex-rs/hepta-ndu` |
| neuron.runtime | learning-platform | 127 | 98 | `codex-rs/hepta-neuron` |
| intuition.policy | intelligence-platform | 17 | 13 | `codex-rs/hepta-intuition` |
| prompt.registry | intelligence-platform | 14 | 12 | `codex-rs/hepta-prompt-registry` |
| prompt.optimizer | intelligence-platform | 26 | 24 | `codex-rs/hepta-prompt-optimizer` |
| context.compiler | intelligence-platform | 17 | 14 | `codex-rs/hepta-context-compiler` |
| intelligence.control | intelligence-platform | 50 | 44 | `codex-rs/hepta-intelligence` |
| cognitive.types | cognitive-platform | 16 | 13 | `codex-rs/hepta-cognitive-types` |
| cognitive.store | cognitive-platform | 9 | 7 | `codex-rs/hepta-cognitive-store` |
| cognitive.read | cognitive-platform | 11 | 9 | `codex-rs/hepta-cognitive-read` |
| memory.retrieval | cognitive-platform | 19 | 17 | `codex-rs/hepta-memory-retrieval` |
| memory.federation | cognitive-platform | 7 | 5 | `codex-rs/hepta-memory-federation` |
| knowledge.graph | knowledge-graph | 9 | 7 | `codex-rs/hepta-kg` |
| compact.engine | cognitive-platform | 27 | 24 | `codex-rs/hepta-compact-engine` |
| learning.ledger | learning-platform | 54 | 44 | `codex-rs/hepta-learning-ledger` |
| learning.operator | learning-platform | 20 | 17 | `codex-rs/hepta-bellman-operator` |
| learning.eval | learning-platform | 67 | 61 | `codex-rs/hepta-intelligence-eval` |
| learning.artifacts | learning-platform | 60 | 51 | `codex-rs/hepta-learning-artifacts` |
| learning.plasticity | learning-platform | 25 | 23 | `codex-rs/hepta-plasticity` |
| automation.taskflow | automation-platform | 70 | 46 | `codex-rs/hepta-automation` |
| channel.matrix | channels-platform | 65 | 59 | `codex-rs/hepta-matrix-sdk`, `codex-rs/hepta-matrixd` |
| browser.servo | browser-platform | 34 | 1 | `apps/hepta-browser`, `third_party/servo-patches` |
| ui.control | ui-platform | 51 | 38 | `apps/hepta-control-ui` |
| ui.native | ui-platform | 6 | 0 | `apps/hepta-native` |
| control.runtime | runtime-control | 66 | 61 | `codex-rs/hepta-control-plane` |
| control.engineering | developer-productivity | 77 | 0 | `tools/hepta-engineering-control` |
