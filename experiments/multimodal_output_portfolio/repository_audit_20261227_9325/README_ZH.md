# Hepta 全模态输出组合与 NDU：研究审计索引

本轮先完成 main c185339f 的全仓结构核验，随后补审至 **0b508458f7fa0d5b6ac3345eae5100e21929410f**。后者完整清单含 **22,030 个文件**，由所有叶子重建的 Git 根树 **19cae9330095927a5b87c899fd771af12f7fd6ff** 与提交匹配。语义深入审查聚焦 NDU、四模态训练、HCSN 和运行时；结构清单不等于逐行语义审核。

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
- [保存硬输出表的精确费用支配与路由收益上界](../routing_ceiling_20261227_9325/README_ZH.md)。
- [连续生成速率、预算影子价格和启动决策的精确配置器](../continuous_budget_portfolio_20261227_9325/README_ZH.md)。
- [CPU28 固定环境恢复与真实编码语义](../runtime_recovery_20261227_9325/ENCODER_SEMANTICS_ZH.md)。该目录 STATUS 是封存时的启动快照；[CPU28 完整实际成功与独立读回](../cpu28_actual_20261227_9325/STATUS_ZH.md) 单独保留。

联合更新的真实硬 CE 从 0.8021760375 增为 0.8044550327；同权重最佳静态为 0.8176315271，差距仍为负。96 对变化 payload 全为 numeric，硬文本未变。这是已见开发数据上的有限一步，尚未建立动态方案优于静态、端到端语义训练或通用 foundation 能力。

独立 Direct 的固定 static15 硬 CE 从 0.8158459994 增为 0.8171203397，最佳静态诊断为0.8176203162。保存表的有理数计算证明当前 paid 分支净值全部低于 Stop；精确的逐行 oracle 增益 (1/2000,0) 又证明额外 critic 费不能由固定16菜单选择收益覆盖。新的连续速率配置器解决明确的对角QP局部问题，未修改两种训练候选或 N7 协议。

## 完整结构证据

MAIN_C185_INVENTORY.json.gz、MAIN_C185_DELTA.json.gz、BRANCH_SCOPE.json.gz、RELATED_BRANCH_DISCOVERY.json.gz 保留原始审计身份。MAIN_0B508_INVENTORY.json.gz 是新完整清单；MAIN_0B508_API_PACKET.json 保留实际 API 输入，update_inventory_0b508.py 读取原清单与新子树、重建 Git 根树并交叉核对完整 176 路径差异。MAIN_0B508_SUMMARY.json 记录实际执行结果。输出使用独占创建；复验应在新空目录保留必要输入后运行，避免覆写历史结果。

本地共享盘满与容器重建导致部分未推草稿和 L1 小资格原档丢失。105 个已推文件已逐 blob 恢复，完整科学原档在 ROG 留存。恢复记录为 PUBLISHED_FILES_RECOVERY.json；本报告据保留来源重新编写，不冒称未保存草稿逐字恢复。
