# 普通运行入口与七类合同：源码接线审计

本记录固定于 `a48e3d430ce4794c990f2c21802226f1ada54ad0`。它是只读源码审计与下一阶段实现设计；没有启动 daemon、重跑旧软件、运行模型或增加科学样本。逐文件 Git blob 与 SHA-256 见 `SOURCE-PINS.json`。

## 已存在的普通执行路径

普通二进制 `hepta-agentd/src/main.rs` 由环境和明确 CLI 参数建立 `AgentdConfig`，最后进入 `run(config, arg0_paths)`。现有 main 可建立签名 intelligence authority runner 和 plasticity bootstrap，但没有把本轮 imported-count owner、count worker 或 registered-software invocation provider 完整配置成普通 CLI 运行实例。

真实产品入口已经存在，不需要新增可注入权利的请求方法：

1. `AgentdClient::objective_start` 发送已有 ObjectiveStart；`state_control.rs` 分派给 `ObjectiveRuntimeHost::submit`。
2. `objective_runtime.rs` 验真实 AuthBus/current generation，持久化并回读 RunStart，再核当前信任；仅此边界能建立原 objective observation。
3. `state.rs::start_canonical_intelligence` 先后重验 RunStart，通过配置中的 host-owned `AgentdIntelligenceInvocationProviderV1::build` 获取具体 owner 输入。请求不能提供模型、策略、trust、七 owner profiles 或 ledger predecessor。
4. 原 predecision capture、canonical runner、authenticated intuition policy commit 和 cell-learning observation 保留各自原件。只有 canonical Ready 且 host 明确配置 registered software 时，才进入实际软件执行。
5. `registered_software_runtime.rs` 使用实际 Decision/qualification，stage 真实进程，预留受限 worker，再由独立 FinalUse grant、claim 和 dispatch witness 准入。原 run/cancel/deadline/generation 在 effect 边界继续检查，`mark_dispatched` 发生在启动前。
6. 实际 terminal 被确认后，`RegisteredSoftwareOutcomeOwnerV1` 把完整 semantic/program/signed relation 写入真实 CurrentCut Memory，由原 Observer 和 learning ledger 记录真实 Outcome，保存 feedback route。
7. `host.feedback.consume_original` 位于这个已确认 Outcome 后。失败保留原 Outcome 和 `retry_execution=false`。目前此字段是具体 `ObservedGoalErrorFeedbackConsumerV1`，尚没有本轮 count 分支。

Unknown 原进程结果保存在 Memory，当前路径不凭空生成 binary Outcome 或训练标签。Effect lease 到期不能抹去历史事实；新 effect 和新 ModelUpdate 仍需自己的当前许可。

## canonical 七 owner 的真实调用图

```mermaid
flowchart TD
  A["AuthBus + durable RunStart"] --> B["Host invocation provider"]
  B --> C["objective.compiler"]
  C --> D["utility.ndu"]
  D --> E["neuron.runtime: sparse_tick"]
  E --> F["prompt.optimizer"]
  F --> G["intuition.policy"]
  G --> H{"实际选择结果"}
  H -->|Selected| I["context.compiler"]
  I --> J["learning.eval"]
  H -->|Abstain / SlowPath| K["保存 terminal receipt"]
  J --> L["全部 owner 再验 + run admission"]
  L --> M["独立 FinalUse + 实际执行"]
```

`hepta-intelligence/src/canonical.rs` 明确固定这七个 owner ID；每个 stage 前后和最终交接都检查 snapshot、owner generation/key/authority/revocation。所有组合回执本身为 DENY_ALL，外部 effect 必须另过 FinalUse。

| Owner | 当前 `AgentdOwnerPortsV1` 实际调用 | 审计边界 |
| --- | --- | --- |
| objective.compiler | `admit_and_compile_objective_v1` | 编译目标和约束 |
| utility.ndu | `evaluate_candidates_with_policy` | 目标绑定的候选效用 |
| neuron.runtime | `sparse_tick(config, tick, previous)` | 当前这里不是新 HCSN capsule，也不是新的 count Memory |
| prompt.optimizer | `optimize` | 有界 prompt portfolio |
| intuition.policy | `decide_calibrated_v2` | 实际选择、正 propensity、Abstain/SlowPath |
| context.compiler | `compile` | 绑定实际 run snapshot 的 context |
| learning.eval | 已准入 session 的 `evaluate` | 实际 selected candidate，签名 evaluation/readiness 的原有区分 |

这些是七个 owner-stage 合同；代码没有据此证明七类生物功能细胞已经共同运行或产生系统收益。

## 七功能 lineage 是另一套合同

`scripts/hepta_cells/population.py` 的准确固定集合是 `PERC, MEM, PRED, CTRL, VERIFY, ACT, LEARN`。`POPULATION.md` 把 kernel、计算模板、功能 lineage、Circuit/Organ 分开。

