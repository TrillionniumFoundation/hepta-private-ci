# HCSN 统一研究入口

HCSN 当前采用完整首达、reset、确定不应期、活动/年龄状态、充分联合 belief 与事实程序状态。可解耦合 FBSDE 在匹配的观察、动作和费用合同中提供控制构造；现有证据支持继续完善这层控制与消费者，尚不支持把整套 HCSN 重建成一个通用的解析 FBSDE 模型。

本文件维护唯一的当前能力导航；[blocker 摘要](BLOCKER_REGISTRY_20270101_ZH.md)列出剩余差距和退出条件；[机器台账](BLOCKER_REGISTRY_20270101.json)保存冻结源码、运行身份、历史失败及 UNKNOWN。[当前审计说明](CURRENT_AUDIT_20270102_ZH.md)记录本次覆盖。本次入口依据固定 main `5e6f052a4b649ed3e9326a2f02ba79b0a034264b` 及下列已发布原件；随后改动不自动继承这些资格。

## 已落实的最新增量

| 工作 | 当前结论 | 规范证据 |
| --- | --- | --- |
| 有界多 Cell 最小风险 | 在独立扩散、固定 reset、正不应期及非负资源范围，常数 +U 达到所有有界适应控制中的最小 overflow 风险。外向区间和投影的独立 pocket4 面板通过 1,514 检查 | [理论与入口](../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/README_ZH.md)、[原结果](../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/runs/pocket4_v2/SUMMARY.json) |
| 连续保持风险余额 | 解析积分梯度上界、不可补充余额和实际 binary64 动作重核给出固定网格保持的全局风险保证。有限实现面板 302 检查；独立原件审阅另有 430 项，未重跑科学求解 | [保持定理](../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/theory/HOLD_RISK_BUDGET_ZH.md)、[原结果](../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/runs/hold_local_v2/RESULT.json)、[独立审阅](../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/theory/INDEPENDENT_HOLD_REVIEW_ZH.md) |
| 有限事件保持 | 已知参数下提前/零时长关闭均保留最大区间预付；Colab 3,380 检查，原件独立回读 3,658 项，原自有资源已释放 | [Colab 原结果](../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/runs/event_colab_v1/RESULT_ZH.md)、[停止时刻定理](../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/theory/EVENT_HOLD_STOPPING_TIME_ZH.md) |
| 完整原费用 J | 首达/reset/refractory 的实际活动时钟与原 signed count/pair potential 一起求值；200 位独立密度积分参考。独立运行 1,213 检查通过，四组同原风险上限对照中三组降费、一组增费 | [费用理论](../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/theory/CONSTANT_POLICY_COST_ZH.md)、[完整原结果](../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/runs/constant_cost_pocket4_v1/RUN_RESULT_ZH.md) |
| 完整原 J 常值优化 | 五个预定全域误差目标全部达到；四组降费、高费组保持 +U。独立科学 22,674 检查、保存原件独立核验 4,959 项；高费组另有严格最优解析证明 | [优化结果](../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/runs/optimizer_pocket4_v1/RUN_RESULT_ZH.md)、[优化定理](../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/theory/CONSTANT_POLICY_OPTIMIZATION_ZH.md)、[高费证明](../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/theory/SINGLE_EVENT_COST_MONOTONICITY_ZH.md) |
| PRED 结构合同 | 复现原执行器接受 7 类非法输入；修复后默认 Rust 和当前 193 模块构建后的 HIA 各 28 项通过；各自实际执行器合法 1 接纳、非法 7 拒绝、已消费重放拒绝 | [默认后端](../../tools/hcsn/predictor_contract_20270102/REPORT.md)、[HIA 后继](../../tools/hcsn/predictor_contract_20270102/HIA193_REPORT.md) |
| PCT1 联合后验消费者 | 完整 66,688B 帧、8,320 个 u64 槽及可达性检查，精确 Beta 联合后验/预测保留相关性并接原 State.step。独立运行 295,265 检查通过 | [实现与协议](../../tools/hcsn/count_posterior_consumer_20270102/README_ZH.md)、[审阅与原件](../cell_system_review_20261231/count_posterior_consumer_20270102/REVIEW_ZH.md) |
| B6 原失败身份核对 | 原 18 失败与 54 必需项均在 Current134 R1 原始 JUnit 中逐项通过；两个原 capture 目标有执行记录。后继 R1 的 2,383 过/12 败与 R2 的原 12 项通过分别保存 | [逐身份原件审计](../cell_system_review_20261231/count_posterior_consumer_20270102/B6_LATER_EVIDENCE_AUDIT.json) |
| 森林 V4/V5 原 GitHub 产物 | 原 run 53278052494 / 53279528160 已完成，分别 1,977 / 2,110 检查通过；原归档回取并各做 52 项回读核验。此前排队观测保留为历史 | [原产物与独立回读](../../tools/hcsn/stateful_linear_operator_20261231_r19/forest_budget_20270102/github_originals_20270102/README_ZH.md) |

