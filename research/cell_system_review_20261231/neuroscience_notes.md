# Hepta 细胞系统：计算神经科学依据与分化策略

审读日期：2026-12-31（America/New_York）。代码基线：`TrillionniumFoundation/hepta-private-ci@8e58696`。本文区分生物实验证据、人工模型结果、工程设计假设；所列文献均核验过原始发表页面，部分论文只审读公开摘要及页面正文，未逐条复核补充材料。2026 年条目按上述用户日期纳入。

## 1. 结论与适用范围

Hepta 已有构造有状态、可分化、可审计的 cell 系统所需的若干真实部件，值得继续沿此方向发展。现有事实不能支持“已经实现真正 RSI”或“仿生结构必然完全超越现存 agent 范式”。有类型、能运行、能学习、能保留旧能力、能改进下一代学习过程，是不同强度的命题，必须分别验证。

工程上的“干细胞”应是共用的可执行契约及谱系机制：统一输入/输出接口、可恢复状态、确定的时间语义、参数工件、学习统计接口、分裂/合并状态迁移和独立证据绑定。它不必是一个万能权重检查点，也不应把所有细胞锁成同一种数值动力学。现有 `CellKernelV1` 加 `CellDefinitionV1`、typed checkpoint、role wrapper 是可保留的骨架；Sparse 与 Temporal 系列可成为已验证的不同动力学实现。`CellKernelV1` 的存在本身不代表它可微，也不代表已有通用局部学习算法。[C1][C2]

保持现有 **7 family / 11 role / 17 family-role bindings** 作为研究起点。先证明角色分工、状态、信用分配和通信在相同资源下有因果收益，再决定增加类型。生物谱系研究解释生物发育，不给出软件系统应有多少种 cell 的整数答案。[N1]

## 2. 现有分类与真实能力边界

| Family | 专属 role | 已核验的起点 | 不能由此直接推出 |
| --- | --- | --- | --- |
| Perception | Representation | 共享编码 driver；`SharedEncoderOwnerV1::encode_for_cells` 生成共享 Q24 features | 已具备持续学习的多模态感知 |
| Memory | MemoryRead | `MemoryCellArtifactV1` / `MemoryCellModelPortV1` 执行 HMCELL3 两层整数模型 | 已有完整 episodic store、检索、replay 和事实保真闭环；该模型 `prediction_q24` 显式为零 |
| Prediction | Predictor | Sparse/Temporal typed kernel；TemporalV2 Q61 时间状态 | 已是概率世界模型或经过校准的长期预测器 |
| Control | Value、Decision、Planner、Router | `CellCircuitRoutePolicyV1` 对真实 native head 求值并选择 child/abstain | 四个 role 各自已有成熟学习内核或通用规划能力 |
| Action | ActionProposal | `prepare_cell_step`、推理、`decide_cell`、`commit_cell_step` 和 candidate masks | cell receipt 具有外部 effect 权限或已产生真实环境结果 |
| Verification | Evaluator | role-specific metric/profile/receipt 与 evidence binding | 独立测量、数据真实性和下游效果已自动成立 |
| Learning | Plasticity | eligibility × independent modulator 的三因子统计、weight edit candidate、真实 Agentd learning producer | 每个 outcome 已自动串成有效 learning/adoption 闭环 |

`Communication` 为七族共享的第 11 个 role；十个专属绑定加七个共享绑定得到 17。七族目前共享 Sparse/Temporal 等动力学及 role wrapper，并非七套独立 kernel。role wrapper 的身份和结构检查不等于验证学习收益。[C1][C3][C4][C5][C6][C7]

目前不应把 astrocyte、homeostasis、neuromodulation 各增为一个家族来宣称能力增长。先将慢巩固状态、活动目标调节、预算调节和教学信号作为跨族可开关机制。若同一机制出现不可约的状态语义、独立生命周期和稳定的因果收益，再讨论独立角色。[N2][N4]

## 3. 十二项原始研究及可迁移范围

