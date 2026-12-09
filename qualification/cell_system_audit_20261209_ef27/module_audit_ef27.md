# Hepta：40 个正式模块的源码到运行时地图（独立审计附录）

固定主线：`494689d10dde0883f9140b9ed6c42f1c97833fac`。对照已审研究分支 `research/cell-rsi-methods-20261209-043f`：`8c728bf784c878dd2e7fea5cd66fe2508d843331`。本附录没有改动仓库、没有提交，也没有把静态调用检查当作本轮已执行的测试。

## 本轮主线推进与新增负结果（2026-12-09，纽约时间）

审计开始后的 `origin/main` 已推进到 `7b19b2269f57776d464d0f5364dd601a2765ba2b`，提交时间为 **2026-12-09 05:05:56 EST**。对固定494基线的diff共79个路径、24,234行新增：校准router研究结果归档与blob allowlist；没有改变AGENTS、40模块产品源码或CellSplit四个待修文件。因此下面源码地图仍精确对应494，也适用于此次7b19的相同产品文件；043f仍是另一个研究分支，不能被称作已并入该main。

已追加核读该主线的 `FINAL_RESULT.zh-CN.md`、`final-once/RESULT.json`、原独立复核JSON以及完整只读reviewer源码。本轮实际运行reviewer读取原archive，验证52个成员、51条manifest与全部19,115条保存预测，exit 0；模型执行0次、拟合0次、选择变更0次。本轮没有另行取得历史模型源码的干净checkout证明，报告明确 `local_source_checkout_verified=false`。新回执：`calibrated-router/READBACK-ef27.json`。

固定候选的新任务正确数 **1,564 / 1,902** 达到预定门槛，但旧任务出现 **61次原本正确→错误**，另修正6个旧错误，净少答对55个；协议要求旧任务回退为零，所以 `primary_gate_passed=false`，`adoption=false`，`reward=false`，终测池已消耗。这里程序exit 0表示只读复核一致，不能改写科学失败。终测原准入发生于2026-11-30 23:30:25（纽约时间）；本次main提交保留这一历史失败。

[主结果原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b19b2269f57776d464d0f5364dd601a2765ba2b/qualification/dense-calibrated-router-results-20261201/final-once/RESULT.json) · [冻结、干预与成本说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b19b2269f57776d464d0f5364dd601a2765ba2b/qualification/dense-calibrated-router-results-20261201/FINAL_RESULT.zh-CN.md)

本轮进一步对同一已见保存预测推导并执行完整分区复核：**固定两头输出与原margin时，任意单阈值均无法通过原双门**。零旧回退要求阈值至少12,073,831 Q24，其新正确上限仅239；达到1,522个新正确则至少49次旧回退。全部3,824个不同严格阈值分区直接枚举确认可行分区为0。详见 `calibrated-router/THRESHOLD_FAMILY_PROOF.zh-CN.md` 与JSON核验结果；这是已消耗样本上的机制不可能性结论，不是新候选选择或跨任务不可能性结论。

对后续Cell研究的含义是：有限development集零回退没有推广为独立终测零回退。应把已保存预测用于失败机制分析，先冻结新的保留/路由方法和统计目标，再用新的独立任务/样本检验；该已消耗池只能作为历史已见证据。它约束此候选的持续学习结论，不是对全部Cell架构的不可能性证明。

## 范围与判据

已逐一读取 MODULES.json 对应 40 份 TECHNICAL.md 的当前源码/实现回执章节，检查 39 个注册 Rust 根的头部与模块/API 声明，读取 47 个实际消费者/入口文件的选定调用上下文，并核对 043f 的关键增量。精确路径、读取范围、Git blob 与 SHA-256 在 `module_audit_ef27_reads.json`。这是覆盖全部 40 模块的调用地图，不表示每个实现文件的每一行都已语义审查。

“存在源码”“有非测试调用路径”“选定配置已运行”“独立资格通过”是四个不同命题。下面的“调用”指已在固定源码看见的连接；运行通过与否必须引用另行保存的确切执行回执。registry 的 `production_implementation=false` 是申明等级，不能据此把已有代码、已接入的 daemon 路径或物理适配器判为不存在。

## 49 个 crates、40 个 modules、7 类角色分别是什么

