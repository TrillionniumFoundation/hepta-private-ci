# WSP 连续研究工作区 — 当前 R29

最新进度见 [CURRENT_RESULTS_20270101_ZH.md](CURRENT_RESULTS_20270101_ZH.md) 与 [CURRENT_EVIDENCE_STATUS.json](CURRENT_EVIDENCE_STATUS.json)。本轮包含真实固定权重恢复、PRIMARY12 首轮失败完整保全、ALTER 正常 Colab 与同目标梯度对照、标量 NDU 20 项独审、混合法则/log-payoff 数学 R2 和原生 raw-word48 源审。全部任务级 blocker 尚未闭合；生产采用和实盘交易均为 0。

完整私有原件保存在各 CUSTODY_RECEIPT.json 指向的 Library；新固定恢复不补造旧运行缺失记录。完整文件索引见 ARTIFACT_MANIFEST.json。

## 先前目录说明（保留）

# Weight-Space Programming：当前入口

当前增量 **R28**：83 项正常 Colab 与独审完成、24 项规划界与18项F32锚点组件实际通过，真实两个二维投影完成。新增12维硬约束规划和混合律NDU推导继续审查。以 [CURRENT_RESULTS_20270101_ZH.md](CURRENT_RESULTS_20270101_ZH.md) 和 [CURRENT_EVIDENCE_STATUS.json](CURRENT_EVIDENCE_STATUS.json) 为当前口径，原失败及历史快照保留。

- [83 项实际及独审](ndu_moment_control_normal83_v2/independent_actual_review/REVIEW_ZH.md)
- [真实两组投影](stage_a_remaining_projection_v2/README_ACTUAL_ZH.md)
- [18 项实际 F32 回退](quantized_anchor_fixed18_v1/actual/README_ZH.md)
- [24 项保存件与完整源](ndu_planner_finite24_actual_v1/MANIFEST.json)
- [12 维保护规划](primary12_protected_planner_v1/README_ZH.md)
- [最新仓库与论文](latest_research_update_r28/REVIEW_ZH.md)

## 既有证据索引

更新：2027-01-01 17:18 America/New_York（22:18 UTC）；精确快照见机器状态。本目录保留实际 checkpoint、证明、源码、固定实验、失败与当前范围。

**已完成：**32 独立新种子对、五方法完整后验诊断及独立保存件核验；完整 591,104 对权重的 582 项 HIA native 精确范数运行及私包保全；SCAN 暴露×顺序消融；正常 Colab 上 Dec9 当前源码比较及全部保存结果独审；受保护子空间与母锚预算的价值编辑理论；最新 v3 文献及有限目标字组件核验；85 项目标字离线资格与 Q32 3,444 条记录的实际运行、独审和完整保全；实际 48 维五设计消融与独审；正常 Colab WSP 编译器有限复现、最小修补与独审。**仍开放：**真实 Pocket 新 cohort、完整金融价值消费者、全 A 实际浮点前向域、修复后的完整 Colab 收尾流程、精确作者 REA 会话复现。生产采用与真实交易为 0。

历史 R25：NDU 条件算术核实际 18 VM / 18 native 通过；总体矩界与全局控制证明通过数学复核。Stage A 正常 Colab 在科学提交前拒绝非本任务环境，原失败保留。Pocket4 新观察定位窗口、owner 未登记与行情连接故障。587/NDU 新包保存在 ROG；本地离线使 Library 交付待完成。

新增 R26：联合 587 项原结果的独立保存字节重算通过；原 587/NDU 及新独审三个完整原包均已入 Library。Pocket4 v11 已读到执行校验失败与事件就绪超时，具体执行分支继续定位。二维有理投影及 F32 词提案、83 个固定 NDU 数学病例的源码均通过独立审查，后两者尚未执行。

新增R27：Stage A正常Colab科学结果完成，alpha0两组为空且原二维锚点可行，原控制exit3保留。独立740条约束/708行重算和42病例通过，原冲突行已定位；随后本地ENOSPC使完整投影未完成，失败全包已入Library。NDU gap修正稿独审通过，量化锚路径和仿射完整支付规划继续核验。

## 当前入口

