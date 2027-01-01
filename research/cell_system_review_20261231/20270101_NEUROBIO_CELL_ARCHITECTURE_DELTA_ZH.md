# Hepta 仿生 Cell 系统：2027-01-01 独立增量审计与可证伪研发门

> 状态：研究/工程提案；不是已经通过的生产实现或 RSI 资格。审读目标：`main` 观察到 `c163eab353dd98356bfe4a7c7d5dd99355f91943`。此文未重新编译全仓，也未启动 Colab/Kaggle；已有历史测试仅引用其原记录。

## 1. 架构决定与不变量

保留既有 CellKernel、CellOwnerJournal、witness、single writer、role binding、NDU/learning artifact 的唯一权威边界，**定向升级，不全仓推倒重写**。共享核不等于共享可变状态；分裂仅共享不可变权重 artifact，各代独立持有时钟、belief、facts、history、lineage 和 checkpoint。角色不得因为增加名字而获得新的外部授权。

建议共同干细胞定义为带类型组合，而非唯一动力方程：
`Stem=(continuous HCSN family, exact facts/program, belief posterior, typed ports, immutable weight bundle, authenticated owner)`。
连续家族至少允许 phase CTMC、确定性 refractory/age 和其他经过验证的 renewal dynamics；不同物理时钟语义不可通过相同向量形状强制合并。真实自然语言/视觉/语音编码器与解码器是外接能力门，不在本提案中假定已完成。

## 2. 细胞类型：维持现有 7 族而非拍脑袋无限增加

| family | 首个生产切片 | 核心因果对照 | 尚需证明 |
| --- | --- | --- | --- |
| PERC | shared feature artifact 与带版本局部适配器 | 同参数冻结 encoder、随机教学信号 | 自然模态分布迁移、旧任务保持 |
| MEM | 事实精确保真 + episode provenance + 选择性 replay | 同字节原始检索、随机 replay | 跨会话/删除/冲突的回溯保真 |
| PRED | PhaseBelief/TemporalV2 多时距预测 | EWMA/强 Bayes/GRU、真实不规则时钟 | 校准、OOD、低成本重放 |
| CTRL | 已有合法 native router + abstain + 预算 | 固定/随机路由、等调用成本 | NDU 含通信/验证/存储总成本 |
| ACT | typed proposal -> 原有 effect owner 的真实执行回执 | 无学习/反馈错配 + ACK 丢失 | exactly-once 外部影响的 reconcile |
| VERIFY | 独立 outcome/evaluator + 未来窗口 | 同源自评、证据错配 | 实际误采纳率与统计可信区间 |
| LEARN | 原 Cell action-history -> credit -> candidate -> CAS adoption -> cold use | 错位/置乱反馈、冻结 learner | 跨版本收益与 multi-generation RSI |

Communication 是七族的通用 typed port；homeostasis、astrocyte-like 慢巩固和结构可塑性应先作为横切机制，除非出现现有合同无法表达的独立状态/学习规律与同预算收益。角色/实例数量按预算和证据决定，不预先分配七种模型各一个进程。

## 3. 来自最新计算神经科学的具体设计启发

- MICrONS 2025 功能连接组记录跨区域大量神经元及突触连接；同类响应偏好连接启发稀疏且按功能形成回路，但结构连通**不等于**最优 AI 路由。
- Nature 2026 的多模态神经细胞类型研究把转录组、形态、电生理、长投射关联起来；软件 Cell 分类也应依据**状态动力学、学习规则、输入/输出和可观测功能**，不是单一标签。
- Nature Communications 2026 的树突计算工作启发细胞内部增加有界多隔室/稀疏局部集成机制；需用等参数、等激活、等带宽与强 attention baseline 实验，不从生物类比推断优越。
- 2026 持续学习研究揭示 shared edit 的稳定性-可塑性冲突；Hepta 必须保护老任务、隔离 role-local patch、保存来源，并做独立时间外测。

来源：https://www.nature.com/articles/s41586-025-08790-w ; https://www.nature.com/articles/s41586-025-08840-3 ; https://www.nature.com/articles/s41586-026-10424-8 ; https://www.nature.com/articles/s41467-026-77929-8

