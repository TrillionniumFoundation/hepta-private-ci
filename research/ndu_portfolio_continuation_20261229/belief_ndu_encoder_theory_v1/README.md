# Belief、encoder 与有限策略 NDU：已审数学源码

本目录保存一份有限时域的数学稿、其精确源码依据、完整独立审阅及 ROOT 后续接受记录。独立审阅完成 29 项数学与接口检查、90 项元数据检查，未发现必须修改的问题；本次出版没有运行候选、参考算法、神经模型或新的数值实验。

## 已接受的结论与条件

正文使用质量加权坐标 `F_h = w_h u_h`，在共同不变锥上处理零质量分支，并给出固定有限深度的路径律误差到价值误差的界。该价值界不依赖最小分支概率；单独的 Bayes 梯度条件数仍是另一项问题。

Encoder 初始 belief 误差与受控联合核误差的推导比较同一个完整的可见历史策略空间，包含零概率分支、相同的可见记忆、终端评分及费用口径。统一模型误差覆盖各个完整策略时，才能得到相应的选择策略 regret 界。统一 Bellman 残差和同一 critic 上的 actor 贪心误差有各自的条件；训练样本上的平均残差不能替代这些统一条件。

条件包括有限时域、有限且非空的动作和观察集合、共同不变区间，以及正文列明的 `rho > lambda >= 0`、`Delta > 0`、`beta >= 0` 和 `beta*M <= 1`。有限深度常数可以随深度增长，因此本稿没有给出任意长时钟的统一校准结论。

## 阅读顺序

- [正文](source/BELIEF_NDU_ENCODER_AND_POLICY_V1_ZH.md)给出定义、反例、证明和实现接口范围。
- [独立读报](independent_review/READOUT_ZH.md)概述已核的数学内容与边界；[完整独立审阅](independent_review/INDEPENDENT_MATH_REVIEW_V1.json)保留 29 项逐项结论。
- [ROOT 接受记录](ROOT_ACCEPTANCE_V1.json)记录全文审阅后的出版接受。
- [原件交接索引](PUBLICATION_HANDOFF_V1.json)逐件列出 20 个原件的路径、长度、SHA256 与不可变 Git blob；`source/basis/` 中的 Rust/Python 文件是被审正文所引用的精确快照。

## 历史状态和证据边界

作者原文件中的 `SOURCE_ONLY_PENDING_INDEPENDENT_MATHEMATICAL_REVIEW` 状态保持原字节。后续独立审阅和 ROOT 接受另行附入，没有追改冻结稿。原作者在首次冻结前更正 quadratic critic 接口的记录也保留。

独立审阅曾因本地 executor key 变化无法启动一次补读，随后通过不可变 Git blobs 完成全部 15 个来源原件的身份核对。审阅没有声称那次本地 after-hash 成功。本次出版再次只读核对全部 20 个原件的字节、行数和 SHA256，并在提交后逐文件回读。

自然 encoder 的充分性、真实条件律校准、物理成本误差、完整浮点外包误差和全局神经参数最优性仍未闭合。这里保留原有未知字段，源码依据与实数定理不会补成新的实际实验结果。
