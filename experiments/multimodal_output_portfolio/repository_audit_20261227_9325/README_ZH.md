# Hepta 全模态输出组合与 NDU：研究审计索引

本轮先完成main c185339f的全仓结构核验，再补审0b508458，随后固定补审至 **0ee2e903989acacb471fdb183b163f6d6208fd88**。最终完整清单含 **22,062个文件**，由所有叶子重建的Git根树 **676c713ae14facacf6a364e2d0ad8cfb23341744** 与提交匹配。语义深入审查聚焦NDU、四模态训练、HCSN和运行时；结构清单不等于逐行语义审核。

## 正式报告

1. [范围、当前进度与基线](01_SCOPE_ZH.md)。
2. [初值、受控输出过程、递归 NDU、HJB、梯度与有限菜单全局优化](02_MODEL_ZH.md)。
3. [实际实验、严格区间、真实 MM4 反向、监督 terminal 与一次联合更新](03_RESULTS_ZH.md)。
4. [最新 HCSN 事件骨干、三状态控制组件、HIA 与实施接口](04_ARCHITECTURE_ZH.md)。
5. [实际执行、编码语义、成本与原目标的剩余缺口](05_EXECUTION_AND_GAPS_ZH.md)。

## 新实验入口

- [标量完整 NDU 反向](../full_ndu_pullback_20261227/)。
- [离散硬输出分布梯度](../hard_output_gradient_20261227/)。
- [KL 近端、神经投影及严格区间包围](../recursive_hard_law_control_20261227/)。
- [实际 MM4 原生反向与可携带完整梯度导出](../mm4_native_reverse_20261227_9325/COMPACT_EXPORT_ZH.md)。
- [固定 SSE／文字概率监督 terminal](../supervised_sse_terminal_20261227_9325/)。
- [真实 B2 一次联合更新与独立完整读回](../supervised_joint_once_20261227_9325/README_ZH.md)。
- [同起点独立 Direct 训练与完整原档独读回](../supervised_direct_once_20261227_9325/README_ZH.md)。
- [冻结codec的数值质量归一化与ASCII补全范围](../n7_metric_scope_20261227_9325/README_ZH.md)：保留原主指标，明确可见位置贡献与真正的生成空间。
- [保存硬输出表的精确费用支配与路由收益上界](../routing_ceiling_20261227_9325/README_ZH.md)。
- [连续生成速率、预算影子价格和启动决策的精确配置器](../continuous_budget_portfolio_20261227_9325/README_ZH.md)。
- [配置器的边际价值误差、近似求解与保守执行界](../continuous_budget_portfolio_20261227_9325/PERTURBATION_AND_DUAL_ZH.md)：精确原始—对偶检查及实际32实例验证。
- [两原子 NDU 的全实轴单调、收缩及生成时钟局部一致性](../c0_time_consistency_20261227_9325/THEORY_ZH.md)。
- [真实32个C0条件律的独立读回与非凹性补充](../c0_actual_law_readback_20261227_9325/README_ZH.md)：全部原字有理条件通过，单调收缩与全局凹性分别处理。
- [原 N7 四臂的实际生成与独立全产物读回](../n7_original_GR_actual_20261227_9325/STATUS_ZH.md)。
- [原 N7 四臂实际 S 评分及完整独立读回](../n7_original_S_actual_20261227_9325/README_ZH.md)：保留开发所选静态臂相对原静态臂的负结果，与新 Direct／static15 分开。
- [联合／Direct 新候选的冻结来源与 G 启动快照](../n7_joint_direct_frozen_20261227_9325/STATUS_ZH.md)。此封存包明确未声称 G/R 成功，后续实际完成将另附结果。
- [联合／Direct 七窗口实际 G/R 完整成功](../n7_joint_direct_GR_actual_20261227_9325/STATUS_ZH.md)：280包、1,120硬payload，完整原档与独立读回通过。
- [七窗口评分的冻结完整源码和实际接口验证](../n7_joint_direct_scoring_source_20261227_9325/frozen_source/PROTOCOL.json)：使用原固定硬CE、费用、候选及两参与者权重，不以源码验证替代实际评分。
- [评分v1的组合容量问题及修复说明](../n7_joint_direct_scoring_source_20261227_9325/V1_CAPACITY_REVIEW_UPDATE_ZH.md)：在T前发现合并证明超固定节点上限，v1不得用于执行；完整分文件保存的v2单独冻结。
- [评分v2完整冻结源码、实际资格与正式独立审查](../n7_joint_direct_scoring_source_v2_20261227_9325/README_ZH.md)：完整逐文件证明保存，不改变评分、候选、费用或节点上限。
- [实际目标运输与T安装闭环](../n7_target_release_actual_20261227_9325/STATUS_ZH.md)：完整gate后35原件一次运输、原T和双档准入成功，评分结果另记。
- [新Joint／独立Direct七窗口唯一实际S](../n7_joint_direct_S_actual_20261227_9325/README_ZH.md)：完整科学执行、双档准入及公开原件，主CE差−0.00744695546218721。
- [新S独立218项算术复核与全部56付费叶分析](../n7_joint_direct_numeric_readback_20261227_9325/README_ZH.md)：保留两条正external净收益、54条负收益，以及全部七行NDU菜单偏好Stop的差异。
- [N7 与新候选的完整运行源压缩包](../n7_complete_runtime_sources_20261227_9325/MANIFEST.json)。
- [固定更新后的复用与成本分析](../post_update_reuse_assessment_20261227_9325/REUSE_AND_COST_ASSESSMENT.md)。其中 K 步矩阵是下一阶段设计，未增加训练步骤。
- [CPU28 固定环境恢复与真实编码语义](../runtime_recovery_20261227_9325/ENCODER_SEMANTICS_ZH.md)。该目录 STATUS 是封存时的启动快照；[CPU28 完整实际成功与独立读回](../cpu28_actual_20261227_9325/STATUS_ZH.md) 单独保留。

