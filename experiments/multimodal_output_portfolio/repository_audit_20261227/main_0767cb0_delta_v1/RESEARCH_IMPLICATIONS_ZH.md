# 最新 main 研究增量与本任务的关系

观察版本：`0767cb0774c4ef2829f6b432d2f503ae95d9851e`。相对上次固定main，新增3个提交、68个文件、623411字节，全部位于`research/wsp_continuation_20261226_29b5/`。没有修改原执行接口、hepta-types或其他既有文件。全树清单现为20654个blob、2821个子目录；根及全部2821子目录的Git树身份已独立重算。

这代表全仓路径与字节身份覆盖，不等于20654个文件都做过同等深度的语义审读。本次深读研究进展、权重编辑约束、Direct/Adam对照、两次新样本评价、HIA时钟门和第三次FOSD方案；新68文件均已完整取得并核对Git blob。

## 一、三个模型不能合并为一个进度数字

main记录的Pocket4 Laya模型约321.9M基础参数与2379个adapter标量；E6研究Actor为4332参数；HCSN的8个cell、166参数和其他输出任务是另一对象。Pocket4文件头审计不能替代当前训练进程、评估收益或本任务的全模态训练证明。E6本轮只优化49维共享输出头方向，涉及147个存储坐标，encoder与Belief固定。

本任务的自然输入400状态、22块829263参数、72参数actor、实际四载荷输出也有自己的固定范围。不能把不同模型的参数量、成功项和收益合并成一个“全模型已完成”的结论。

## 二、Direct/Adam对照说明什么

固定TRAIN中，完整单时刻目标与全部保护约束在限定仿射编辑类内不可行。改成可实现的安全停止子集后，Direct与Adam都选择tick4，两个实际改变状态及完整TRAIN收益精确相同；参数向量不同。Adam在同49维方向中进行6144步，对比约束与数据相同。投影的数值容差和约2e-16的名义超限保留，不能称精确多面体解。

第一次新留出使用128个独立IID/OOD配对，即256个world而非256个独立统计单位。Direct在pooled J上优于Adam，但两者相对父模型的mean均下降。Direct更高的J来自费用和尾部风险的变化，不足以满足原四分量质量要求；18项总体联合门全部未通过。内部Direct CPU与Adam含import的总进程成本口径不同，不能相除宣称训练加速倍数。

第二次新留出使用512对、1024个world。原生时钟门精确选择父/候选完整输出，15390次完整prediction字检查没有不一致，但两种gated策略的pooled mean和J在两个law下均下降。30项总体联合门全部未通过。HIA的u64选择器正确，不能据此推出神经模型质量提升。

root的`review_public_summaries.py`已对两次公开有理数包络独立重算：162与270项算术关系通过，18与30项总体门均为0通过；三项预先固定统计族的日志因子条件错误预算有理数检验也通过。该检查没有重新执行私有逐world PMF、真实采样或原生机器代码，因此报告限定为公开算术与绑定复核。

## 三、FOSD方案与递归NDU的接口

第三项冻结方案只在父策略继续、候选立即停止时比较own-law完整条件收益分布。若在所有联合支持阈值上满足一阶随机支配，首次分叉历史构成前缀反链，在同一可信law下可推出根收益分布支配、mean不降、损失CVaR不增，以及原环境调用路径缩短。

这个证明需要同一个law，不能迁移到独立环境；main已保留模型失配导致真实J下降的精确反例。辅助PMF推演、候选提案、guard本身的成本也必须计入实际资源。当前第三项是冻结的待验机制，没有本次新结果。

main这里的`mean-CVaR/4-calls/100`不是本任务的状态相关递归NDU。可以吸收“全局目标、真实费用、冻结候选、独立law、严格静态基线”的评价原则；不能把这个标量改名后宣称已经求解NDU FBSDE。

## 四、对当前硬输出任务的直接行动

最新G的实际硬输出表显示：两个输入的全部21路径净收益被同owner静态严格支配，最佳差均为1/2000。新递归NDU支配定理直接处理当前C0，而不是沿用外部CE结论。固定这组生成器时，额外路由优化没有改变该实数上界的可能。

因此继续72参数梯度读回是训练接口验证；下一轮收益实验必须改动实际输出能力或实际费用来源，例如生成头对物理状态的有效响应、可见信息的表示、具有正边际质量收益的精炼动作。每次改动仍需要同预算静态训练对照、真实硬输出评分及预先固定未见样本。HIA应先用于已定义清楚的数值算子与调度边界，再衡量端到端成本和质量；整数门通过不等于浮点NDU全栈完成。

## 来源

- [main完整新增研究目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0767cb0774c4ef2829f6b432d2f503ae95d9851e/research/wsp_continuation_20261226_29b5)
- [Direct与Adam对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0767cb0774c4ef2829f6b432d2f503ae95d9851e/research/wsp_continuation_20261226_29b5/comparison/E6_Direct_Adam_Comparison_20261226_ZH.md)
- [原生时钟实际评价](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0767cb0774c4ef2829f6b432d2f503ae95d9851e/research/wsp_continuation_20261226_29b5/clock_scope/audit/E6_Native_Clock_Ablation_Audit_20261226_ZH.md)
- [FOSD证明范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0767cb0774c4ef2829f6b432d2f503ae95d9851e/research/wsp_continuation_20261226_29b5/model_fosd/INDEPENDENT_PROOF_SCOPE_ZH.md)
