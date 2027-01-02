# HCSN 统一研究入口

当前研发组合为：**完整首达／reset／确定不应期动力、充分 belief 与事实程序状态、面向同一任务费用的控制层、既有 Cell owner 与 HIA 数值后端**。可解耦合 FBSDE 是该控制层的一种已有构造；本仓以同信息、同动作、同终点和同实际费用检验实现与任务收益。

本次入口整理固定读取 `8403ecd72bcc57559ac3b1a6cea24184d46dd1c1`。该时点 `tools/hcsn` 顶层共 **207 个目录、6 个文件**。目录清点、源码审阅、证明、有限数值资格、原生执行和实际业务采用分别记录。本轮另外覆盖41个可见仓的索引、33份实际消费者源码/规范；[完整重构审计](audit_fbsde_20270101_ee51/AUDIT_ZH.md)记录范围与结论。当前状态以[机器台账](BLOCKER_REGISTRY_20270101.json)和[精简 blocker 表](BLOCKER_REGISTRY_20270101_ZH.md)为准。

[207模块进度](audit_fbsde_20270101_ee51/MODULE_PROGRESS_207_ZH.md)有152个模块的进度内容审阅（143全文报告模块、9个JSON进度字段模块）；原55个目录已另完成[限定主入口补审](audit_fbsde_20270101_ee51/source_supplement_55/MODULE_PROGRESS_SUPPLEMENT_55_ZH.md)，55份主源475,011字节加12份关联报告；这使207目录均有明确进度/实现审阅条目，审阅深度仍分层。205份来源4,283,234字节全部核blob。完整[research元数据](audit_fbsde_20270101_ee51/research_tree/RESEARCH_TREE_COMPLETION_ZH.md)有38,997条目、6,529目录树路径核对；[57研究线概览](audit_fbsde_20270101_ee51/research_overview/DIRECTORY_OVERVIEW_57_ZH.md)初轮74份来源的正文/选段范围分列；其5个无顶层入口目录已另以[47份子包/源码材料](audit_fbsde_20270101_ee51/research_supplement_5/DIRECTORY_SUPPLEMENT_5_ZH.md)补审，57条研究线均有明确的内容范围。

## 当前推进：固定对偶参数的共享预算反馈

[固定预算反馈](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/README_ZH.md)已经实现并取得本地/Colab有限资格：每后端2129检查，335候选入口含320成功、15预期拒绝，6次起点拟合含3成功、3预期拒绝。最多4个cell、4096个完整联合计数状态，首轮实际最大网格81。源码5b068d19、资格710693ab；原云产物完整回收，自有资源释放已确认。

执行保留根绝对终点、实际存储的固定dual、历史计数和跨cell费用；起点求解与后续执行分开，条件风险可超过起点上限。输出惩罚价值V、原费用J、风险q、导数、动作和Z。

[完整物理核](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/full_state_kernel_20270101/README_ZH.md)的Colab科学结果为44,273检查、14,735候选调用全部成功，覆盖固定三面板的多事件、年龄/reset原子与原目标组合。源码归档b892c654、已回收结果64bea0bc。15件云产物中11件核验取回：9件公开科学产物、2件私有attestation，stdout/stderr另计；三份云源副本及主npz未取回。原runtime核查NOT_FOUND，本任务无release回执；本地历史原件缺口也按结果目录保留。

[动作约束补件](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/ACTUATOR_CONSTRAINT_EXTENSION_ZH.md)已发布a609fb85，给出受限投影、Cole–Hopf剩余项与沿实际策略律的费用差。它是数学增量，未新增设备或科学运行。

## 规范能力入口

