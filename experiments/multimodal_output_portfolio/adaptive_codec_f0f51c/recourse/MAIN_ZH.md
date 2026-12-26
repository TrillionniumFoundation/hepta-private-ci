# 主线增量对输出组合问题的含义

本次从 [e97eadd7](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e97eadd75d6da5222614c97b18b021cb025544c8) 复核至 [49b9125c](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/49b9125c1ada1a8ecf43be6065442b668c28d937)。全部 144 个新增与 2 个修改路径均在同一 WSP 研究目录。读回 144 个不同的 Git 文件对象，合计 1,975,035 字节，核对 blob 标识。除发布清单本身以外的 145 个条目均与[发布清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/49b9125c1ada1a8ecf43be6065442b668c28d937/research/wsp_continuation_20261225_3b67/MILESTONE_18_PUBLICATION.json)的路径、大小、对象号与 SHA256 相符。没有修改本实验使用的主线神经元或反馈会话。以下数值来自仓内原记录。本次未重新发起原 WSP 训练或服务作业。

- [原生 LDL159](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/49b9125c1ada1a8ecf43be6065442b668c28d937/research/wsp_continuation_20261225_3b67/native_lsq159_train_fixed_lambda_recovery_v2/RESULTS.zh.md) 在已选 λ 和保存的训练 Gram 上返回 159 维残差，二次目标差距上界约 1.89e−15。这支持把特定的连续子问题交给 HIA。没有测量更新后模型质量或对照反传训练时长。
- [E6 重建](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/49b9125c1ada1a8ecf43be6065442b668c28d937/research/wsp_continuation_20261225_3b67/e6_core_gauge_bridge_v2/RESULTS.zh.md) 在 554 个保存状态上核对了行动，4,332 个参数梯度有限，12 个坐标与两个步长的差分均通过。尺度冗余提示要检查动力学可识别性。该模型与本次多模态 HCSNQ001 的状态和参数化不同。
- [E6 动作表替换](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/49b9125c1ada1a8ecf43be6065442b668c28d937/research/wsp_continuation_20261225_3b67/e6_saved_train_antichain_v1/RESULTS.zh.md) 对 128 个训练世界和七个时点复核了 896 次概率替换。七个方案的改进下界均为正。最后时点的七个终端切换在固定解码器下无法通过修改继续动作头完成。动作表可改、可由给定网络实现、在未见任务上改善，三项应分别验证。

## 在本题能精确移用的部分

本题用[公共环境分格的递归效用](BELLMAN_ZH.md)，WSP 报告使用均值、全局 CVaR 和调用次数。不能将其风险改善量直接加到这里的 J。可移用的做法是先检查互斥历史的可见性与覆盖，再以完整评价量核对联合替换。

设在同一初态 $b$ 上，原规则的内层值为 $H_b$。一组被修改的可见决策历史两两互斥，且这些历史之前的规则保持一致。则其对应的细分状态集合互不相交。把各个被修改子树产生的内层变化记为 $d_{bi}$，含终值、已用费用和读取位数的变化。令 $d_b=\sum_i d_{bi}$，则精确增益为

$$
\Delta J=\sum_b P_b[(1-2\chi H_b)d_b-\chi d_b^2].
$$

将各单改动的 J 增益相加会漏掉 $-2\chi\sum_bP_b\sum_{i<j}d_{bi}d_{bj}$。同向改进时直接相加会高估收益，符号相反时方向可逆。若同时修改祖先和后代，需要重新构造到达集合。若同时改模型权重，则所有未修改动作的内容也可能变化，应对重算后的全部终点再作同一恒等式检验。固定内容和信号定义后，本实验直接把已求出的有限规则编译执行，避免将抽象动作改进误计为神经权重已经实现的改进。

[有理数验证](interaction.py)固定随机种子生成 128 张完整的四根、四信号、99 动作表。对每个初态先读第一笔采购的信号，再分别将两个互斥子树从单次交付改为追加另一笔并读取其信号。按原策略、单改第一处、单改第二处与两处都改独立执行，逐格纳入信号费用与两层变换。[结果](interaction_v1.json)中 512 个初态的内层可加性与全部联合增益恒等式均精确成立。外层交叉项 59 次为正、69 次为负，最大绝对值 0.002409。用于说明误差方向可以变化，合成表的数值大小不能外推到实测语料。