| 编号、原始来源 | 证据性质和实际发现 | 可转化为 Hepta 的假设 | 限制 |
| --- | --- | --- | --- |
| N1. Keefe、Steyert、Nowakowski，**Lineage-resolved atlas of the developing human cortex**，Nature 647:194–202，2025-11-05。[原文](https://www.nature.com/articles/s41586-025-09033-8) | 人类原代组织谱系追踪；6,402 个祖细胞显示空间、时间和谱系影响神经元/胶质输出。 | 共同执行契约配合分化程序、谱系和发育阶段约束；不把预先枚举类型当终点。 | 生物组织的发生学不能证明一个模型检查点足以生成所有软件能力。 |
| N2. Francioni 等，**Vectorized instructive signals in cortical dendrites**，Nature 652:1254–1263，2026-02-25。[原文](https://www.nature.com/articles/s41586-026-10190-7) | 小鼠脑机接口任务；树突信号含与神经元任务因果角色有关的信息，干预破坏学习。 | 将 observation/activation 与 teaching ports 分开；比较标量、分组向量和置乱教学信号。 | 特定脑区、小规模受控任务的证据；不等于发现通用反向传播实现，也不证明任意软件局部规则收敛。 |
| N3. Yaeger 等，**Dendritic plateau potentials drive rapid plasticity and learning in the neocortex**，Nature，2026-12-23。[原文](https://www.nature.com/articles/s41586-026-11327-4) | 小鼠视觉皮层 L5 的 plateau 与快速表征变化、感觉奖励关联学习有关；不同皮层层次表现不同。 | 有界事件触发快写入，再由慢过程巩固；比较固定时钟更新和事件更新。 | 不可把 L5 机制推广为所有细胞的统一更新律；“快学”仍须测遗忘和误关联。 |
| N4. **The astrocytic ensemble acts as a multiday trace to stabilize memory**，Nature 648:146–156，2025-10-15。[原文](https://www.nature.com/articles/s41586-025-09619-2) | 小鼠研究；初次经历诱导慢状态，重复经历及神经调制信号参与记忆稳定。 | 独立慢巩固变量与重复证据门控；在相同写入预算下测保持、干扰与恢复。 | 不意味着软件调度器就是胶质细胞，也不支持直接照搬分子过程。 |
| N5. Sheng 等，**Remodelling of corticostriatal axonal boutons during motor learning**，Nature 646:143–151，2025，在线 07-30。[原文](https://www.nature.com/articles/s41586-025-09336-w) | 小鼠长期成像；运动学习伴随 bouton 功能选择性及形成/稳定/消除变化。 | 结构更新依据因果贡献和后续复验；比较固定图、随机更新和受评估的结构更新。 | 低活动频率不等于低价值；该结果不提供任意计算图剪枝的正确性保证。 |
| N6. Perks 等，**Connectome analysis of a cerebellum-like circuit for sensory prediction**，Nature，2026-09-02。[原文](https://www.nature.com/articles/s41586-026-10690-6) | 电鱼特定回路的连接组、记录及约束模型，显示抑制/去抑制、跨层结构和递归连接协同学习。 | 比较具教学结构的稀疏连接与同度数随机图；显式区分状态传播和学习传播。 | 连接组来自特定生物回路；公开页面含摘要/图说明，完整订阅正文未在本轮审读。 |
| N7. Dohare 等，**Loss of plasticity in deep continual learning**，Nature 632:768–774，2024-08-21。[原文](https://www.nature.com/articles/s41586-024-07711-7) | 人工网络持续训练研究；对新任务学习能力下降与旧任务遗忘不同；少量低利用单元更新在所测设置中有效。 | 同时测新任务学习曲线与旧任务保持；将受控 renewal 作为 baseline，而非只看参数更新次数。 | 不能把论文实验范围解释为所有网络都需同一种随机重置算法。 |
| N8. Tang 等，**Mitigating Plasticity Loss in Continual Reinforcement Learning by Reducing Churn**，ICML 2025，PMLR 267:58883–58904。[原文](https://proceedings.mlr.press/v267/tang25g.html) | 人工持续 RL；研究训练批次诱导的输出 churn 与可塑性损失，提出 C-CHAIN。 | 监测旧探针上的函数变化；参数小改动之外增加输出漂移预算和更新步长控制。 | 一组 RL 基准结果不能证明 Hepta 的所有更新都满足功能保持。 |
| N9. Cosentino，**PLATE: Plasticity-Tunable Efficient Adapters for Geometry-Aware Continual Learning**，ICML 2026，PMLR 306:21560–21583。[原文](https://proceedings.mlr.press/v306/cosentino26a.html) | 人工模型方法；从预训练权重构建固定 B、Q，只训练结构化低秩更新 ΔW = BAQᵀ 中的 A，研究可塑性/保持权衡。 | 将 protected-subspace adapter 与普通 adapter、冻结、replay 配对比较。 | 本轮核验发表摘要及方法概览，未审核完整定理；不得宣称无条件零遗忘或任意旧分布保持。 |
| N10. Spens、Burgess，**Hippocampo-neocortical interaction as compressive retrieval-augmented generation**，Nature Communications 17:7971，2026-06-25。[原文](https://www.nature.com/articles/s41467-026-74357-6) | 神经科学计算模型；压缩情节、重放及生成网络巩固解释部分记忆行为。 | 原始 episodic trace 保真路径与压缩语义路径分开；研究 replay 和重建的收益/失真。 | 这是计算模型，不是直接发现大脑运行现成 RAG；生成式回忆可能引入失真。 |
| N11. Zhou 等，**Self-Challenging Language Model Agents**，NeurIPS 2025，DOI 10.52202/085713-3801。[原文](https://proceedings.neurips.cc/paper_files/paper/2025/hash/a5a305fac88fb4ae40969cfec5eef48d-Abstract-Conference.html) | 人工 agent；自生成可执行 Code-as-Task，并以评估反馈训练，在文中模型及两个工具任务基准上改进。 | 必须纳入自生成课程/训练 baseline；不能只比较静态提示词 agent。 | 特定模型和任务上的训练提升，不是开放式、无限递归或普遍超越证明。 |
| N12. Zhao 等，**Large Language Model Agents Are Not Always Faithful Self-Evolvers**，ICML 2026，PMLR 306:162243–162268。[原文](https://proceedings.mlr.press/v306/zhao26aw.html) | 人工 agent 的经验因果干预；四种框架、13 个 backbone、九个环境中，压缩经验可能被忽视或误用。 | 每个 memory/learning claim 加删除、替换、反事实经验实验；区分写下经验和真正依赖经验。 | 不能推成所有 agent 都不可能学习；要复现到 Hepta 的任务和输入方式。 |

以上“可转化”栏均为项目设计建议，不是论文已经证明的 Hepta 性能。N1–N6 属于生物实验/回路证据；N7–N9、N11–N12 属于人工系统研究；N10 属于解释生物现象的计算模型。更近的发表日期不自动意味着更适合作为首个实现。

## 4. “干细胞”应选什么

建议选择统一 cell 契约而非唯一生物细胞名称，分三层推进。

1. **共同生命周期**：每个实例有 cell/generation/scope/lineage 身份，参数工件和 typed checkpoint；同一输入、状态及版本产生可复核的 proposal/receipt。共享编码可复用计算，但 encoder digest 或相同向量维度不证明 latent 语义兼容。[C1][C2][C5]
2. **少数明确动力学**：保留已接入的 Sparse 和 Temporal；针对具体任务再增加 compartment、预测或 exact-memory kernel。HCSN PenDigits 原生模型、continuous-time clock wrapper 和 shadow readout 是不同部件，不能仅凭有这些文件便认定 HCSN 已成为 durable `CellKernelV1` 干细胞。新增内核必须独立定义 checkpoint、时间、编码、数值界和资格。[C8]
3. **分化程序**：角色选择输入/输出端口、持久性、时间尺度、目标、学习统计和评价方案。分化发生在行为与更新机制上；仅更换 `role`、复制参数或增加 manifest 字段不算新增能力。[C1][C3]

若任务确实需要大模型表征，预训练模型可担任 encoder/teacher 或可替换模型端口；不能把具体模型权重当成系统唯一核心。是否冻结、采用 adapter 或端到端训练应由对应任务的保持/适应实验决定。先验证小模型和现有整数 head 的可执行链，再将相同证据结构迁移到更昂贵模型。[N7][N9]

## 5. 应分化多少种

当前答案是：**先完整验证现有七族、十一个角色，不增加固定类型总数承诺**。增加类型的条件应是：新机制有独立状态或更新时间语义；冻结/删除它会损害指定能力；其收益不能被同预算的共享机制、调参或更多普通 cell 解释；合并回去在保留任务和新任务上出现可复现损失。

类型数实验必须改变实际机制。仅把 enum 从 7 改为 14 是标签实验。建议次序是：当前实现作 S0；逐一加入七族表中明确的候选机制作 S1；对功能重叠的候选进行共享参数/共享状态合并作 S2；仅在持续任务表现出稳定需求时允许受治理的 split 作 S3。每个分支保持总参数、状态内存、训练步数、模型/工具调用、交互次数和搜索预算可比较。无法同时严格相等时，报告资源-效果 Pareto 面，不把额外算力收益归因于分化。

必须分开测量实例数量、角色类别数和执行机制数。更多同种 cell 可能增加容量；增加一个角色名可能完全不改变计算；拆出一个慢状态机制可能产生实质差异。这三者不能混报为“细胞种类提升”。

## 6. 对 RSI 的操作性定义与比较

下表是建议采用的项目验收层级，不是整个学界的统一术语标准。

| 层级 | 可检验含义 | 必要区别 |
| --- | --- | --- |
| 经验适应 | 固定模型利用外部记忆/上下文，改变后续决策 | 删除/替换经验应产生可预期的因果影响；仅写入日志不算 |
| 持续学习 | 参数/状态学习在非平稳任务流上提高新任务效率，同时控制旧任务损失 | 同时报告 plasticity 与 retention；频繁更新不等于持续学习成功 |
| 结构自改进 | 系统提出、验证并采用模块、连接或策略变更，在独立任务上取得净收益 | 必须扣除搜索/验证成本，与固定拓扑和随机结构变化比较 |
| 递归学习能力改进 | 第 g 代修改学习规则/课程/更新策略后，第 g+1 代在新的任务族上以更少资源学得更好 | 多代、未用于搜索的任务族、冻结学习规则对照；不能用同一测试集反复挑选赢家 |

对照至少包含：同 encoder/backbone 的冻结策略；记忆/RAG agent；已有学习与回放方法；具备自生成任务并训练的 agent；相同工具/搜索预算的常规模块系统。N11 说明现存 agent 研究已有自课程和训练，不能把所有对手定义为静态提示词。N12 说明“拥有经验”与“因果地利用经验”需分开检查。

多代实验先固定生成器、奖励源和评估规则，再比较冻结学习规则与可改规则。将任务族而非随机样本划分为训练、开发和未见评估；多次选择若消耗了 holdout，下一轮需新的评估数据或预先声明的顺序检验方案。一次正收益、累计 reward 上升或长期运行，均不够推导“持续递归改进”。

## 7. 架构判断与下一步

现有 owner/receipt/typed-checkpoint/role/separate-evidence 结构适合继续承载研究，没有证据要求一次性抛弃整个框架。需要优先补的，是**真实数据闭环与可替换动力学**：outcome 到 eligibility/modulator 的关联、逐内核的状态迁移、真实 inference/effect 轨迹与独立评价的连接。已有 TemporalV2 Q61 数值修复、typed split/genesis/fence 和 Learning producer 应作为基线保留，不重新列成“缺失”。[C2][C3][C4]

持续可塑性还需要跨尺度的明确职责：快活动状态处理毫秒/事件序列；eligibility 状态把延迟结果关联到先前活动；慢巩固和受限参数更新保存已确认的结构；更慢的分裂/合并需独立收益与迁移验证。这是工程分层假设；生物论文为机制选择提供依据，不提供软件端到端收敛保证。[N2][N3][N4]

具体七族实验、HIA 数值接口和失败判据见 [CELL_FAMILY_EXPERIMENT_PLAN_ZH.md](CELL_FAMILY_EXPERIMENT_PLAN_ZH.md)。变维迁移与异步段的条件包络见 [MORPHOLOGY_THEORY_ZH.md](MORPHOLOGY_THEORY_ZH.md)。该包络约束的是已声明的双轨误差比较系统，既不证明真实 Agentd 的 gain 已满足假设，也不把 exact-memory 的 q=1 情形误归入严格收缩。

本文件是可执行研究方案及文献审读记录，不声称七族新增实验已经运行。实验终态、保留失败、源码版本、原始轨迹、资源实测和独立复核结果应另行追加；作业时长不作为研究完成指标。

## 8. 代码依据

以下链接固定在审计基线，防止后续提交改变本文所述边界。不是全仓库覆盖声明。

- **C1 分类/契约**：[hepta-types/src/cell_role.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-types/src/cell_role.rs)；[hepta-neuron/src/cell_role.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-neuron/src/cell_role.rs)。
- **C2 共享动力学**：[cell_kernel.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-neuron/src/cell_kernel.rs)；[temporal_trace_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-neuron/src/temporal_trace_v2.rs)。
- **C3 评价和证据结构**：[cell_role_gates.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-types/src/cell_role_gates.rs)；[cell_evidence.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-neuron/src/cell_evidence.rs)。
- **C4 学习统计/producer**：[plasticity.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-neuron/src/plasticity.rs)；[cell_update.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-neuron/src/cell_update.rs)；[plasticity_learning_producer.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-agentd/src/plasticity_learning_producer.rs)。
- **C5 共享表征及控制**：[shared_encoder.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-neuron/src/shared_encoder.rs)；[cell_circuit_route.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-intelligence/src/cell_circuit_route.rs)。
- **C6 当前 memory 执行器**：[memory_model.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-neuron/src/memory_model.rs)。
- **C7 Action proposal / state commit**：[cell.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-neuron/src/cell.rs)。
- **C8 HCSN 部件边界**：[hcsn_pen_phase.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-neuron/src/hcsn_pen_phase.rs)；[continuous_time.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-neuron/src/continuous_time.rs)；[hcsn_shadow_readout.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-neuron/src/hcsn_shadow_readout.rs)。
