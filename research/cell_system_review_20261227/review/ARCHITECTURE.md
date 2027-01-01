# Hepta framework、HIA 与计算资源审计（2026-12-27）

冻结主线：`0de78184cdf6892155b0ca6e9b15789409c3c99c`。本分工精读架构规范、Cell 与 Agentd 接线、proposal/split/recovery 和 HIA/云资源证据；它不是全仓每一行安全审计，也未重跑完整 Rust workspace。

## 1. 架构判断

应保留现有 Agentd、inference worker、OrganHost、TaskFlow 持久运行、artifact/learning owners；需要集中补齐可训练计算与真实 owner 接线，而非重新创建一套调度器、数据 owner 或每细胞独立进程。

主线 `docs/DEVELOPMENT.md:220–340` 已正确选定：backend-neutral DecisionCell；共享不可变基座 + organ adapter + cell adapter/head；有界状态；稀疏激活；细胞/器官/基座分速更新；现有 TaskFlow 逐步承担 Neural Circuit。`docs/learning/NEURAL_BIOMIMICRY_SPEC.md:15–225` 进一步区分预测分布和真实行为策略、精度/容量/观测瓶颈、有限复合误差以及消息预算。这些设计适应功能仿生，不要求将全部基础设施推倒重写。

需要完成五层接口的一致实现：数值 kernel（包括 HCSN/GRU/仿射头）→ Cell 参数与状态 → circuit 路由/终止/通信 → organ 目标及外部结果 → candidate 训练、独立评价、部署与回滚。职责标签、计算模板、存储所有者和 OS 进程不能互相替代。

## 2. 实际可复用机制

| 已有机制 | 本轮源码核对 | 实际边界 |
|---|---|---|
| 共用编码器 | `hepta-neuron/src/shared_encoder.rs:202–226` 一次 driver forward，特征通过 `Arc<[i64]>` 共享给多个 Cell | 只保证此 owner 的一次调用/内存共享；输入不同不可假定 embedding 可共享；不是端到端零复制性能证明 |
| 通用 Cell | `hepta-neuron/src/cell.rs:20–151,171–311` prepare/infer/decision/owner commit，检查源、generation、完整候选、deadline/队列/驻留/分配/检查点预算 | 实际为有限状态及校准策略；核心执行仍是 Rust；策略当前确定性 one-hot |
| 权重/状态分离 | `CellDefinitionV1`、`CellOwnerSnapshotV1`、`CellInferenceAdmissionV1` 绑定模型/编码器/权重/状态/意图 | 这是可恢复执行地基，不等于模型有学习效果 |
| 原生 worker 接线 | `hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs` 与 `sequence_reader_host_v2.rs` 将 Cell pending 绑定到真实序列推理/host queue | 恢复必须复用原意图，不重跑过去选择；是后续 HIA kernel 应接入的既有 seam |
| 三因子候选 | `hepta-plasticity/src/generator_v3.rs:188–263` eligibility×modulator×learning_rate×scale，每次独立 Q32 向零截断；保留 no-change、trust region、去重 | 候选生成与真实 outcome/training/deployment 尚分层；只能宣称所声明搜索类内完整 |
| Split/migration | `hepta-runtime/CELL_SPLIT_MIGRATION.md` 和 `cell_split.rs` 记录完整父状态、plan/handoff、严格后继generation、事务式journal/quarantine/rollback | 不训练、不选择、不发布 topology；Unix directory durability 有明确平台/设备前提 |
| 接受的拓扑执行 | `hepta-runtime/src/topology_execution.rs:1–7,52–99,164+` 复核 successor host/route 与 migration handoff | Plasticity 仍 proposal-only；真实迁移必须由现有 runtime owner 完成 |
| 自迭代账本 | `hepta-learning-artifacts/SELF_ITERATION_RUNTIME.md` 的候选、外部评价/选择事件和重放 | 账本本身不执行学习/评价，不构成 RSI 成功 |

上述路径前缀均为 `codex-rs/`。

## 3. 两个仍在主线的关键接线缺口

### 3.1 ObjectiveStart 的 canonical provider 未完成

`hepta-agentd/src/config.rs:220–221` 默认 runner/provider 都为 `None`。`main.rs:116–132` 的 authority flags 只安装 `with_intelligence_product_runner`。全 `codex-rs` 本轮搜索发现 `with_intelligence_invocation_provider` 只在 `config.rs:552` 定义，且未发现 `impl AgentdIntelligenceInvocationProviderV1 for ...`。

`runtime.rs:111–119` 有将已提供的 runner/provider 装入 state 的接线，`state.rs:637–638` 同时要求两者才启用 canonical intelligence。`state.rs:657–672` 对半组合返回 `canonical_composition_required`。因此应补真实 host-owned provider：从 objective/source/model/Memory/NDU/Intuition/learning owners 取得当前材料，经 `intelligence_ingress.rs:57–118` 校验，再走原 ObjectiveStart。不能用调用者自填摘要或测试 owner 替代真实输入，也不应删除此拒绝逻辑。

