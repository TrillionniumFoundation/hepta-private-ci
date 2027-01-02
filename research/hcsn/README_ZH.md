# HCSN 统一研究入口

当前设计保留**完整首达、reset、确定不应期、充分 belief 与事实程序状态**，在明确的观察、动作、终点和实际费用合同下接控制层、Cell owner 与 HIA 后端。可解耦合 FBSDE 是控制层的特定构造；等价改写不提高已经达到的同一最优值。改进须来自可验证的误差、求值成本、信息利用或原实现的次优差距。

本文件维护能力导航；[blocker 表](BLOCKER_REGISTRY_20270101_ZH.md)维护当前差距与退出条件；[机器台账](BLOCKER_REGISTRY_20270101.json)保存冻结身份、原始结果、失败和 UNKNOWN。完整证明、协议与原件留在各自规范目录，入口不重复抄写。

当前索引原像固定为 main `f77277696007462888bb1880ec41c938d67c3683`；[本次公共源审计说明](CURRENT_AUDIT_20270102_ZH.md)记录覆盖边界与来源。连续包络 V4 与森林当前面板 V5 分别登记；森林历史 V4 保留，不互相继承资格。

## 当前决定与执行进展

| 工作 | 当前可支持结论 | 规范证据 |
| --- | --- | --- |
| 有界单事件控制／连续包络 V4 | 原 upwind/中心数值资格继续保留；固定单 Cell、全观测、单事件反馈的连续风险区间为 [0.2766203919635275,0.3243182328966097]，通过原 .35 门。旧 V2 宽界保留；同风险 Newton 的微小 J 收益仍未验证 | [模型与数值方法](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/bounded_actuator_20270101/README_ZH.md)、[连续 V4 原审阅](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/bounded_actuator_20270101/continuous_enclosure_20270102/v4_b691c3bc/runs/github_v4/RESULT_REVIEW_ZH.md) |
| 77 维实际数值消费者 | 双字 binary32 已完成原生产者全步回放与旧终点约束；直接全事件替换的保持失败，原件保留 | [原消费者执行与失败](../../tools/hcsn/quadratic_readout_fp32_20270101/RUN_ZH.md) |
| 终端查询有界投影 | 后继消费者关闭旧面板的事件扰动缺口；预注册新 192 轨迹出现分类回退，**此版本禁止采用**。这些输入现已暴露，修复后不能再称为未见确认集 | [实际结果与新样本失败](../../tools/hcsn/terminal_projected_readout_20270101/RUN_ZH.md) |
| 多 cell 固定反馈与完整物理核 | 固定 dual 反馈已有本地/Colab 资格；三面板完整核科学运行通过，但原件只回收 11/15、原 runtime 为 NOT_FOUND 且无本任务 release 回执 | [固定反馈](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/README_ZH.md)、[完整核](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/full_state_kernel_20270101/README_ZH.md) |
| 森林共享整数预算／本地面板 V5 | 极小 dual 中间下溢修复后，32 小案例、16/64/128 Cell 三路径、16 拒绝、3 根拟合及 5 计时对，共 2,110 断言通过。历史 V4 的 1,977 项有限通过保留；旧源码排队 run 不算 V5 资格；独立 pocket4 同面板 2,110 项及 102 项原件读回已通过 | [森林规范入口](../../tools/hcsn/stateful_linear_operator_20261231_r19/forest_budget_20270102/README_ZH.md)、[本地 V5 原结果](../../tools/hcsn/stateful_linear_operator_20261231_r19/forest_budget_20270102/runs/local_v5/SUMMARY.json) |
| 因果 belief 与局部记忆消费者 | 后继固定候选旧 768 为 637→643、新 192 为 153→156，零观察回退；192 是 96 镜像 seed 对。保留事后同信息 Bayes 172/192 及原保持合同边界，未证明一般能力或真实采用 | [独立保存数组审阅](../../tools/hcsn/causal_belief_readout_20270101/runs/github_v1/review/INDEPENDENT_REVIEW_ZH.md) |
| F2 独立 V2 研究链 | 真实 producer、18 原件绑定、ResearchStore 采用/冷读/重试/回滚及三个冷进程已有限闭合；复用旧 12,000 历史，新增独立样本、训练和 HIA/native 均为 0 | [F2 实际资格](../cell_system_review_20261231/composite_real_v2_binding_r0/F2_REAL_V2_QUALIFICATION_ZH.md)、[Cell 当前状态](../cell_system_review_20261231/CURRENT_CELL_SYSTEM_STATUS_ZH.md) |