| 内容 | 入口 |
|---|---|
| Stage A 正常Colab实际结果 | [源码与原终态](two_parameter_stage_a_v2/README_ZH.md) |
| 独立重算、42病例及投影存储失败 | [完整范围](stage_a_saved_projection_v1/README_ZH.md) |
| NDU gap修正稿与规划接口 | [证明和独审](ndu_planner_gap_v1/README_ZH.md) |
| 量化锚点有限路径 | [源与证明](quantized_anchor_path_v1/THEOREM_ZH.md) |
| 仿射完整支付直接NDU规划 | [R2数学稿](ndu_affine_payoff_v1/THEOREM_ZH.md) |
| 联合 587 独立保存字节重算 | [完整源与实际结果](owner587_saved_audit_v1/README_ZH.md) |
| 二维精确参数与 F32 词规划 | [证明](affine_cell_planner_v1/PROOF_ZH.md)；[独审](affine_cell_planner_v1/independent_review) |
| 83 例 NDU 固定核验的已审源 | [协议](ndu_moment_control_finite_v2/source/PROTOCOL_ZH.md)；[独审](ndu_moment_control_finite_v2/independent_review) |
| NDU u512 实际原生结果 | [ndu_u512_v1/actual](ndu_u512_v1/actual/README_ZH.md) |
| 全局 NDU 与 Continuation Q | [证明](ndu_global_control_dual_v1/THEOREM_ZH.md) |
| 总体矩域与 cluster 界 | [ndu_cluster_moment_bounds_v1](ndu_cluster_moment_bounds_v1) |
| Stage A 与正常云拒绝 | [调度记录](two_parameter_stage_a_v1/actual_dispatch/README_ZH.md) |
| 新包准确传输状态 | [r25_archive_transfer_state](r25_archive_transfer_state) |
| 本轮完整结果与阻塞项 | [CURRENT_RESULTS_20270101_ZH.md](CURRENT_RESULTS_20270101_ZH.md) |
| 机器可读状态及历史 | [CURRENT_EVIDENCE_STATUS.json](CURRENT_EVIDENCE_STATUS.json) |
| 全研究报告与前序细节 | [WSP_CONTINUATION_REPORT_ZH.md](WSP_CONTINUATION_REPORT_ZH.md) |
| 直接编辑与训练的固定结果图 | [SVG](figures/WSP_FIXED_COMPARISONS_20270101.svg)；[原始绘图行](figures/WSP_FIXED_COMPARISON_PLOTTED_ROWS.csv) |
| Dec9 独立保存结果审计 | [dec9_current_source_v1/independent_actual_review](dec9_current_source_v1/independent_actual_review) |
| SCAN 暴露与顺序消融 | [scan_exposure_order_v1](scan_exposure_order_v1) |
| 最小权重编辑与固定法则 NDU | [protected_value_planner_v2](protected_value_planner_v2) |
| 最新 v3 主文与版本差异 | [vision_repair_v3_primary_review](vision_repair_v3_primary_review) |
| 目标字语义、回滚与统计负对照 | [vision_repair_component_v1](vision_repair_component_v1) |
| PRED 原字独审与实际外部终态 | [pred_saved_audit_v2](pred_saved_audit_v2/README_ZH.md) |
| 实际 48 维五设计诊断：完整结果与源计划 | [当前结果](CURRENT_RESULTS_20270101_ZH.md)；[原计划](representation48_plan_v1/README_ZH.md) |
| WSP 编译器：正常 Colab 实际复现与修补 | [wsp_compiler_semantics_v1](wsp_compiler_semantics_v1/independent_review/README_ZH.md) |
| 固定读出价值归因与受保护参数家族 | [representation48_value_followup_v1](representation48_value_followup_v1/VALUE_ATTRIBUTION_PLAN_ZH.md) |
| 新种子五方法实际结果 | [pred_fresh_seed_v4/actual_root](pred_fresh_seed_v4/actual_root) |
| 目标字 v3：85 项实际离线结果 | [target_word_contract_v3](target_word_contract_v3/independent_actual_review/README_ZH.md) |
| Q32 整数域证明与 3,444 条实际记录 | [q32_negative_brier_v1](q32_negative_brier_v1/independent_actual_review/README_ZH.md) |
| 目标字 IR 初始真实接口设计 | [target_word_ir_v1](target_word_ir_v1) |
| Dec9 两次打包失败与容器保全限制 | [dec9_finalizer_two_failures_v1](dec9_finalizer_two_failures_v1) |
| posterior 两参数族与实际物理映射 | [representation48_two_parameter_v1](representation48_two_parameter_v1/PROOF_AND_PHYSICAL_MAPPING_ZH.md) |
| NDU 完整收益连续性与独审 | [ndu_payoff_l2_w2_v1](ndu_payoff_l2_w2_v1/THEOREM_AND_ACCEPTANCE_ZH.md) |
| 决策分歧与收益尾部传递 | [complete_payoff_coupling_v1](complete_payoff_coupling_v1/PAYOFF_COUPLING_AND_TAIL_ZH.md) |
| 新作者协议与公平比较 | [wsp_literature_protocol_audit_v1](wsp_literature_protocol_audit_v1/README_ZH.md) |
| 联合事务第二次失败原件 | [joined587_v2_failure](joined587_v2_failure) |
| 联合 587 项实际结果 | [joined587_v3_actual_early](joined587_v3_actual_early/README_ZH.md) |
| 联合 587 完整原件保全 | [joined587_v3_custody](joined587_v3_custody/README_ZH.md) |
| 48 维恢复后新独立重算 | [representation48_saved_recovery_audit_v2](representation48_saved_recovery_audit_v2/README_ZH.md) |
| 正值过滤数值界独审 | [positive_filter_roundoff_independent_review_v1](positive_filter_roundoff_independent_review_v1/INDEPENDENT_REVIEW_ZH.md) |
| 文件身份总清单 | [ARTIFACT_MANIFEST.json](ARTIFACT_MANIFEST.json) |

## 两个必须保留的语义纠正

ACT40 的 ACT 选择次数为 0，表示全部 40 行选择 ESCALATE。当前 Pocket 两输出不能改称 BUY/SELL 或 Call/Put。上游新 PRED 协议的原 32 个种子与已执行 cohort 重合；它们继续作为暴露历史。另行冻结的不重合 v4 种子已实际执行，其独立保存件核验已通过，完整私包传输与价值接线继续推进。

## 关联工程

- [heptatrader PR 548](https://github.com/TrillionniumFoundation/heptatrader/pull/548)：实际 checkpoint、母锚几何、Pocket v7/v8 只读当前链与 ACT 说明修正。
- [hepta-runtime PR 764](https://github.com/TrillionniumFoundation/hepta-runtime/pull/764)：原生参数事务、独立范数核验与完整 582 项同图像运行。
- [本研究 PR 8903](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8903)：研究、固定实验和可复核证据。

已完成上传的私包留在 Library；实际48原科学包与新保存件审计已完整进入 Library；新联合587成功包完整保存在ROG，Library传输仍待完成。原联合失败包及其状态继续保留。本目录只发布公共研究源码、合成实验结果及去除凭据/能力字段后的实际聚合。没有用定时续研任务代替研究，也没有把一个长运行当作 20 小时主动研究完成。