这是代码与输入所有者的组合缺口；无法靠新增 enum 或一份 JSON profile 闭合。

### 3.2 Plasticity owner 存在，实际学习 producer 未接自动运行入口

`main.rs:163–181` 和 `runtime.rs:98–99` 可从冻结 descriptor 构造长生命周期 owner；`plasticity_runtime.rs:1–6,78–116,269–335` 有有界 channel 和 parameter/topology proposal。`plasticity_learning_producer.rs` 是有价值的非测试 façade。

但本轮全 Agentd 源码搜索 `submit_parameter_plasticity_v1`：除 `state.rs:245` 定义外，调用只出现在 `plasticity_runtime_lifetime_tests.rs:989,1065`；`submit_topology_plasticity_v1` 除 `state.rs:262` 定义外也只有同一测试文件的 `1000,1076` 两处调用。`AgentdLearningPlasticityProducerV1` 的存在不等于真实任务 outcome 已自动进入 generator。下一步必须记录同一任务的 outcome → credit → immutable candidate → evaluator → selected bundle → next-use → rollback，并保留无更新路径。

## 4. 七类职责与主线 11 角色仍需显式版本化适配

`hepta-types/src/cell_role.rs:24–38` 明确有 11 个角色，文件开头声明其为 authority-free description layer；`CellDefinitionV2` 的角色/能力描述不改变旧 topology digest。`hepta-neuron/src/cell_types.rs:48–61` 的执行 `CellDefinitionV1` 仍没有角色字段。

本轮对 neuron、agentd、infer-worker-host、runtime、intelligence 的 `.rs` 搜索未找到 `CellDefinitionV2` 或 `CellRoleV1` 消费。这不表示 role types 无用，而是需要一个有版本的 binding，连起：七职责研究 family → 11角色之一或组合 → 精确 kernel/weights/state ABI → owner → 该职责真正评价指标。旧 V1 持久记录和回放语义应保留。

CTRL 可覆盖 Value/Decision/Planner/Router；Communication 是跨职责机制；VERIFY 中的可训练 critic 必须与独立评价 owner 区分。七类是工程职责分解，不是七个生物学唯一细胞类型、七套完整 LLM 或七个必须独立运行的 OS 服务。

## 5. HIA 现状与建议顺序

本轮 `h_hia_describe(manifest)` 成功，catalog `61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8`，backend `hia-backend-v1`，与主线保留的 HCSN runtime manifest 一致。

`tools/hcsn/hia_q30_boundary_20261222/README.md` 保留真实 HIA direct x86-64 ELF：402 frozen cases，7×4096=28,672 native state updates。它是盒约束 Q30 boundary relaxation；指数系数在宿主预计算，kernel 不做 exp/浮点、完整 HCSN 或训练。原 full native refinement 因 `int.mul.checked` 超出验证器 Safe Core 而 unsupported；不能将 finite tests 写成全输入机器证明。

主线当前没有上一轮 `tools/cells/hia_plasticity_q32_20261226` 或 `research/cell_system_audit_20261226`。研究分支/本地 scratch 的实际 Q32 产物必须单独固定其 commit、source、image、运行/数学/机器证明范围，再与主线 generator 逐步舍入语义对照。不要把分支研究算成已在 main 启用。

优先迁移：已有精确 Q32 三因子/CellHead 内核 → 批量与缓冲区 ABI → 相同请求的 worker 接入 → checked state/weight publication → float/特殊函数及 JVP/VJP。先保证同源同输入语义，再用同任务、同质量、完整 encoder/training/evaluation/IPC/recovery 成本衡量 HIA 收益。HIA 编译器无法补回观测瓶颈、缺失 credit 或统计外推。

## 6. 本分工已修复并验证的主线缺陷

仅修改 `qa/meta-network-scale/scale_matrix.py` 与 `test_scale_matrix.py`。原验证器会接受 `size=True`、各 metric 的 NaN/Infinity/字符串/布尔，以及负资源；非 object 根 JSON 会抛 AttributeError。

修复添加严格整数 size、有限数值、非负资源、整数 bytes/count、根对象校验；保留 signed utility、小数时间/throughput 和任意精确整数（含 `10**1000`，不先转 float）；CLI 对 malformed JSON/数字解析异常返回 1 并提供清楚消息。

同一 16-test 套件先对原 main 运行：75 failed subtests、5 errors；修复后 16 tests 全部通过。`git diff --check` 通过。生产差异 +20/-3，测试 +142。日志：`/tmp/hepta-cell-222d/qa-before.log`、`qa-validation.log`。根 agent 已将主线修复推至 `5856de889c00228937033eb31539485e67934990`；格式化与完整提交记录由根 agent 汇总。

