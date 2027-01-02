# HCSN 统一研究入口

当前设计保留**完整首达、reset、确定不应期、充分 belief 与事实程序状态**，在明确的观察、动作、终点和实际费用合同下接控制层、Cell owner 与 HIA 后端。可解耦合 FBSDE 是控制层的特定构造；等价改写不提高已经达到的同一最优值。改进须来自可验证的误差、求值成本、信息利用或原实现的次优差距。

本文件维护能力导航；[blocker 表](BLOCKER_REGISTRY_20270101_ZH.md)维护当前差距与退出条件；[机器台账](BLOCKER_REGISTRY_20270101.json)保存冻结身份、原始结果、失败和 UNKNOWN。完整证明、协议与原件留在各自规范目录，入口不重复抄写。

## 当前决定与执行进展

| 工作 | 当前可支持结论 | 规范证据 |
| --- | --- | --- |
| 有界单事件控制 | upwind 与中心中点方法已实际取得有限数值资格；中心格式降低所测常控制误差，带括号 Newton 减少所测根拟合次数。完整连续包络已算出，但固定 dual=1.2 的风险上界约 .4751 仍超过 .35；收缩中，不能把网格容差当作连续保证 | [模型、理论与结果](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/bounded_actuator_20270101/README_ZH.md)、[中心资格](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/bounded_actuator_20270101/REFINED_RUN_ZH.md) |
| 77 维实际数值消费者 | 双字 binary32 已完成原生产者全步回放与旧终点约束；直接全事件替换的保持失败，原件保留 | [原消费者执行与失败](../../tools/hcsn/quadratic_readout_fp32_20270101/RUN_ZH.md) |
| 终端查询有界投影 | 后继消费者关闭旧面板的事件扰动缺口；预注册新 192 轨迹出现分类回退，**此版本禁止采用**。这些输入现已暴露，修复后不能再称为未见确认集 | [实际结果与新样本失败](../../tools/hcsn/terminal_projected_readout_20270101/RUN_ZH.md) |
| 多 cell 固定反馈与完整物理核 | 固定 dual 反馈已有本地/Colab 资格；三面板完整核科学运行通过，但原件只回收 11/15、原 runtime 为 NOT_FOUND 且无本任务 release 回执 | [固定反馈](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/README_ZH.md)、[完整核](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/full_state_kernel_20270101/README_ZH.md) |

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

本轮[约束、信息充分性与有限修复推导](audit_fbsde_20270101_ee51/continuation_20270101/ARCHITECTURE_INFORMATION_CONTROL_ZH.md)说明解析线性化的适用条件与判别信息边界；[连续包络实际结果](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/bounded_actuator_20270101/continuous_enclosure_20270102/RUN_ZH.md)保留已完成的严格宽界和误差分解。

先读[架构与重构决定](../hcsn_fbsde_review_20261231/FBSDE_RECONSTRUCTION_REVIEW_ZH.md)，再读[方法更新](FBSDE_RECONSTRUCTION_UPDATE_20270101_ZH.md)与[匹配条件](../hcsn_fbsde_review_20261231/FBSDE_MATCHING_CONDITION_ZH.md)。具体控制分别参照[固定 dual 反馈](../hcsn_fbsde_review_20261231/shared_budget_feedback_20270101/THEORY_ZH.md)、[事件时序](../hcsn_fbsde_review_20261231/TIMING_PATH_KERNEL_ZH.md)、[控制性能界](../hcsn_fbsde_review_20261231/control_performance_20270101/THEORY_ZH.md)及上表的有界单事件理论。动作约束的原数学增量保留在[投影与 Cole–Hopf 剩余项](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/ACTUATOR_CONSTRAINT_EXTENSION_ZH.md)。

## 审计覆盖与历史去重

本次三入口整理的原文固定在 main `9f5d88ae415e5b076537344ec6fe65048e33bfe5`；新终端结果另按其源提交与执行原件绑定。它不是该 main 全仓语义审计。

[原完整审计](audit_fbsde_20270101_ee51/AUDIT_ZH.md)覆盖 41 个可见仓的非原子索引与 33 份实际消费者源码/规范。固定 `8403ecd7` 的 [207 模块](audit_fbsde_20270101_ee51/MODULE_PROGRESS_207_ZH.md)由原 152 模块进度审阅及 [55 个限定主入口补审](audit_fbsde_20270101_ee51/source_supplement_55/MODULE_PROGRESS_SUPPLEMENT_55_ZH.md)组成；目录覆盖不等于全模块科学验收。[research 元数据](audit_fbsde_20270101_ee51/research_tree/RESEARCH_TREE_COMPLETION_ZH.md)、[57 研究线概览](audit_fbsde_20270101_ee51/research_overview/DIRECTORY_OVERVIEW_57_ZH.md)与 [5 目录补审](audit_fbsde_20270101_ee51/research_supplement_5/DIRECTORY_SUPPLEMENT_5_ZH.md)分别保存全文、选段和未读范围。

本轮 [70 提交增量补审](audit_fbsde_20270101_ee51/continuation_20270101/delta_1ed086/AUDIT_DELTA_ZH.md)固定 `7e675161→1ed086d0`：378 个变化路径中，111 个归已有专项工作；另 267 个完成元数据覆盖，18 份规范入口全文、1 份仅新增 13 行、248 个只读元数据。compare 的 300 文件上限由完整树差分补齐，之后的新 main 不继承“全审”身份。

旧 185/199/201 模块与 273 命名分支清单保持原时点，可从历史入口追溯。[相同 blob](DUPLICATE_BLOBS.json)用于归并导航和复用来源，[整合记录](CONSOLIDATION_ZH.md)保存实现合并。冻结源码、失败、独立参考和不同 wire/schema 不删除；逻辑重复字节不是可释放磁盘量。

Phase V5 原包未恢复、旧五库失败、历史云端 UNKNOWN 及未确认 release 统一见 blocker 表和机器台账，不由新资格抵消。旧入口可从 [8403 历史版本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/research/hcsn/README_ZH.md)追溯。