`codex-rs/Cargo.toml` 在此主线明确列出 49 个顶层 `hepta-*` workspace crates；40 modules 是 MODULES.json 的职责/owner 边界，包含应用和 Python 工程控制。CARGO_BINDINGS.json 将其中 48 个顶层 crates 归到正式模块；`hepta-compiled-use` 是当前未列入该映射的实验 scaffold。39 个是直接注册 Rust 主根，另外 10 个并非 10 个新模块：

| 额外顶层 crate | 已声明归属/状态 |
|---|---|
| `hepta-agent-protocol` | `runtime.agentd` |
| `hepta-compiled-use` | `未映射；compiled-use 实验 scaffold` |
| `hepta-matrix-store` | `channel.matrix` |
| `hepta-memory` | `cognitive.store` |
| `hepta-matrix-protocol` | `channel.matrix` |
| `hepta-native-gateway` | `runtime.codex` |
| `hepta-operator-acceptance` | `learning.operator` |
| `hepta-paths` | `platform.types` |
| `hepta-runtime` | `control.runtime` |
| `hepta-shadow-qualification` | `learning.eval` |

另外，3 个 `ext/hepta-*` 扩展、真实 `codex-rs/app-server` 与 apps 内的 Rust/WASM 包不属于上述“49 个顶层 hepta-*”计数。`codex-rs/codex-app-server/README.md` 明确将该计划名绑定至既有 `codex-rs/app-server`，不是第二个App Server。

7 类 PERC/MEM/PRED/CTRL/ACT/VERIFY/LEARN 是研究上的功能角色；它们跨越多个owner模块，不是7个独立crate，也不是必须保留7套权重、7个进程或7维潜空间的结论：

| 功能角色 | 主要实现支撑（多对多） |
|---|---|
| PERC | inference.worker、neuron.runtime、context.compiler；共享编码和观测来源 |
| MEM | cognitive.types/store/read、memory.retrieval/federation、knowledge.graph、compact.engine |
| PRED | neuron.runtime、learning.operator；实际校准结果经learning.eval检验 |
| CTRL | objective.compiler、utility.ndu、intuition.policy、intelligence.control、control.runtime |
| ACT | inference.worker/runtime.codex、automation.taskflow、browser.servo、channel.matrix；最终授权仍属kernel.authority |
| VERIFY | learning.eval、kernel.evidence及不可学习的契约检查；任务VERIFY模型与独立验收者分开 |
| LEARN | learning.ledger/operator/artifacts/plasticity、control.engineering |

推荐“保留”指保留现有owner与核心机制；“重整接口”指把当前散布的调用合并成可测的Cell数据/执行路径；“开发新增”只针对具体缺失能力。下面不是整仓推倒重写建议。

## 基础、权限与执行宿主