有限网格的同风险原费用改善不含真实求解、观察、等待、失败及回滚费用。固定 dual 下风险降低可伴随原费用升高；实际模型回放和扰动控制也不保证新任务分类保持。全 HCSN 重构、完整 NDU 净收益、设备与 foundation 能力均未因此闭合。

## 规范能力导航

| 能力 | 主入口 |
| --- | --- |
| 首达、reset、活动/年龄状态与物理时钟 | [完整物理模型](../../tools/hcsn/first_passage_refractory_20261230_r2/THEOREM_ZH.md)、[R19 完整瞬态](../../tools/hcsn/stateful_linear_operator_20261231_r19/EXACT_TRANSIENT_KERNEL_ZH.md)、[R18 resolvent](../../tools/hcsn/stateful_resolvent_20261231_r18/NUMERICAL_REFERENCE_ZH.md) |
| 匹配费用控制、耦合与参数编辑 | [小图控制](../../tools/hcsn/stateful_linear_operator_20261231_r19/coupled_control_20270101/RUN_CURRENT_ZH.md)、[发放率编辑](../../tools/hcsn/stateful_linear_operator_20261231_r19/rate_edit_20270101/RUN_ZH.md)、[rate/Fano](../../tools/hcsn/joint_rate_fano_newton_completion_20261231_ed6d/README_ZH.md) |
| 多观察、停止、费用与部分观察 | [整数赔率与费用区域](../../tools/hcsn/multi_observation_integer_odds_20270101/README_ZH.md)、[有限终端效用](../hcsn_finite_utility_stopping_20261231/README_ZH.md)、[部分观察接入条件](../hcsn_fbsde_review_20261231/partial_observation_20270101/THEORY_ZH.md) |
| Phase belief、未知参数与持久 owner | [Phase 主入口](20270101_phase_type_stem/README_ZH.md)、[Gamma 完整后验](../../tools/hcsn/gamma_phase_belief_20270101/README_ZH.md)、[原生主树接线](../cell_system_review_20261231/PHASE_NATIVE_MAIN_INCREMENT_ZH.md) |
| NDU、真实费用与消费 | [FBSDE 接口](../../docs/learning/NDU_FBSDE_SPEC.md)、[停止 profile](../cell_system_review_20261231/HCSN_STOPPING_PROFILE_RECONCILIATION_ZH.md)、[Cell/global NDU 缺口](../ndu_portfolio_continuation_20261229/cell_global_ndu_interface_20270101/AUDIT_ZH.md) |

各主入口继续链接完整证明、构建、参考和原件。资格只属于其冻结源码、协议、依赖与执行身份；数学恒等式、浮点数值、后端重放与真实采用分别验收。参数族也须遵守[辨识反例边界](../pft_stable_transport_20261230_9712/nondegenerate_fbsde_identifiability_v1/THEORY_V1_ZH.md)。

## FBSDE 论证顺序

本轮[约束、信息充分性与有限修复推导](audit_fbsde_20270101_ee51/continuation_20270101/ARCHITECTURE_INFORMATION_CONTROL_ZH.md)说明解析线性化的适用条件与判别信息边界；[历史连续 V2](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/bounded_actuator_20270101/continuous_enclosure_20270102/RUN_ZH.md)保留原宽界和误差分解；[连续 V4](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/bounded_actuator_20270101/continuous_enclosure_20270102/v4_b691c3bc/runs/github_v4/RESULT_REVIEW_ZH.md)已关闭固定风险可行性子范围。森林整数资源消息是控制求值范围的新增，不能据此宣称全 HCSN 重构或整体能力提升。

先读[架构与重构决定](../hcsn_fbsde_review_20261231/FBSDE_RECONSTRUCTION_REVIEW_ZH.md)，再读[方法更新](FBSDE_RECONSTRUCTION_UPDATE_20270101_ZH.md)与[匹配条件](../hcsn_fbsde_review_20261231/FBSDE_MATCHING_CONDITION_ZH.md)。具体控制分别参照[固定 dual 反馈](../hcsn_fbsde_review_20261231/shared_budget_feedback_20270101/THEORY_ZH.md)、[事件时序](../hcsn_fbsde_review_20261231/TIMING_PATH_KERNEL_ZH.md)、[控制性能界](../hcsn_fbsde_review_20261231/control_performance_20270101/THEORY_ZH.md)及上表的有界单事件理论。动作约束的原数学增量保留在[投影与 Cole–Hopf 剩余项](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/ACTUATOR_CONSTRAINT_EXTENSION_ZH.md)。