这修复评价数据形状的正确性，不把 evidence=true 变成已真实发生的独立实验。

## 7. 资源发现与 T4 独立执行结果

本轮 `h_host_list/effective_config` 只列本地 host aliases；它们并不枚举由 compute router 管理的云账户。main、ai395、rog 真实 SSH 健康检查成功。官方 compute 入口已按仓库已有记录定位到 ROG 的 `hepta-compute`，当前 launcher 指向 v23-readiness-diagnostics；未读取凭据或接管已有 runtime。

10:24:01 UTC（纽约05:24）新只读 evaluate：Kaggle 三账户 HTTP_ERROR；Colab qiqian 有一个现有 runtime，要求显式绑定；sunfo ACCOUNT_OR_REQUEST_BUSY；tomas authenticated、active_runtime=0、CPU ready。随后冻结 T4 v2 源码从 `42a5717d4c79f04160998724c8efb3b3eb366475` 提取并核对，37,997 bytes，SHA256 `800c5ef0f446a52ea8507bcef0d906df9c93dd4faa4d0a042109ed95e977ef6a`。上传同字节至本任务独立目录。

10:28:09 UTC 的官方 plan 重验时 tomas 已被占用，返回 `NO_READY_ACCOUNT / ACCOUNT_OR_REQUEST_BUSY`。原 H job 已确认 failed/exit2、完整 stdout/stderr；该原 request 未发 execute。这是两次观察间资源变化，不是科学实验失败。`/tmp/hepta-cell-222d/cloud-evidence/` 保存本轮原观察与上传身份，保留本次竞争失败。

历史主线已有另一 HCSN cloud_v2/cloud_v3 实际 Colab 执行和 collect/release，因此“没有 Colab 接入”的说法不准确；历史成功同样不能保证本轮分配。

后续 10:30:12 UTC 只读重验发现另一账户 CPU ready、active_runtime=0。以全新 request `cell222d-t4v2-sunfo-20261227` 显式 plan 后，只提交一次 execute，源码保持逐字节不变。10:35:47 UTC（纽约05:35:47）官方 collect 返回 `COLLECTED`、compute succeeded、cloud execution stopped；owned runtime/kernel 均已 `released`，allocation、kernel、run、release 提交各 1 次，缺失产物 0。所有动作均经现有 HeptaRuntime compute router。

云端 child exit0、无 timeout，96 fits、9,216 native scalar calls、18,432 条 durable intent/return journal，reference mismatch 0。CPU29.098429s、wall96.922677s。原产物1,069,870 bytes，SHA256 `0157fd8e4449fcccf954c4af6d24c5108a93f9bdb93f849237671b0ff8452290`；17 个 transfer chunks 与整体 hash 在本地重新验证。独立 local replay 与云端所有 scientific values、输入 worlds、training curves、96fits、native trace 完全一致；13/13 comparison checks 通过。只排除时钟/耗时和已独立验证的 journal bytes/hash，不排除任何不利结果。

结果：recursive 对 fixed discount 13胜11负，对 shared broadcast 24胜0负，对 unit credit 0胜24负。不能据此宣称 recursive credit 已优于简单强基线。此实验 forward/gradient 仍为 Python binary64，HIA 执行标量 Q32 update；没有新增真实任务族、生产 Agentd acknowledgement、adoption/next-use 或 RSI 证明。详细生命周期、资源与比较结果见 `cloud-evidence/CLOUD_REPLICATION_REPORT.md`、`OWNED_COLAB_RECEIPT.json` 和 `LOCAL_CLOUD_COMPARISON.json`。

## 8. 下一阶段的具体出口

1. 将七 family/11 role/kernel/owner 映射作为一个版本化适配，并在既有 Cell 执行入口验证身份，不改旧 journal 的意义。
2. 给 ObjectiveStart 组合真实 provider，至少一个只读任务贯穿来源、编码、Cell、选择、独立终端观测、重复请求恢复。
3. 在现有 generator 的精确 Q32 语义上部署已核验 HIA 数值核；不再新增另一套独立三因子 toy。
4. 接真实 outcome 到 learning producer，固定候选空间、评估数据、预算与 retention，记录所有失败和 no-change。
5. 先验证多代参数改进，再放开 split/merge/rewire；参数、状态、路由三者的联合回滚是每次结构试验的前置功能要求。
6. 用未来任务、跨任务族、真实 tool outcomes、成本和强基线验证“递归改进”。无限/全面超越现有 agent 不是任何单个小型合成任务可推出的结果。

上述建议按既有 ownership 开发，不新增全局调度器或让 learned model 修改自己的评价标准。