原费用比较中的高命中费反例是：保持投影相对 +U 增费 **0.4647692385225543**。另外三组分别下降约 0.0133168625、0.0043143595 和 0.1461542993。同一风险上限下的实际风险仍不同，不能写成同实际风险或全方位优势。后继优化器已直接优化原 J，并按完整原动作域的下界验证五个预定误差目标。它采用四组更低费用动作，高费组保留 +U；高费反例没有删除或改写。第五个 active-age 案的 ε=.8 在优化协议首次声明，不能称为沿用此前不存在的风险门。

连续 Beta 后验消费者目前属于研究接口；真实 PRED 的 WorldModelPredictionV1、四相位 journal 与 PCT1 不能仅凭名称互相替代。PRED 的原生产者结构合同已取得默认 Rust 实际执行器资格；当前 193 模块构建后的 HIA 路径另有独立通过；逐分支 count/probability 一致性及来源认证继续验证。业务 owner、观察来源、pending/receipt、费用和恢复仍须实际接通。B6 的后继逐项通过也不能拼成一次 2,395 项全通过运行，或继承为当前整个 main 的资格。

## 事件保持与部分观察扩展

[停止时刻预付保持定理](../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/theory/EVENT_HOLD_STOPPING_TIME_ZH.md)允许观察事件提前结束：先扣至最大终点，提前或零时长结束均不退款，段外用 +U，有限非重叠段保留原根风险。已知参数候选的有限资格已完成：54 次准备与关闭、78 次拒绝及完整状态连接通过；[Colab 原结果](../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/runs/event_colab_v1/RESULT_ZH.md)保存原件与边界。真实事件时刻、物理动作和 owner 仍需接通。

[共享静态漂移观察理论](../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/theory/STATIC_DRIFT_OBSERVATION_ZH.md)补全首达/reset 后验、含交叉项的分离生成元、共同 +U 的混合最小风险以及后验预付的条件期望预算。共享环境下必须混合联合律；按段首后验给相关随机段长退款有明确反例。准确观察来源、独立密度参考和实现仍分别验收。

## 既有成果与仍有效的边界

| 工作 | 已有范围 | 入口 |
| --- | --- | --- |
| 连续单 Cell 包络 V4 | 固定全观测单事件风险区间 [0.2766203919635275, 0.3243182328966097] 通过原 .35 门；同风险 Newton 微小 J 收益尚未分辨 | [V4 原审阅](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/bounded_actuator_20270101/continuous_enclosure_20270102/v4_b691c3bc/runs/github_v4/RESULT_REVIEW_ZH.md) |
| 固定 dual 与完整物理核 | 固定反馈已有本地/Colab 资格；三面板完整核原件仍仅回收 11/15，原 runtime NOT_FOUND，未取得本任务释放回执 | [固定反馈](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/README_ZH.md)、[完整核](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/full_state_kernel_20270101/README_ZH.md) |
| Q77 与终端投影消费者 | 旧终点合同有限通过；直接全事件替换失败，终端投影新 192 轨迹分类 150→148，原版本禁止采用 | [双字消费者](../../tools/hcsn/quadratic_readout_fp32_20270101/RUN_ZH.md)、[投影失败](../../tools/hcsn/terminal_projected_readout_20270101/RUN_ZH.md) |
| 因果 belief 与局部记忆 | 后继旧 768 为 637→643，新 192 为 153→156，零观察回退；192 来自 96 镜像 seed 对且现已暴露。同信息 Bayes 的事后 172/192 与原保持合同仍需一并比较 | [保存数组独立审阅](../../tools/hcsn/causal_belief_readout_20270101/runs/github_v1/review/INDEPENDENT_REVIEW_ZH.md) |
| Phase 与 F2 研究链 | Phase 各冻结后端/owner 范围和 F2 三个冷进程分别保留；F2 复用旧 12,000 历史，新增独立样本、训练、HIA/native 为 0 | [Phase 入口](20270101_phase_type_stem/README_ZH.md)、[F2 实际资格](../cell_system_review_20261231/composite_real_v2_binding_r0/F2_REAL_V2_QUALIFICATION_ZH.md) |

## 设计、理论与应用导航

