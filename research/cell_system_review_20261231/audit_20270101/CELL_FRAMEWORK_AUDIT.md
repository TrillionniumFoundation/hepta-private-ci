# Hepta cell/framework 源码审计工作报告

> 本文保留注明基线的审计记录；后续推送、组合测试及当前研发计划见同目录上一级的综合审计。原始完整日志随用户保存的独立证据包提供。

## 基线、覆盖与证据口径

固定提交：`c163eab353dd98356bfe4a7c7d5dd99355f91943`。本报告核对了 47 个核心源文件的实际字节与该提交 blob；完整路径、blob、文件行数及不可变 GitHub URL 见 `AUDITED_SOURCE_EVIDENCE.json`。这些文件共 20,618 行。范围是 cell contract、kernel、role adapter、qualification owner、memory mechanisms、world model、NDU、plasticity、circuit、organ/runtime及async inference bridge；这不是“已经逐行审核整个仓库所有代码”的声明。其他代理负责 HIA/HCSN 与最新科学文献。

下文 `路径:行` 均相对于该提交。后续 main 已移动至 `5a3725f4b98a1d450cd751934c6fffd383281d73`，但核对本报告涉及的 14 个 crate，基线与该 HEAD 无差异。

## 架构判断

Hepta 已经实现了可执行、可重放、受控更新的细胞基础设施，不能说只是概念或只有文档。它也还没有用仓库证据建立“七类细胞已经形成生产级闭环、可持续递归改进、全面优于现存 agent”的结论。现有最坚实部分是身份/状态/证据/owner 边界和有界数值机制；最大距离是实际学习器、真实语义任务、多细胞常驻组合与跨代收益的联合证明。

不建议整体推倒重写。保留 versioned cell identity、sealed kernel、journal/CAS/state owner、独立评价和 final-use effect boundary；将后续改造集中于真实计算 owner 接线、多时间尺度调度、候选模型发布及纵向验证。生物启发的计算能力不能从 role 名称或 receipt 数量推出。

### 已有干细胞和分类

- `codex-rs/hepta-types/src/cell_role.rs:26` 定义 11 个角色：Representation、MemoryRead、Predictor、Value、Decision、Evaluator、Planner、Router、ActionProposal、Plasticity、Communication。
- `codex-rs/hepta-neuron/src/cell_role.rs:27` 定义 7 个 family：Perception、Memory、Prediction、Control、Action、Verification、Learning；`admit` 映射在同文件 `51` 行。Communication 可以明确绑定到任何一族；重放仍绑定具体 family，不是 wildcard，也不构成第八族。
- `CellCapabilityProfileV1`（types 文件 `146` 行）与 `CellDefinitionV2`（`255`）携带 schema、ports、owner、generation、state、objective、budget、evaluation profile。它们描述责任与约束，不授予外部 effect 权限。
- `codex-rs/hepta-neuron/src/cell_kernel.rs:72` 的 `CellKernelV1` 是共同计算契约；associated checkpoint、runtime/frontier validation、step 由内置审计 kernel 实现。`CellRoleKernelV1<K>`（`cell_role.rs:106`）封装角色身份并保留原 kernel 数值语义。
- 实际 kernel 包括 Sparse、TemporalTrace V1/V2、ProgramCell、PhaseBelief。`cell_mixed.rs:23` 的 mixed dispatch 目前只有 Sparse、Temporal、TemporalV2；不能据此否认 Program/Phase 各自已存在 journal 集成，但它们尚未进入这一个 mixed enum。

“基本干细胞”应理解成共同契约、状态生命周期及可替换的数值底座，不是一个万能模型替所有角色做事。现在应继续使用既有 7 family / 11 role。新增生物名称之前，必须先证明它需要独立的状态、更新规律、端口或评价；增加一个标签不会增加能力。

## 七族当前实际 scope

