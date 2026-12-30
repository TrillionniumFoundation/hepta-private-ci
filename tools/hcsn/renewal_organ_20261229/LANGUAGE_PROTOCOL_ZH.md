# 直接赋权的七类英语指令路由

先固定 [程序](language_cell.py)，再读取 [JointBERT 打包的 SNIPS 测试集](https://github.com/monologg/JointBERT/tree/00324f60dda4a491b2913bc3065ae93966caea3f/data/snips/test)。事先知道七种意图名称、任务说明和公开 README 中示例，使用自拟句子检验读取和赋权。本次不查看训练集，也不把可能存在于通用语料中的老基准当成绝对未见。只测英文转写的单项闭集分类。没有声音转文字、槽位、拒绝域外任务、实际订票、消费或修改用户状态。

1. 用词汇与短语表构造 257×14 的稀疏整型权重。输入相邻词组成有序短语，按起点分配到两半，各半对同特征只计一次。7 路单词和 7 路短语各列上限 31，除以 32，其余通道为零。父代为已经写好的 0.1B。只新增词汇场、父投影的 14 行左逆、HIA 的两组固定线性行与固定优先顺序。词表和结构显式携带任务知识。先保存再读入，整批前向。
2. 主终点采用 HIA 最终求和后的正确数和七类宏平均 F1，另报混淆矩阵。对照为一类一词、全单词无短语、单半事件、跳过父代直接计算。若任一 14 维坐标恢复误差达到 1/64 或 HIA 输出不同于输入整数的和，程序直接中止。输入经 24 层 FP32 矩阵，再解码，舍入回规定 32 个离散等级。原生 HIA 对两半和两组各取半和，最后乘共同倍数恢复原和。平局由宿主给定顺序处理。
3. 另记录分数至少 10 且首二差至少 3 的选择性结果。在未知意图开放环境中这一条件没有可靠性保证。任何路由均无动作授权。封存预测序列，再读取标签评分。

**文献与来源**　Alice Coucke, Alaa Saade, Adrien Ball, Théodore Bluche, Alexandre Caulier, David Leroy, Clément Doumouro, Thibault Gisselbrecht, Francesco Caltagirone, Thibaut Lavril, Maël Primet, Joseph Dureau. [Snips Voice Platform: an embedded Spoken Language Understanding system for private-by-design voice interfaces](https://arxiv.org/abs/1805.10190). 2018, Privacy in Machine Learning and Artificial Intelligence workshop at ICML. [原始公开说明](https://github.com/sonos/nlu-benchmark/tree/b86ac7f1577868c42158d0dec77db50956046696/2017-06-custom-intent-engines)。样本原文不随分支发布。