| Module / owner / 实际主根 | 已观察到的实现与调用 | 主要未闭合处 | 处理方向 |
|---|---|---|---|
| `platform.types` / `kernel-contracts` / `codex-rs/hepta-types` | 稳定ID、generation、digest、Q32、有界值；runtime status直接构造Generation和wire envelope。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-runtime/src/lib.rs#L192) | 部分目标manifest仍属后续类型扩展；类型/摘要本身不能证明当前owner身份。 | 保留 |
| `platform.wire` / `kernel-contracts` / `codex-rs/hepta-wire` | V1/V2 framing、协商、schema、stream；gateway的WireV2分支实际调用status_wire_v2。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-native-gateway/src/lib.rs#L309) | 新增cell语义/时钟/不确定性schema与选定transport的认证；不要把SHA256当身份认证。 | 保留＋扩展schema |
| `kernel.authority` / `security-authority` / `codex-rs/hepta-contracts` | lease/revocation/final-use owner；native worker在物理turn前调用verified_use.enter。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-infer-worker-host/src/native_app_server.rs#L837) | 选定host的time/frontier、撤销分发和密钥边界需要实际证据；学习者不得产生自己的授权。 | 保留不可学习边界 |
| `kernel.operations` / `durability-kernel` / `codex-rs/hepta-operations` | root已有DurableOperationStore；AgentdOperationsHost::open直接打开它，Automation目标复用DestinationDedupeStore；旧memory生产writer也仍存在。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-agentd/src/operations_host.rs#L85) | 梳理两条有不同宿主的操作路径，统一semantic intent、未知结果恢复、保留/分段策略；不能按旧TECH推断只有内存oracle。 | 保留owner；整理接口/文档 |
| `kernel.evidence` / `qualification-plane` / `codex-rs/hepta-evidence` | qualification SQLite append/query/verify有Agentd control caller；verify重新读取当前trust。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-agentd/src/evidence_host.rs#L181) | 区分验签/链一致性与结果科学正确性；真实独立终态观察、外部current-cut保留仍需落实。 | 保留 |
| `runtime.supervisor` / `runtime-control` / `codex-rs/hepta-supervisor` | supervisord读取fleet、恢复Supervisor并周期tick；签名production grant走独立入口。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-supervisor/src/daemon.rs#L187) | 对目标host做真实失联/重启/撤销/回滚和长期运行资格；不要把细胞参数更新提升为process release权。 | 保留 |
| `runtime.fleet` / `fleet-runtime` / `codex-rs/hepta-fleet` | durable agent registry被Supervisor实际加载；allocation/lease/revocation各有source组件。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-supervisor/src/daemon.rs#L187) | 多host实时容量、过期/分区和权威lease联接要实证；不是细胞间hot-path RPC总线。 | 保留；增加真实容量adapter |
| `runtime.agentd` / `agent-runtime` / `codex-rs/hepta-agentd` | main→run，装配AppServer、memory、automation及显式learning/intelligence hosts；是一个workspace进程的组合入口。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-agentd/src/runtime.rs#L38) | 通用Cell数据流、决策前输入、真实终态、cold load和资源预算需收敛为一条已测路径；043f已大幅增加这些接线。 | 保留进程owner；重整组合接口 |
| `runtime.codex` / `codex-integration` / `codex-rs/codex-app-server`；`codex-rs/hepta-codex-adapter` | 注册别名codex-app-server映射真实app-server；native AppServerModelDriver调用adapt_request、durable dispatch、final-use再执行既有turn。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-infer-worker-host/src/native_app_server.rs#L670) | 仍是外部模型/复杂任务慢路径；需测真实provider、unknown恢复和完整输入/终态对应，不能宣称已被cell完全替代。 | 保留慢路径与边界 |
| `auth.authbus` / `identity-access` / `codex-rs/hepta-authbus`；`codex-rs/hepta-authbus-p1-3-qualification` | 签名文本入口调用authenticate；policy/quota/trust/recovery有独立owner；Bao adapter有AuthBus组合入口。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-agentd/src/authbus_ingress.rs#L165) | 部署trust/time/checkpoint和quota/effect一致性；role或模型confidence不得充当权限。 | 保留 |
| `secrets.heptabao` / `secrets-platform` / `external/HeptaBao`；`codex-rs/hepta-bao-adapter` | 本仓有exact-version KV HTTPS消费与metadata lease lifecycle；consume_kv_v2_with_authbus接收独立final-use输入。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-bao-adapter/src/https_consumer.rs#L233) | 本轮未找到已选非测试业务宿主；动态secret issue/renew/revoke网络路径及外部服务pin资格不能由metadata状态替代。 | 保留；补具体provider/consumer |
| `inference.control` / `inference-platform` / `codex-rs/hepta-infer-core`；`codex-rs/hepta-inferd` | DurableInferenceControl被native worker真实reserve/settle；重开未知请求走reconcile，不再dispatch。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-infer-worker-host/src/native_run_control.rs#L109) | 长期journal/容量测量、经济配额与硬件容量需统一；shared encoder请求不能遗漏队列/失败费用。 | 保留；扩展批次/成本接口 |
| `inference.worker` / `inference-platform` / `codex-rs/hepta-infer-worker-host` | native AppServer执行路径、local model driver和run_neuron_features是不同实现面。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-infer-worker-host/src/model_worker.rs#L600) | 模型/device真实driver与驻留/复制成本需按具体backend验证；043f增加实际终态采集和operator runtime。 | 保留；扩展共享encoder与cell批次 |

## 目标、认知与记忆