| 能力 | 规范入口与当前范围 |
| --- | --- |
| 首达、reset、物理不应期 | [完整物理模型](../../tools/hcsn/first_passage_refractory_20261230_r2/THEOREM_ZH.md)、[R19 完整瞬态核](../../tools/hcsn/stateful_linear_operator_20261231_r19/EXACT_TRANSIENT_KERNEL_ZH.md)；活动密度、真实年龄和确定原子 |
| 活动／年龄 resolvent 与时钟 | [R18](../../tools/hcsn/stateful_resolvent_20261231_r18/NUMERICAL_REFERENCE_ZH.md)、[状态时钟变换](../../tools/hcsn/state_clock_transform_20261231_r17/JOINT_TRANSFORM_ZH.md)、[预定时钟资格](../../tools/hcsn/stateful_linear_operator_20261231_r19/scheduled_clock_20270101/RUN_ZH.md) |
| 精确余时与释放边界 | [R19 后继精确余时](../../tools/hcsn/stateful_linear_operator_20261231_r19/exact_elapsed_20270101/README_ZH.md)；16 配置、820 检查属于该次冻结源，不自动转给旧 reference 或其他消费者 |
| 匹配费用解析控制 | [单节点](../../tools/hcsn/stateful_linear_operator_20261231_r19/entropy_control_20270101/RUN_ZH.md)、[小图耦合](../../tools/hcsn/stateful_linear_operator_20261231_r19/coupled_control_20270101/RUN_CURRENT_ZH.md)、[原共享 Colab 证据](../../tools/hcsn/stateful_linear_operator_20261231_r19/common_core_compatibility_20270101/RUN_ZH.md)；每项保留冻结依赖 |
| 受控完整状态转移 | [固定终点的完整受控核](../../tools/hcsn/stateful_linear_operator_20261231_r19/coupled_control_20270101/CONTROLLED_TRANSITION_KERNEL_ZH.md)；数学质量和组合恒等式与浮点资格分开 |
| 多观察通道、停止与费用编辑 | [整数赔率编译](../../tools/hcsn/multi_observation_integer_odds_20270101/README_ZH.md)、[费用区域](../../tools/hcsn/multi_observation_integer_odds_20270101/cost_region_v1/RUN_ZH.md)、[有限观察额度](../hcsn_binary_stopping_field_20261231/FINITE_OBSERVATION_THEORY_ZH.md)、[有限终端效用](../hcsn_finite_utility_stopping_20261231/README_ZH.md) |
| 连续观测与部分观察 | [可控信息速率](../hcsn_fbsde_review_20261231/CONTINUOUS_BELIEF_THEORY_ZH.md)、[部分观察接入条件](../hcsn_fbsde_review_20261231/partial_observation_20270101/THEORY_ZH.md)；保持真实观察滤过与未知参数先验 |
| 四相 belief、联合状态与干细胞 | [Phase 研究入口](20270101_phase_type_stem/README_ZH.md)、[组合架构](20270101_phase_type_stem/ARCHITECTURE_ZH.md)、[融合合同](20270101_phase_type_stem/FUSION_CONTRACT_ZH.md)；已知律的两批合计 12,000 条不同轨迹，后端重放不另计样本 |
| 未知连续参数 | [Gamma 完整参数后验](../../tools/hcsn/gamma_phase_belief_20270101/README_ZH.md)、[自适应观察合同](20270101_phase_type_stem/gamma_adaptive_sampling_v1/PROOF_ZH.md)；先验族与截断误差各自明确 |
| 原生 Phase 与持久状态 | [B3 静态构建](20270101_phase_type_stem/evidence/phase_static_b3_v2/README_ZH.md)、[当前主树后端接线](../cell_system_review_20261231/PHASE_NATIVE_MAIN_INCREMENT_ZH.md)、[原新进程恢复](20270101_phase_type_stem/evidence/rust_phase_parent_process_ci_v2/README_ZH.md)；后端／配置／journal 身份共同绑定 |
| 参数直接编辑 | [发放率编辑](../../tools/hcsn/stateful_linear_operator_20261231_r19/rate_edit_20270101/RUN_ZH.md)、[rate/Fano 编译](../../tools/hcsn/joint_rate_fano_newton_completion_20261231_ed6d/README_ZH.md)、[参数辨识边界](../pft_stable_transport_20261230_9712/nondegenerate_fbsde_identifiability_v1/THEORY_V1_ZH.md) |
| NDU 与实际消费 | [NDU FBSDE 接口](../../docs/learning/NDU_FBSDE_SPEC.md)、[Cell owner 审阅](../cell_system_review_20261231/CELL_RUNTIME_AUDIT.md)、[停止 profile 接口核对](../cell_system_review_20261231/HCSN_STOPPING_PROFILE_RECONCILIATION_ZH.md)；数学值、真实费用、动作回执与采用分开验收 |