| Lineage | 初始真实实现类型 | 默认局部更新 |
| --- | --- | --- |
| PERC | shared semantic features + private head | 冻结 |
| MEM | shared semantic association/ranking head | private head |
| PRED | temporal GRU + prediction head；可选已实现 diagonal recurrence | kernel + heads |
| CTRL | temporal policy/decision component | 冻结 |
| VERIFY | semantic assessment head + deterministic checks | 冻结 |
| ACT | temporal skill component + 独立 host tool capability | 冻结 |
| LEARN | deterministic ToolCell workflow | 冻结；请求独立评估 |

默认最多两个 plastic logical Cells，显式配置可为零至三个。HCSN 仍在 admitted registry 之外，是 PRED 的研究 kernel；EVAL 是独立评估 authority。构造人口、执行七个函数、更新计数字段或注册 ToolCell 均不提供完整任务 runner、独立评价或 native adoption 权限。

```mermaid
flowchart TD
  A["Host 固定 PopulationPlan"] --> B["CellOwner / PopulationPolicy"]
  B --> C["Semantic: PERC · MEM · VERIFY"]
  B --> D["Temporal: PRED · CTRL · ACT"]
  B --> E["Deterministic: LEARN"]
  C --> F["原有 identity/state/budget/receipt lifecycle"]
  D --> F
  E --> F
  F --> G["候选 + 独立 native source/effect/evaluation 边界尚需接线"]
```

两幅图之间目前没有一条已经证明的“七 lineage 整体替换七 owner”接线。`AgentdNeuronOwner` 的文档也明确说明构造本身不会在 daemon startup 激活。

## 最小连续实施阶段

第一阶段采用已有 post-Outcome seam，增加窄类型化 feedback enum，保留原 GoalError 路径，新增真实 native original Outcome reception。新 reception 只接受原 `RegisteredSoftwareOutcomeOwnerV1` 的实际 Memory/ledger 回读：完整 index、全部引用原字节、原 Observer Outcome 和 relation、真实历史 acknowledgement，以及当前来源可读性。它把原件交给新计数来源的后续入口；不会授予 Replay、ModelUpdate 或采用。

这是一个真实 schema 缺口：冻结的 127-file `event_memory_live_import` 只接受 external finite-suite 的 PLAN/ATTEMPT/EXECUTION/OBSERVATION 原件。普通 registered software 的 native Outcome 没有这四件，不能拼造 suite、重签历史执行或沿用 external schema 冒充 native Dataset。后续需要独立冻结 native-count source/child epoch，并由真实 Dataset owner 将实际 Outcome 用于新训练；本轮 imported external DEV 来源保持原有区别。

第二阶段在 host 启动处建立具体 typed bootstrap，参考现有 `load_plasticity_process_bootstrap_v1` 的模式：descriptor 全字节 pin、实际 agent/generation、明确独立目录、真实 CurrentCut/authority registry/learning trust/Artifact current reader 的重新打开。descriptor 只是选址与 pin，不是 authority；不创建测试密钥、不复制 CountRealm、不从请求读取签名权限。可直接沿用 `AgentdConfig` 的 owner 注入和 `RuntimeTasks` 的生命周期，或在已有 registered-software host 上配置具体分支；不添加能绕 private owner 的泛化 callback。

第三阶段连接新 native-count learner：precreate 空 stdin worker 在 live Replay 外；实际源原字节和 ModelUpdate admission 在 live scope 内提交；等待 terminal/kill acknowledgement；完整 checkpoint 与真实原反馈绑定；发布 actual Artifact；cold 当前读取后进入下一次实际任务的 prediction/provider。历史外部 checkpoint 不升级成 native 历史训练。

普通入口的验收必须从真实配置启动 daemon，经已有 signed ObjectiveStart 走到真实 Outcome，再学习、终止、重新打开、加载 actual current Artifact，最后在下一公开任务使用新参数。只读 checkpoint、测试入口和同 Dataset 的幂等恢复分别保留其较窄含义。下一任务改变不自动构成净收益；B/C/D/E 的预算对照、机制消融、结构与递归改进仍各需实际证据。

## 现有 owner 与 journal 复用点

| 必需边界 | 现有具体实现 | 不得替换为 |
| --- | --- | --- |
| 原执行输入 | durable RunStart + predecision +实际 Decision | caller 自报 run/选择/概率 |
| 原 Outcome | `RegisteredSoftwareOutcomeOwnerV1` + independently enrolled Observer | child 输出的自认证布尔值 |
| 当前原件 | `HostCurrentCutMemoryV1::open_current` / `read_memory_citation_bundle` | 任意目录文件或旧 clone |
| 学习读取 | 真实 `with_current_replay_sources_v1` live entry +具体 Dataset 准入 | descriptive reception/read 权限 |
| 新参数更新 | 原 authority registry + exact ModelUpdate lease + durable admission | past effect lease 或测试 key |
| 发布/恢复 | `LearningArtifactOwnerService` + signed CURRENT +精确 pinned payload | 自签 manifest 或只验 SHA |
| 后续 use | 当前 source/artifact revalidation +实际 provider 数值调用 | 只再次解码 checkpoint |

当前新增 count 源码 checkpoint 仍标记 PRETEST。本文不宣称 native 入口、七细胞收益、独立确认或 RSI 已完成。