| Module / owner / 实际主根 | 已观察到的实现与调用 | 主要未闭合处 | 处理方向 |
|---|---|---|---|
| `objective.compiler` / `intelligence-platform` / `codex-rs/hepta-objective` | Agentd owner port调用admit_and_compile_objective_v1；目标semantic admission、run journal由现有owner持有。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-agentd/src/intelligence_product.rs#L357) | 目标与观测/噪声分离；追加多任务量纲、延迟反馈和利益冲突实验，而非让奖励拟合改写硬约束。 | 保留 |
| `utility.ndu` / `intelligence-platform` / `codex-rs/hepta-ndu` | 真实Agentd owner port与control planner调用evaluate_candidates_with_policy；Q32和f64 shadow regression分开。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-control-plane/src/planner_ndu.rs#L142) | 生产stochastic coefficient/owner、识别性、稳定性和目标效用改善未由数值例程自动闭合。 | 保留算法核心；补模型/证据adapter |
| `neuron.runtime` / `learning-platform` / `codex-rs/hepta-neuron` | main已有Q24 temporal、shared encoder、cell head与journal；AgentdNeuronOwner::tick调用真实inference-control adapter。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-agentd/src/neuron_runtime.rs#L40) | main该owner构造不自动挂daemon；043f新增CellStateOwner/queue/readout/ridge/训练恢复。仍需证明任务相关的分工收益及端到端成本。 | 重点重整Cell接口；保留现有机制 |
| `intuition.policy` / `intelligence-platform` / `codex-rs/hepta-intuition` | Agentd owner port实际decide_calibrated_v2；独立production policy host可准备/提交学习Decision。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-agentd/src/intelligence_product.rs#L476) | 校准、OOD、候选完整性由真实数据owner供给；“可验证签名”不是“概率校准”。 | 保留；补闭环校准/拒答策略 |
| `prompt.registry` / `intelligence-platform` / `codex-rs/hepta-prompt-registry` | main已有DurablePromptRegistry，AgentdState启动open_state_dirs；不是只有内存表。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-agentd/src/prompt_runtime.rs#L538) | 策略输入来源与撤销必须保持owner-current；学习改善prompt的效果需真实任务检验。 | 保留 |
| `prompt.optimizer` / `intelligence-platform` / `codex-rs/hepta-prompt-optimizer` | Agentd prompt owner enumerate→compile_and_stage；intelligence prompt pipeline重新exercise portfolio。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-intelligence/src/prompt_pipeline.rs#L283) | 保持heuristic声明、计入token/延迟/干扰；针对cell系统应成为可选慢路径而非每tick重做。 | 保留；按使用频率改接口 |
| `context.compiler` / `intelligence-platform` / `codex-rs/hepta-context-compiler` | compile_v2→record_serialization→build_attachment实际在prompt pipeline调用；Agentd把prompt host安装至AppServer。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-intelligence/src/prompt_pipeline.rs#L368) | 具体tokenizer/serializer/provider证据依赖选定adapter；扩展cell数值/跨模态上下文时避免全部转成prompt文本。 | 保留；增加typed-data路径 |
| `intelligence.control` / `intelligence-platform` / `codex-rs/hepta-intelligence` | AgentdIntelligenceProductRunner经owner pool调用prepare_intelligence_run；目标、utility、intuition等owner有具体adapter。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-agentd/src/intelligence_product_runner.rs#L163) | 统一普通输入→实际cell预测→action→终态→数据集，避免平行reference facade被当作生产闭环；043f为主要增量位置。 | 保留authoritative ports；重整数据流 |
| `cognitive.types` / `cognitive-platform` / `codex-rs/hepta-cognitive-types` | Memory/HNMF、modality、recall、replay类型与严格wire存在；durable cut投影和read请求使用现有cognitive contracts。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-cognitive-types/src/lib.rs#L8) | 旧MemoryRecord/RecallPacket与canonical MemoryEvent桥接仍需逐caller迁移；不能仅换类型名宣称 provenance 等价。 | 保留；显式版本迁移 |
| `cognitive.store` / `cognitive-platform` / `codex-rs/hepta-cognitive-store` | hepta-cognitive-store是canonical facade，物理唯一owner仍为hepta-memory::CognitiveStore SQLite；Agentd open_with_recovery接入。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-cognitive-store/src/durable.rs#L1) | 长期压缩/删除、备份抹除、derived model撤销各自证明；043f补current-cut host与共享源consumer。 | 保留单写者；补独立current-cut |
| `cognitive.read` / `cognitive-platform` / `codex-rs/hepta-cognitive-read` | Agentd从durable cut调用read_ids，ID/revision/content绑定后交context；模型最终使用还需current revalidation。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-agentd/src/cognitive_context_core.rs#L151) | 跨进程时延、freshness和canonical来源桥接；记忆回读的效用应与固定摘要基线比较。 | 保留；扩展有预算回读 |
| `memory.retrieval` / `cognitive-platform` / `codex-rs/hepta-memory-retrieval` | SQLite owner adapter实际调用recall_generated_with_engram；候选source、settling、assignment已有实现。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-memory/src/cognitive_retrieval_adapter.rs#L157) | Vector生成器的真实encoder/index、learned ranker propensity/未来效能与大库成本仍须测；不是“没有记忆”。 | 保留；新增真实Vector generator |
| `memory.federation` / `cognitive-platform` / `codex-rs/hepta-memory-federation` | AvailableFederatedV2→retrieve_product_federated→execute_once，现有Memory extension可消费。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-memory/src/cognitive_runtime.rs#L755) | 同机owner布局与真正跨host认证传输/一致frontier是不同能力；需按选定部署验证。 | 保留；扩展跨host adapter |
| `knowledge.graph` / `knowledge-graph` / `codex-rs/hepta-kg` | memory SQLite维护projection/publication，GraphOneHop实际调用query_relations；prompt因子关系也复用同一graph语义。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-memory/src/cognitive_retrieval.rs#L903) | 保持projection可重建；关系置信/因果增益不能凭图边存在推定；增量算法是否优于全重建需测。 | 保留 |
| `compact.engine` / `cognitive-platform` / `codex-rs/hepta-compact-engine` | compact/build_qualified_candidate/prove_compaction提供有界checkpoint和删除感知保真检验。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-compact-engine/src/lib.rs#L56) | 本轮非测试跨crate扫描未发现实际product consumer；尚需owner publication/reload、replay调度与长期能力保留实验。 | 开发新增生产consolidation路径 |

