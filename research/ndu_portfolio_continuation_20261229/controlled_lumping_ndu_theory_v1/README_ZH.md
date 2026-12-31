# 受控状态合并与 NDU 误差传播

阅读入口为 [CONTROLLED_LUMPING_NDU_THEOREM_V2_ZH.md](CONTROLLED_LUMPING_NDU_THEOREM_V2_ZH.md)。两轮独立审阅与 ROOT 复核已通过。本包为 SOURCE_ONLY，给出有限细模型与粗模型的精确闭合、连续值稳定性及有限网格策略误差；没有识别实际 HCSN 转移率或运行新资格。

## 精确闭合

同一粗类的细状态必须具有匹配的有限动作标签、真实可行性和执行语义。对每个动作，运行项和跨目标类聚合率相同，当且仅当该动作的细算子在所有提升值上等于粗算子。

这个必要充分条件逐动作成立；取最大后的算子可隐藏被支配分支，不能把前者升级为后者的必要条件。类内跳跃的提升值跳幅为零，也不免除真实费用、预算或未来动作影响。

Euler 网格中须把类内跳跃概率与细自环相加才得到粗自环；该核不是精确有限时间 CTMC 转移矩阵。闭合条件下，均值、方差、运行项和隐式逆一致，粗模型按剩余层/状态选取的实际最大动作可提升为细模型最优有限网格策略。

## 闭盒与误差

细、粗及近似终值都必须位于各自闭盒，参数满足原单调性、收缩与概率合法条件。V2 补齐此终值域，V1 与盒外反例仍保留，不外推到全空间。

运行项误差 εr、跨类聚合率 L1 误差 εq 给出连续缺陷 εr + (M + βM²/2) εq。收缩分别传播终值误差与累计缺陷；有限动作最大值不引入动作数量因子。

有限网格还须保留 Var/δ = Γ − δb² 的 Euler 修正。论文得到值误差 EN，以及粗最优策略在真实细模型上的 regret 上界 2EN。该取得结论限已定义的有限层、有限状态和匹配动作，不能充作一般部分观测或真实连续 HCSN 的全局最优控制证明。

## 与系统状态及实际证据的关系

encoder 维数、cell 名称、相同摘要或相同输出不证明率闭合。context、预算、未确认输出及模型/价格版本若影响后继，须纳入状态和聚合条件。“七类模块”不自动等于七个受控动力学等价类。

真实有限率、运行项及其一致误差仍需识别。数值舍入、根残差、离散化、率估计与条件律误差各需独立证据。固定 108 例实际资格属于另包；本稿及独审形成时未确认其执行。本包没有新增模型、ODE、求根、训练或媒体读取。

## 版本与来源

[history/v1/CONTROLLED_LUMPING_NDU_THEOREM_V1_ZH.md](history/v1/CONTROLLED_LUMPING_NDU_THEOREM_V1_ZH.md) 保留原终值域缺口；[精确版本差异](history/CONTROLLED_LUMPING_V1_TO_V2.patch) 展示标题与闭盒域补充。二十二个 display 数学块及原误差常数未改。

全文独审为 [reviews/v1/CONTROLLED_LUMPING_REVIEW_V1.json](reviews/v1/CONTROLLED_LUMPING_REVIEW_V1.json)，四项差异检查为 [reviews/v2/CONTROLLED_LUMPING_DELTA_REVIEW_V2.json](reviews/v2/CONTROLLED_LUMPING_DELTA_REVIEW_V2.json)。共同 [审阅读报](../theory_reviews/compute_choice_and_controlled_lumping_v2/READOUT_ZH.md) 保留未运行的符号反例，检查次数不作为实验次数。

共同 [ROOT 门](../theory_reviews/compute_choice_and_controlled_lumping_v2/ROOT_PUBLICATION_GATE_V2.json) 与 [PUBLICATION_MANIFEST_V2.json](../theory_reviews/compute_choice_and_controlled_lumping_v2/PUBLICATION_MANIFEST_V2.json) 绑定全部原件和小提交映射。来源索引保留原绝对路径，不复制外部论文、不改旧实验、不声称已知真实 HCSN 生成元。