| 能力 | 主入口 |
| --- | --- |
| 首达、reset、年龄与物理时钟 | [完整物理模型](../../tools/hcsn/first_passage_refractory_20261230_r2/THEOREM_ZH.md)、[R19 瞬态](../../tools/hcsn/stateful_linear_operator_20261231_r19/EXACT_TRANSIENT_KERNEL_ZH.md)、[R18 resolvent](../../tools/hcsn/stateful_resolvent_20261231_r18/NUMERICAL_REFERENCE_ZH.md) |
| FBSDE 重构与匹配控制 | [架构决定](../hcsn_fbsde_review_20261231/FBSDE_RECONSTRUCTION_REVIEW_ZH.md)、[方法更新](FBSDE_RECONSTRUCTION_UPDATE_20270101_ZH.md)、[匹配条件](../hcsn_fbsde_review_20261231/FBSDE_MATCHING_CONDITION_ZH.md)、[有界控制新推导](../../tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/theory/THEORY_ZH.md) |
| 费用、停止与部分观察 | [整数赔率和费用区域](../../tools/hcsn/multi_observation_integer_odds_20270101/README_ZH.md)、[有限终端效用](../hcsn_finite_utility_stopping_20261231/README_ZH.md)、[部分观察准入](../hcsn_fbsde_review_20261231/forest_budget_20270102/OBSERVATION_ADMISSION_ZH.md) |
| 参数与权重编辑 | [小图控制](../../tools/hcsn/stateful_linear_operator_20261231_r19/coupled_control_20270101/RUN_CURRENT_ZH.md)、[发放率编辑](../../tools/hcsn/stateful_linear_operator_20261231_r19/rate_edit_20270101/RUN_ZH.md)、[rate/Fano](../../tools/hcsn/joint_rate_fano_newton_completion_20261231_ed6d/README_ZH.md)、[参数不可辨识反例](../pft_stable_transport_20261230_9712/nondegenerate_fbsde_identifiability_v1/THEORY_V1_ZH.md) |
| Cell/NDU、owner 和原生消费 | [NDU 接口](../../docs/learning/NDU_FBSDE_SPEC.md)、[profile 核对](../cell_system_review_20261231/HCSN_STOPPING_PROFILE_RECONCILIATION_ZH.md)、[Cell/global NDU 缺口](../ndu_portfolio_continuation_20261229/cell_global_ndu_interface_20270101/AUDIT_ZH.md)、[原生主树接线](../cell_system_review_20261231/PHASE_NATIVE_MAIN_INCREMENT_ZH.md) |

等价 FBSDE 改写不会提高已经达到的同一最优值；应当检查可实施信息、原控制约束、误差、求值成本和次优差距。完整费用与风险证据只覆盖声明的模型；设备 NPU/GPU、手机任务、HeptaTrader 收益、foundation/RSI 能力需要各自实际数据和消费者资格。

## 审计与去重范围

原跨仓审计覆盖 41 个可见仓的非原子索引和 33 份消费者源码/规范；固定 `8403ecd7` 的 207 模块由 152 个进度入口及 55 个限定主源补审组成。后续 `27944c9` 分区有 217 个顶层模块、205 份所选旧源 blob 连续性和 1,308 个目录身份重算匹配。上述目录与身份范围不等于所有仓库、分支和证明已完整语义验收。

详细历史见[原完整审计](audit_fbsde_20270101_ee51/AUDIT_ZH.md)、[207 模块进度](audit_fbsde_20270101_ee51/MODULE_PROGRESS_207_ZH.md)、[57 研究线](audit_fbsde_20270101_ee51/research_overview/DIRECTORY_OVERVIEW_57_ZH.md)、[70 提交差量](audit_fbsde_20270101_ee51/continuation_20270101/delta_1ed086/AUDIT_DELTA_ZH.md)与[十模块语义补审](audit_increment_20270102/HCSN_New_Module_Semantic_Review_20270102_ZH.md)。

[整合记录](CONSOLIDATION_ZH.md)与[同 blob 清单](DUPLICATE_BLOBS.json)集中维护来源。先前 46 个闭合工作包保持对象内容，本次另加已知参数事件保持及其原 Colab 资源闭合，共 47 个限定范围；不是 47 个独立实验。活动实现复用原 count potential、物理核与状态类型；冻结算术、不同 wire/profile、独立参考和失败原件保留。234 组同 blob 对应的逻辑额外字节不计为物理空间回收。

旧云请求 UNKNOWN、缺失原件、未确认释放和未通过的任务保持继续列入台账。当前不声明全部 blocker、全部证明语义审计或持续 20 小时工作完成。