| Family / 角色 | 已存在的具体实现 | 目前不能从这些代码推出什么 | 下一步最小闭环 |
|---|---|---|---|
| Perception / Representation | `hepta-cell-roles/src/representation.rs:58` 将真实 `NeuronRuntimeOutputV1` 投影到 typed receipt；`hepta-neuron/src/sparse.rs:32` 有有界 Q24 稀疏竞争、抑制、稳态阈值及 eligibility；width 5–256，top-k 1%–20%。TemporalTrace V2 使用 Q61 持久状态并给出局部数值误差界。Phase/Program 由 HIA 专项报告补充。 | 数值机制和可重放性不等于已训练的语义 encoder/head；Sparse receipt 明示还需要校准，host 提供 frozen-head drive。 | 一个真实输入域、固定 encoder/head artifact、精确 checkpoint、OOD/abstain 标定和跨进程恢复。比较 frozen backbone、同算力 recurrent baseline 和候选 kernel。 |
| Memory / MemoryRead | `memory_read.rs:50` 的通用角色 adapter 使用旧 `RetrievalReceipt`；底层不仅是旧 sorter：`hepta-memory-retrieval/src/generation_bound.rs` 有 generation-bound 多通道召回与矛盾/OOD abstain；`generator.rs:533` 有 owner coverage + engram 路径；`engram.rs:38` 有最多4096节点、32768突触、4步settling、2跳扩展及稀疏竞争；`fast_memory.rs:31` 有宽度≤64的 normalized-delta 快记忆；`memory_cell.rs:24` 有 source owner 复验。 | engram core 明示不拥有store/encoder/model invocation；FastMemory persistence和current owner认证由host负责。通用 MemoryReadAdapter 尚未表明它承接新的 RecallPacket/parametric readout 全语义。 | 将已存在的新 recall/readout 接到一个明确 Memory owner，保留 source provenance 和 generation fence；做干扰、撤回、跨会话记忆、遗忘、写读竞争及冷重启测试。 |
| Prediction / Predictor | `predictor.rs:28` 投影 Bellman world-model receipt；`hepta-bellman-operator/src/world_model.rs:64` 是实际 tabular action-conditioned model，受控 fit、完整候选和 OOD 未见组合拒绝已经实现。 | Tabular qualification baseline 只估计数据出现的state/action组合；不是已证明的通用世界模型、因果推理器或长期 imagination planner。 | 保留它作为可解释基线，接入真实 latent dynamics owner；未来窗口评价多步NLL/校准、OOD、长rollout误差及实际决策收益，synthetic预测始终与观测事实区分。 |
| Control / Value、Decision、Planner、Router | `value.rs:49` 对接真实 NDU；`hepta-ndu/src/evaluator.rs:97` 执行 feasibility、policy aggregation、Pareto与可选scalarization。`decision.rs:264` 校验calibrated receipt/policy/state并支持replay。`hepta-intuition/src/production.rs:1` 另有当前production V4 policy边界。Planner 对应 `hepta-automation/src/circuit_v2.rs` 的durable graph；Router对应control-plane CNS host。 | role adapter存在不等于durable Decision owner部署完成：`DecisionProjectionOwnerV1`在 `decision.rs:377` 明确是qualification seam。Circuit V2一次推进一个activation，不是连续异步组织调度；V1 calibrated adapter与最新V4 production接口需明确兼容桥。 | 在现有owner上实现持续predict→value→decision回路；确定policy/source/generation一致性及stop/abstain语义。再引入有界异步队列、多速率clock和失压策略，不绕开现有effect seam。 |
| Action / ActionProposal | `role_mapping.rs:24` 映射现有intuition action-proposal owner；`hepta-intuition/src/lib.rs:82` 有实际ActionCandidate与决策契约。TaskFlow Effect保留独立final-use-authorized执行路径。 | `hepta-cell-roles` 内尚没有与上述六种adapter等价的独立 ActionProposal adapter；候选生成/选择不是外部执行权限，也不是已训练运动系统。 | 一个真实工具/模拟环境行动域，完整候选加no-op/abstain、执行结果回流与幂等恢复；action质量与effect安全性分别评价。 |
| Verification / Evaluator | `evaluator.rs:46` 承接校准/OOD/selected/abstain/slow-path receipt；qualification支持独立evaluator receipt；`hepta-learning-artifacts/src/qualification_owner.rs:60` 真正接CAS文件与durable checkpoint owner。 | 同一actor填充两个不同ID不构成独立测量；本地fixture通过不构成target-host witness。当前有一个objective/evaluation-profile一致性缺口，本轮已准备修复并在ROG运行回归。 | 将heldout evaluator绑定实际数据、独立owner和不可变metric profile；每个role必须过效果、校准、资源与遗忘门，任何profile漂移fail closed。 |
| Learning / Plasticity | `hepta-neuron/src/plasticity.rs:161` 实现eligibility×independent modulation受信赖域约束的统计；`cell_update.rs:70` 受数据/参数mask/步骤/时间/内存约束的immutable proposal；`hepta-plasticity/src/generator_v3.rs:188` 生成完整有界候选集及no-change baseline；`hepta-agentd/src/plasticity_runtime.rs:75` 真正常驻typed proposal队列（最大64）。 | proposal owner不负责live模型安装、选择、promotion或release；参数更新与候选拓扑也不是学习算法自身的递归改进证明。 | 跑通真实artifact候选→独立评价→已有发布owner→新代服务→回滚→下一轮，先证明任务能力和计算效率在未见窗口提升，再研究update rule本身的meta-improvement。 |