联合更新的真实硬 CE 从 0.8021760375 增为 0.8044550327；同权重最佳静态为 0.8176315271，差距仍为负。96 对变化 payload 全为 numeric，硬文本未变。这是已见开发数据上的有限一步，尚未建立动态方案优于静态、端到端语义训练或通用 foundation 能力。

独立 Direct 的固定 static15 硬 CE 从 0.8158459994 增为 0.8171203397，最佳静态诊断为0.8176203162。旧N2开发保存表的有理数计算证明该两行 paid 分支净值全部低于 Stop；精确的逐行 oracle 增益 (1/2000,0) 又证明额外 critic 费不能由固定16菜单选择收益覆盖。新的连续速率配置器解决明确的对角QP局部问题，未修改两种训练候选或 N7 协议。

新七窗口实际评分已经完成：Joint external CE为0.7092975779241191，独立Direct固定static15为0.7167445333863063；差−0.00744695546218721。内部NDU单列为0.6600817943065472，不能拿它与外部CE混作优势。两参与者簇各占1/2；固定评价和全部静态诊断保留。

## 完整结构证据

MAIN_C185_INVENTORY.json.gz、MAIN_C185_DELTA.json.gz、BRANCH_SCOPE.json.gz、RELATED_BRANCH_DISCOVERY.json.gz 保留原始审计身份。MAIN_0B508_INVENTORY.json.gz 是新完整清单；MAIN_0B508_API_PACKET.json 保留实际 API 输入，update_inventory_0b508.py 读取原清单与新子树、重建 Git 根树并交叉核对完整 176 路径差异。MAIN_0B508_SUMMARY.json 记录实际执行结果。输出使用独占创建；复验应在新空目录保留必要输入后运行，避免覆写历史结果。

后续MAIN_0EE2_*及update_inventory_0ee2.py从已验证0b508更新34条变更，再重建全部22,062叶子。首次基础verifier的版本不匹配失败另存，原c185 verifier保持不变。各版清单均以自己的固定commit为准。

本地共享盘满与容器重建导致部分未推草稿和 L1 小资格原档丢失。105 个已推文件已逐 blob 恢复，完整科学原档在 ROG 留存。恢复记录为 PUBLISHED_FILES_RECOVERY.json；本报告据保留来源重新编写，不冒称未保存草稿逐字恢复。