## 学习闭环

| Module / owner / 实际主根 | 已观察到的实现与调用 | 主要未闭合处 | 处理方向 |
|---|---|---|---|
| `learning.ledger` / `learning-platform` / `codex-rs/hepta-learning-ledger` | LedgerWriter持久Decision/Outcome/Credit；Agentd shared-terminal runtime有真实append调用。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs#L295) | 043f新增输入reservation和reserved decision/outcome以锁定决策前事实；信用可识别性与独立终态不是日志完整性本身。 | 保留；补真实反馈/输入绑定 |
| `learning.operator` / `learning-platform` / `codex-rs/hepta-bellman-operator` | 不仅build_targets：tabular/world-model learner、persisted loader、terminal fitting都存在；cognitive ranker实际predict。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-agentd/src/cognitive_ranker.rs#L407) | 神经/tensor learner应由tabular基线不足来决定；新任务迁移、保持、真实action反馈仍要证据。 | 保留简单基线；按失败新增模型 |
| `learning.eval` / `learning-platform` / `codex-rs/hepta-intelligence-eval` | Agentd实际decide_with_signed_evidence_v2；temporal holdout、sequential与fenced owner都有source。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-agentd/src/intelligence_evaluation.rs#L124) | VERIFY预测器与独立final holdout必须分工；真实未来任务、预算、删改/泄漏检测和outer-search成本全计入。 | 保留独立验证；补实验接线 |
| `learning.artifacts` / `learning-platform` / `codex-rs/hepta-learning-artifacts` | immutable registry/payload/publication/revocation；ranker current-view重新校验再predict；iteration ledger记录受治理状态机。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-agentd/src/cognitive_ranker.rs#L355) | 同一artifact完整cold load、withdraw/reload与训练源lineage；iteration bookkeeping不等于会改进自己的改进器。 | 保留；扩展cell bundle加载 |
| `learning.plasticity` / `learning-platform` / `codex-rs/hepta-plasticity` | parameter/topology候选与durable registry存在；Agentd真实调用authenticated proposer，runtime另持FinalUse执行。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-agentd/src/plasticity_host.rs#L761) | 科学缺口是有效更新/分化准则与真实split/merge收益；工程还需精确plan+handoff恢复绑定（本轮另有候选修复）。 | 保留提案/执行分界；补有益规则 |