## 测试已经证明的边界

`hepta-neuron/src/cell_role_journal_tests.rs:16` 将全部17种family/role绑定放在同一个 `SparseConfig` 类型上。`all_17_bindings_commit_and_replay_distinct_requests_and_measurements`（`135`）实际证明identity、request、metric、commit/replay隔离；fixture返回同一候选并用构造的metric样本。它不证明17个学习功能已经分别收敛。

`hepta-neuron/src/cell_mixed_journal_tests.rs:10` 的七族混合测试使用5个Sparse和2个Temporal kernel；`mixed_reopen_preserves_both_trace_histories_and_all_five_sparse_outputs`（`157`）证明混合checkpoint重开和重放保持各自历史。这里的RecordedControl/RecordedModel是明确的测试执行器。需要保留这些高价值可靠性测试，同时加真实任务级证据。

`hepta-learning-artifacts/src/qualification_executor.rs:48` 的 production bridge 不是造receipt：caller提供具体runtime output、context和exact state bytes，执行时核对definition/frontier/state。它也是single-use（`84`，`114`）执行器，不能直接代替常驻循环。对当前检出的codex-rs源搜索，`RoleQualificationHarnessV1::new`的调用仅见其单元测试；`ProductionRoleQualificationOwnerV1::new`调用仅见owner测试。需要补充daemon端实际caller证据；仅凭有名为Production的结构体不能声称已生产闭环。

## Framework适配与需要改变的层

`hepta-automation/src/circuit_v2.rs:1` 明确是durable sequential runtime，选择先commit再允许下游Effect claim；256 nodes、1024 edges、1024 rounds、65536 activations的上界是当前语义。它适合可靠workflow骨架。未来的细胞组织需要增加多时间尺度、可取消、带背压的执行层，并保持这些durability语义。

已有异步基础也不能忽略：`hepta-neuron/src/cell_population_staged.rs:88` 提供prepare/admit/sample/record deferred dispatch；`hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs:66` 的 `dispatch_prepared_cell` 已将Cell pending连接到真实async acquisition，再回到原readback/commit，并保留取消、queue计量与不确定写入恢复边界。它当前接受默认Sparse `CellPopulationRunV1<W>` / `CellPreparedDispatchV1`，不是泛化的mixed-kernel角色cohort；`cell_population.rs:12` 明示模块不构造inference.control port、不激活ordinary Agentd。下一步应复用并扩展这条seam，将明确kernel/encoder组合接入持续host，避免从零重建全部执行层。

`hepta-control-plane/src/organ_runtime.rs:18` 的 `TrustedReadOnlyOrganV1` 明确不能I/O、spawn、model invoke或跨外部effect边界。当前live-shell实际图由 `runtime.status.ingress` 到 `runtime.status.adapter` 两节点组成；`hepta-runtime/ORGAN_COMPOSITION.md:14` 明示不是24个器官均运行。应另外引入受控计算owner适配层，不能偷偷给read-only handler增加训练或模型副作用。