## 审计覆盖与历史去重

本次已核对的固定分区为 `27944c9` 的 tools/HCSN/cell 树：217 个顶层 HCSN 模块、旧清单所选 205 份进度源的 blob 连续性及 1,308 个重算匹配的目录身份。它们属于目录、来源和选定文本覆盖，不代表 217 个模块或全部仓库证明已语义审完。旧三入口整理在 `9f5d88ae415e5b076537344ec6fe65048e33bfe5` 的身份仍由历史台账保存。

[原完整审计](audit_fbsde_20270101_ee51/AUDIT_ZH.md)覆盖 41 个可见仓的非原子索引与 33 份实际消费者源码/规范。固定 `8403ecd7` 的 [207 模块](audit_fbsde_20270101_ee51/MODULE_PROGRESS_207_ZH.md)由原 152 模块进度审阅及 [55 个限定主入口补审](audit_fbsde_20270101_ee51/source_supplement_55/MODULE_PROGRESS_SUPPLEMENT_55_ZH.md)组成；目录覆盖不等于全模块科学验收。[research 元数据](audit_fbsde_20270101_ee51/research_tree/RESEARCH_TREE_COMPLETION_ZH.md)、[57 研究线概览](audit_fbsde_20270101_ee51/research_overview/DIRECTORY_OVERVIEW_57_ZH.md)与 [5 目录补审](audit_fbsde_20270101_ee51/research_supplement_5/DIRECTORY_SUPPLEMENT_5_ZH.md)分别保存全文、选段和未读范围。

本轮 [70 提交增量补审](audit_fbsde_20270101_ee51/continuation_20270101/delta_1ed086/AUDIT_DELTA_ZH.md)固定 `7e675161→1ed086d0`：378 个变化路径中，111 个归已有专项工作；另 267 个完成元数据覆盖，18 份规范入口全文、1 份仅新增 13 行、248 个只读元数据。compare 的 300 文件上限由完整树差分补齐，之后的新 main 不继承“全审”身份。

旧 185/199/201 模块与 273 命名分支清单保持原时点，可从历史入口追溯。[相同 blob](DUPLICATE_BLOBS.json)用于归并导航和复用来源，[整合记录](CONSOLIDATION_ZH.md)保存实现合并。冻结源码、失败、独立参考和不同 wire/schema 不删除；逻辑重复字节不是可释放磁盘量。

Phase V5 原包未恢复、旧五库失败、历史云端 UNKNOWN 及未确认 release 统一见 blocker 表和机器台账，不由新资格抵消。旧入口可从 [8403 历史版本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/research/hcsn/README_ZH.md)追溯。

当前森林 V5 源已发布于 [a543b6bc](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a543b6bc613d00a302ebdaf8d91d63e56b502595)，2,110 项原结果与独立下溢复核已发布于 [18e2911c](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/18e2911c183741c4e47b5ee1a1d3a1f06731defe)。9 份冻结依赖的远端 Git blob 与本地冻结内容全部一致；源码发布与独立运行资格分别登记。

## 新增模块与观察准入补审

[十模块固定语义补审](audit_increment_20270102/HCSN_New_Module_Semantic_Review_20270102_ZH.md)读取 56 份公开文本并核对内容身份。ACT R3 的 8,633 次 native 调用、retention 的 10,009 次 native 调用与 139,873 原件检查已有各自有限资格；下一步是同一真实 forecast→保持→ACT→owner/effect 的因果链和完整费用，不重复执行这些旧面板。

[部分观察准入](../hcsn_fbsde_review_20261231/forest_budget_20270102/OBSERVATION_ADMISSION_ZH.md)区分已有先验/过滤反例与新增的密度鞅系数适应性、共同反馈条件和随机环境总体风险关系；精确混合预测不自动构成可实施最优控制。

[独立远端 V5 资格](../hcsn_fbsde_review_20261231/forest_budget_20270102/remote_readback/PUBLIC_QUALIFICATION_V5_ZH.md)保留科学原件与环境差异；同一面板的复跑不增加独立任务样本。