## 4. 数学研究目标（待独立证明）

带预算的事件驱动 Cell 网络可以写为：
`x_i(t_k^+)=F_i(x_i(t_k^-), u_i(t_k), m_{j->i}(t_k), theta_i; Delta t)`，
其中外部事件、进程到达和 Cell 内部续流时间分别保留。路由边 `E_t` 与细胞版本 `theta_i` 的变化是持久化、受审查的独立事务，而不是普通数值更新。

候选演化 objective 应是
`Delta J = E[U_future(candidate)-U_future(parent)] - C_inference - C_memory - C_verification - C_search - C_migration - C_effect`。
应以任务为实验单位、未来新 episode 为评估样本，并限制最差子组损失；若仍缺成本，写 unknown 而非 0。

对于带压缩的动态回路，局部稳定性不足以保证总体稳定。提出足够条件的研究方向：在固定图段内给出每边 Lipschitz 上界和共同 Lyapunov 或小增益条件；每次重接线显式计算迁移算子 `M` 及在途消息延迟；用 dwell time/切换次数预算验证整体增益。精确事实存储是非衰减子系统，不能将其假装成严格收缩网络。

RSI 必须追踪 `(theta_n, phi_n)`，其中 `phi_n` 是候选生成/编辑器自身的版本；比较固定父编辑器与改变编辑器的后代，验证学习**学习方法**是否进步。有限实验不能证明无界无限改进。

## 5. 当前可确认的 blocking chain（不冒称完成）

1. PhaseBelief 真实 Agentd admission、model-port、经验校准、后继应用与跨进程冷恢复；现有 journal 通过不等于端到端生产。
2. 原 Cell action commit 到独立 actual outcome/episode、延迟历史 eligibility 的同一 owner 身份关系；不得把当前 shared journal head 伪装成旧 action frame。
3. 唯一 LedgerWriter 的 current active projection 与 artifact/CURRENT 原 owner 在 propose/adopt 时重新核对；拒绝 stale source、revocation、跨 boot 错钟与重复动作。
4. HCSN/Temporal 不允许冒用 Sparse eligibility；为不同动力 family 提供真实 credit adapter 和重放/状态迁移证明。
5. 真实多模态 Encoder/Decoder 和端侧执行器能力，需单独的可复现任务成功率、延迟/电量、失败恢复证明。
6. 原生 HIA ABI 必须逐 kernel 冻结输入布局、舍入/溢出、别名、buffer 归属、runtime/compiler 二进制身份，做 Rust oracle/HIA 差分、冷进程和极限测试；不能以 scalar HIA 成功代替全调用链。
7. 确认实验至少比较强 Bayes/EWMA/GRU/Transformer 或适当 SNN/状态空间基线，并同预算冻结回归/成本门；此前 R4 候选已有质量门失败，必须保留阴性证据。
8. 结构可塑性须证明分裂迁移、共同祖先信息去重、迟到消息、同刻 observation、fence/CAS、失败回滚与策略收益。
9. 多代自主 RSI 要有真实未来任务、祖先/后代 learner ablation、净效用和 cold next-use 证明；现阶段不应标为 closed。

## 6. 最短执行顺序与交付标准

先复用 `research/cell_system_review_20261231/CELL_FAMILY_EXPERIMENT_PLAN_ZH.md` 中的七族矩阵，不另造规范注册表。第一条生产纵向切片是 `MEM retrieval / PRED phase -> CTRL route -> ACT receipt -> VERIFY actual outcome -> LEARN edit -> authorized adoption -> next invocation`。并行推进 PERC 自然输入、HIA 数值/ABI 与强基线实验；在一个真正的 source-verified outcome 前，不先扩成复杂自治 rewiring。

对于每个 blocker，闭合证据至少包含：精确 commit/runner/dependency 身份，实际输入/输出样本，失败用例，原生构建与测试退出状态，正负对照，对应不可变 artifact，实际消费版本，外部任务结果及成本。云端资源优先 HeptaRuntime 的 Colab/Kaggle，但只在实际 job 被分配和结果回收后报告成功，不能把计划或待排队写作执行。