## FBSDE 论证的阅读顺序

| 文件 | 独立用途 |
| --- | --- |
| [重构建模决定](../hcsn_fbsde_review_20261231/FBSDE_RECONSTRUCTION_REVIEW_ZH.md) | 架构结论、适定性、reset 与部分观察边界、已有耦合构造 |
| [方法更新](FBSDE_RECONSTRUCTION_UPDATE_20270101_ZH.md) | H/M 反向值、首达事件可预测性、物理时钟及同任务比较；保留其原研究归属 |
| [匹配条件](../hcsn_fbsde_review_20261231/FBSDE_MATCHING_CONDITION_ZH.md) | A=λBR⁻¹Bᵀ 的结构条件及适用域 |
| [固定 dual 反馈](../hcsn_fbsde_review_20261231/shared_budget_feedback_20270101/THEORY_ZH.md) | 同一终点上的状态、价值、连续反馈、条件风险与计数费用跳跃 |
| [事件时序](../hcsn_fbsde_review_20261231/TIMING_PATH_KERNEL_ZH.md) | 命中时间费用及活动／年龄条件路径；数值接口独立 |
| [控制性能界](../hcsn_fbsde_review_20261231/control_performance_20270101/THEORY_ZH.md) | 将相位残差、边界拼接、终端差和执行偏差转成同目标损失界 |

不同文件保存各自完整证明与来源，本入口只维护交叉引用。已经精确达到同一控制问题的最优值后，更换方程表示不会再提高该最优值；可比较的增益来自求值成本、数值误差、信息利用或原实现未达到最优的差距。

## 已核结果的计数与剩余目标

Phase HIA 后继 V5 原始 JUnit 与 stderr 此前已只读解析：定向 **5**、完整 hepta-neuron 包 **559**、默认 Phase **14** 通过，完整包另有 **1** 跳过、实际重试为 **0**。重复定向案例不增加独立任务数；测试源、格式后发布源和随后合并的 main 各有身份。执行环境中断后，审阅记录与成员摘要保留，原包当前未恢复；[恢复状态](audit_fbsde_20270101_ee51/PHASE_V5_RECOVERY_STATUS.json)与机器台账分列。

该后继范围补上了有限 HIA-owner 资格。旧 B6 的 **57 源、五库、779 通过／18 失败**是另一组实际运行，继续保留；559 不能替代其组合验收。真实 daemon／artifact 接纳、不同滤波权重迁移、设备任务与业务收益也继续单列。

剩余工作按[blocker 表](BLOCKER_REGISTRY_20270101_ZH.md)推进：真实观察与 encoder 校准、完整受控分布及组合误差、多 cell 资源与 NDU 的共同费用、模型消费与回滚、原生误差和性能、未暴露任务上的强基线与保持。当前有限模型结果不等于通用 foundation 或部署系统自主 RSI 已完成。

[并发HIA接受谓词](audit_fbsde_20270101_ee51/CONCURRENT_HIA_INCREMENT_ZH.md)在fa087980有295个workload的保存比较表及限定标量lowering结论；baseline/candidate为同一13,720字节ELF，unchanged、未采用、外部成本unknown。有限比较器资格不等于真实任务净收益。

## 历史清点与去重

[185 模块目录](MODULE_CATALOG.json)、[199 模块逐项索引](20270101_phase_type_stem/MODULE_AUDIT_INDEX_ZH.md)、[至 201 模块的历史增量](20270101_phase_type_stem/POST_MERGE_REVIEW_ZH.md)、[8774→7ef 快照](audit_snapshot_8774_7ef/README_ZH.md)、[273 命名分支范围](PUBLIC_MAIN_SCOPE_MANIFEST.json)分别绑定原时点。当前 207 目录不回写这些历史清点。

[相同 blob 清单](DUPLICATE_BLOBS.json)用于识别重复来源；冻结源码、失败原件、独立参考和 wire/schema 身份保留。Git 已按对象去重，逻辑重复字节不是可回收磁盘量。[整合记录](CONSOLIDATION_ZH.md)说明已有 Newton 合并与任意先验规范实现复用。旧长版入口可从[固定历史版本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/research/hcsn/README_ZH.md)追溯。