已有 `hepta-runtime/src/topology_execution.rs:1` 与 `organs.rs:126` 可经independent final-use token、generation和handoff复验执行既有generation replacement/migration。因此“结构学习”应出candidate，runtime再执行admitted变更。无需再造平行注册表、第二套checkpoint owner或自授权限。

建议保留三个清楚边界：计算与持久状态；独立评价与候选学习；授权与外部效果。新的scheduler是第一层的演进，跨代选择由第二层给证据，最终激活沿现有第三层执行。

## 真实blocker及最小闭合标准

| 优先级 | Blocker | 最小工程动作 | 可观察闭合标准 |
|---|---|---|---|
| P0 | Qualification允许definition/capability/metric objective及evaluation-profile错绑 | 本轮两文件补丁，constructor及所有consumer重验 | 新tests在原实现红灯；补丁后原 `just test -p codex-hepta-cell-roles` 全包通过，exact diff审阅 |
| P1 | Generic角色、真实runtime output、CAS/state owner、daemon caller尚未共同形成可重启常驻闭环证据 | 在既有agentd owner接最小Perception/Memory/Prediction/Control/Verification回路，复用现有owner而不新增registry | 从真实输入到typed输出再到durable checkpoint；kill/restart恢复后与未中断reference一致，非fixture encoder/head |
| P1 | 计算底座及role语义的评价仍与qualification mechanism混合 | 为每个真实role指定实际artifact、数据owner、heldout任务及equal-compute baseline | 每个role既过数值/replay一致性，也在未见数据上通过功能门；失败与abstain保留 |
| P1 | 当前sequential circuit/read-only organ不能直接承担高频多细胞组织 | 增加有界compute dispatch与multi-rate schedule，明确clock/queue/cancel/deadline/commit所有权 | 在不同负载、慢/死cell、重复消息、重启条件下有界内存、无跨generation污染、服务延迟满足预算 |
| P1 | 参数/结构候选与实际模型世代激活、回滚、下一轮反馈之间缺完整纵向证据 | 用实际model bytes和现有migration/final-use/promotion边界跑小范围连续代际闭环 | 连续多代可复现实验；no-change与学习候选同预算；每代收益、遗忘、资源、失败、回滚可追溯 |
| P2 | RSI与“超过agent范式”的能力断言未被定义成可证伪目标 | 定义外层学习算法改进对象，冻结评价协议，拆分任务能力、样本/计算效率和泛化 | 只更新任务权重计作continual learning；只有改进update/search方法并在未来任务相同预算下稳定增益才升级RSI证据等级 |

## 本轮可合并补丁

文件：`patch/role_qualification_binding.patch`；原blob：

- `role_qualification.rs` = `c09e9e39850840a5c05b4d622c14a6188a47446d`
- `role_qualification_tests.rs` = `32f754dd4c3b47ddc2d32d06b36c923b507a4ba4`

原 `RoleQualificationHarnessV1::new`（`role_qualification.rs:35`）仅分别validate并比role。对照 `hepta-neuron/src/cell_role.rs:152` 的 `bind_role`，它漏验三个objective及metric-profile digest一致性；原fixture甚至把definition/capability objective设为7而metric objective为20，evaluation profile设为任意9。补丁复用现有Binding error，补齐所有一致性，并在public字段可变之后的qualification/evidence digest路径重验。无schema变更，无新增owner/registry。

最终状态：`git apply --check`通过；ROG隔离worktree基线及原blob已核验。原实现+新回归执行 `just test --locked -p codex-hepta-cell-roles`：18通过、恰好新增2项失败（exit100）。候选实现执行同一命令：20/20通过（exit0）。随后原 `just fmt` 成功（exit0），最终两个blob与测试前候选完全相同。完整日志和job终态见 `patch/`，解释与适用范围见 `ROLE_BINDING_VALIDATION.md`。这闭合的是qualification绑定缺口，不代表其他研究/生产/RSI blocker全部闭合。
