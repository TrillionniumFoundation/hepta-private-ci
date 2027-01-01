# 最新上游增量与当前WSP实验的对接

固定main为e033eec5cf03dbd1328af8dc872928024f7f46a8，较997da698前进119个commit。比较API只返回300文件，本次定域读取12份原文；CONTROL阅读相关更新章节，其余11份全文读取。逐份不可变链接、字节数及SHA见[SOURCE_BINDINGS.json](SOURCE_BINDINGS.json)。没有重跑上游实验或声称全仓增量已经审完。

## Belief与Reset

新PRED报告在两族各64个原seed及完整镜像上比较同一RegimeBelief的rho=0与1/128。全时点准确率改善分别为0.09765625与0.0732421875个百分点，终点各增加3/64；真实参数oracle的条件风险仍更低。镜像不增加独立样本数，终点经验分数高于oracle也不代表条件期望更好。

12假设bank不含真实p=.8、h=.125/.25。局部reset为(1−rho)J(theta,z)+rho*pi(theta)J_z(z)：保留符号边缘，改变参数与符号相关性，不能视为清空隐状态或随意与hazard传播交换。差距还含参数未知、支持错配和有限历史估计，不能只归因于reset。

当前354约束下的末次观测权重端点仍先验证；若质量不足，下一方向是观察驱动的参数支持及联合后验。把真实参数直接放进bank只能作为使用特权信息的机制消融。

来源：[PRED实际](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e033eec5cf03dbd1328af8dc872928024f7f46a8/research/cell_system_review_20261231/pred_fresh_diagnostic_r1/RESULTS_ZH.md)。

## 观察反演的条件

原二值HMM有R_k=s²a^k（k≥1），a=1−2h、s=2p−1；正域中a=R2/R1、s²=R1²/R2。R0恒为1，零矩和标签方向须单列。上游28,672条有权路径、29,581项精确核验是概率空间穷举，并非新市场样本。

有限样本先把同时矩区间与总体可行域相交，再对整个集合反演。S=296的设计依赖真实信号下界和独立创新，不能直接套用现有64seed或重叠金融窗口。轨迹共享潜参数的混合反例说明两矩拟合不等于模型检验，不能把截断后的噪声比值直接写成可靠权重。

来源：[数学与实际边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e033eec5cf03dbd1328af8dc872928024f7f46a8/research/cell_system_review_20261231/pred_moment_identifiability/RESULT_ZH.md)。

## 全局NDU与HIA

H36新数学给出完整声明图的仿射上下包络、真实slot下的WAIT尾部和带具体政策的下界。数学审查已通过；CONTROL报告实现及8项低层普通测试通过，完整2478节点public entry和真实owner仍未执行。其递归h逆算子、逐槽费用和服务成功条件与本任务全回合平方根方差目标不同。本轮辅助网格二阶误差界不能直接替代该递归求解器。

最新bulk完整帧报告已核出Q=[1/2,1/2,413/512]、15路径节点及原owner关闭，并保持原10M CoreVM门；旧R2超步失败保留。固定hazard=0停止Bellman的资格不覆盖一般NDU、当前市场模型或任意HIA输入。

来源：[当前CONTROL](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e033eec5cf03dbd1328af8dc872928024f7f46a8/research/ndu_portfolio_continuation_20261229/CONTROL_ARCHITECTURE_V2_ZH.md)、[完整帧](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e033eec5cf03dbd1328af8dc872928024f7f46a8/research/cell_system_review_20261231/finite_native_bridge/FULL_FRAME_R1_RESULT_ZH.md)。

## 多代采用

新增采用参考报告46项确定性检查通过，实际Agent任务与采用仍为0。已暴露1536面板和Pocket85行不会因加入跨轮错误预算而重新成为独立holdout。实际子系统继续绑定模型身份、数据角色、原失败、完整费用、新确认集和每轮回滚。

来源：[多代采用范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e033eec5cf03dbd1328af8dc872928024f7f46a8/research/cell_system_review_20261231/rsi_acceptance_r0/RESULTS_ZH.md)。