## 通道、界面与控制

| Module / owner / 实际主根 | 已观察到的实现与调用 | 主要未闭合处 | 处理方向 |
|---|---|---|---|
| `automation.taskflow` / `automation-platform` / `codex-rs/hepta-automation` | Agentd scheduler与durablequeue已接；configured effect host实际execute_authorized_taskflow_effect。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-agentd/src/automation_effect_host.rs#L258) | 时区profile、provider真实终态、多scheduler/长期存储资格；不要继续照旧dossier写“没有effect host”。 | 保留 |
| `channel.matrix` / `channels-platform` / `codex-rs/hepta-matrix-sdk`；`codex-rs/hepta-matrixd` | matrixd main→runner→MatrixDurableStore/FinalUseBroker→Agentd bridge→MatrixRuntime。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-matrixd/src/runner.rs#L70) | 实际homeserver/device、加密、断联/恢复/撤销需要部署证据；只作为交互transport。 | 保留adapter |
| `browser.servo` / `browser-platform` / `apps/hepta-browser`；`third_party/servo-patches` | 非测试hepta-agentd-browser CLI→BrowserServoPort→Node service→subprocess worker路径存在。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-agentd/src/bin/hepta-agentd-browser.rs#L120) | 选定Servo worker可执行物、真实WebView/render loop和Linux隔离资格仍需具体artifact；不再把“没有caller”列作源码缺口。 | 保留边界；开发/资格真实worker |
| `ui.control` / `ui-platform` / `apps/hepta-control-ui` | JS客户端之外，已有Rust shared core和WASM app::start、同源HTTP transport；不只是意图结构。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/apps/hepta-control-ui/rust/web/src/app.rs#L158) | 具体打包/服务host、真实认证和可访问性E2E；不要为cell机制研究重写UI。 | 保留；补产品E2E |
| `ui.native` / `ui-platform` / `apps/hepta-native` | NativeShellRuntime调用注入backend/platform/updater，保留indeterminate与terminal差异。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/apps/hepta-native/src/shell-runtime.js#L174) | 仍需具体OS permission/signing/updater与打包宿主；注入adapter接口不等于OS能力已经实测。 | 开发新增具体OS adapter |
| `control.runtime` / `runtime-control` / `codex-rs/hepta-control-plane` | hepta-runtime status图真实start_all/dispatch_once；control-plane有planner/CNS/topology/fenced state handoff。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-runtime/src/organs.rs#L205) | 当前status图不是七角色的认知消息图；需typed numerical message、年龄/背压/因果序、状态迁移与全成本观测。 | 保留内核；重点重整Cell执行接口 |
| `control.engineering` / `developer-productivity` / `tools/hepta-engineering-control` | Python EngineeringControlProduct与SQLite/worker/integration协调器、CI product_gate实际调用链存在。 [源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/tools/hepta-engineering-control/control_engineering_v2/product_gate.py#L301) | CI receipt明确independentlyObservedCompletion=false；自适应改进器需改变proposal policy并在新任务胜过独立搜索。 | 保留工程owner；新增可评估改进器 |

## 文档与源码不一致：审计时必须修正的六处读法

1. **operations**：TECH强调旧memory durable writer，但root lib已有SQLite `DurableOperationStore`、AgentdOperationsHost和Automation dedupe consumer；需要统一来源地图，不能把其中一条路径抹掉。
2. **prompt registry/optimizer/context**：旧dossier称durable publication和真实consumer仍缺；main已有durable registry、Agentd state open、prompt host安装到AppServer。实际效果及端到端测量仍须另证，但不再是纯source缺失。[源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/app-server/src/extensions.rs#L177)
3. **automation external effect**：main已具备配置文件驱动的host、HTTP driver与真实dispatch调用；旧“没有product caller”需收窄为目标host/真实终态资格未证。[源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-agentd/src/runtime.rs#L240)
4. **browser**：非测试Rust CLI与Node service已经连接；“尚无qualified current-pin Servo worker”仍是不同且有效的缺口。
5. **UI**：ui.control不只有JS协议骨架；存在Rust shared core/WASM app/同源HTTP transport。部署与OS宿主仍不能由这些文件证明。
6. **neuron**：main的AgentdNeuronOwner源码明确说构造并不自动激活daemon；但043f已增加实际cell producer与registered software执行链，不能把main旧章的缺口无条件复制到043f。

## 已审 043f 分支增量如何改变地图

同main对比，`docs/modules/**` 零改动；相关 `codex-rs/*/src` 差异有305个文件、64,321行新增、202行删除（包括测试）。因此旧40模块文档不足以描述该分支。含包内文档/测试等的目录差异计数为：agentd114、neuron138、infer-worker-host41、learning-ledger36、supervisor8、automation7、contracts6、memory5、bellman-operator1；App Server与client亦有改动。文件数/行数只描述差异规模，不是能力指标。

分支关键增加的是 CellDefinition/Scope/StateOwner、先持久admit再dispatch、原operation读回、队列费用恢复、typed representation、shared-encoder/head学习、cold start、输入reservation与实际software outcome。`CellDecisionReceiptV1` 的representation是共享不可变Arc数值，selected candidate仍是advisory，effect不由receipt自行授权。[源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8c728bf784c878dd2e7fea5cd66fe2508d843331/codex-rs/hepta-neuron/src/cell_types.rs#L158)

`registered_software_runtime`从真实policy observation构造action，要求当前选定calibration，预留既有owner worker slot，记录原grant，用kernel final-use在原daemon/run fences内spawn，真实wait后记录Outcome和feedback route；这已超出“七个名字互传ACK”。但这是显式配置的有限程序执行路径，未证明任意外部任务、七角色联合优势、通用自主学习或真正RSI。[源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8c728bf784c878dd2e7fea5cd66fe2508d843331/codex-rs/hepta-agentd/src/registered_software_runtime.rs#L24)

同一分支的invocation构造改用既有bounded owner pool；timeout后保留原worker permit，避免把超时但还在运行的任务当成释放容量。registered software要求原canonical producer、policy/observation owner全部已附加。[源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8c728bf784c878dd2e7fea5cd66fe2508d843331/codex-rs/hepta-agentd/src/intelligence_product_runner.rs#L6)

CellSplit journal/handoff身份绑定与generation overflow的两项缺陷在main与已核integration版本并未靠上述新增关闭。本轮另行准备的V2修复和red/green验证应作为独立correctness候选，不能反向改变旧科学实验的证据等级。

## 架构决策：保持哪些边界，集中改什么

**保持单写者、身份/版本、持久因果事实、撤销、独立评价与最终效果授权。** 这些边界给自适应系统提供可回放和可纠错的基础，并不妨碍数值模型、细胞数量和连接图变化。授权边界不是可训练的“抑制细胞”。

**集中重整三处接口。** 第一，PERC/MEM/PRED/CTRL之间传递有encoder/profile/source/time/uncertainty绑定的实际数值或证据，不能只传摘要ACK；第二，把Cell的admit→infer→commit→readback、queue age、取消/截止、故障隔离统一到一个有明确owner的异步执行面；第三，统一训练数据预留、候选生成、冻结、cold load、独立holdout、受治理选择、真实终态回流，防止几十个profile分别“闭环”却没有一条跨owner产品链。

**以任务决定分化数。** 一套共同的生命周期/持久化契约可以支持多个实现模板。共享不可变encoder＋小读出与局部时序状态，是当前源码最自然的起点；要把角色数、实例数、参数组数和表示维数分别实验。新细胞类型应因可观测的条件收益、干扰降低或失效隔离收益而加入，而不是为凑生物类比。

**RSI最小实证单位是“改进器变强”。** 固定初始求解器与预算，比较旧/新提案策略在未用于策略选择的新任务族上的净改进；必须与独立实现的普通adaptive search比较，计入外层搜索、被拒候选、真实编码/模型/存储费用与失败。单次训练改善、三代结构变化或账本自循环均不足以证明这一命题。

本附录建议下一轮用已有owner和已审043f执行链做同一固定候选的native/cold-recovery/failure/效能实验，而不是再建一套40模块平行框架。先关闭可复现的correctness缺陷，再用反例、强基线与新任务淘汰没有收益的分化/学习规则。
