# 固定 C 终点控制的执行与解析前沿

这组补充全部是数学/源码层分析：0 实际世界、0 Actor、0 DP/LP、0 RNG/native 执行；不修改已经派发的 305 候选或接纳门。

- [分数控制执行合同](FRACTIONAL_CONTROL_EXECUTION_CONTRACT_ZH.md)：固定路径保留率误差 δ 的均值界 μ|δ| 与 CVaR95 界20μ|δ|，逐 law 分开；binary64 参数、有限随机格和实际随机接口的不同合同。
- [同费用三原子前沿](SINGLE_FEE_ABSTENTION_FRONTIER_ZH.md)：STOP/提交三原子 CVaR 的三个仿射分支、精确最优保留率及不可行边界；STOP 不能忽略已发生费用，也不恒为低风险方案。
- [有限公平位的严格双门障碍](FINITE_BITS_STRICT_GATE_OBSTRUCTION_ZH.md)：root 给出的 q=3/4、f=0 反例把唯一可行保留率定为1/15；有限最坏公平位预算只能实现 dyadic 概率。无上限拒绝采样可精确，但不属于当前已验证的 acyclic HIA 合同。
- 独立静审核了前两个证明，指出有限随机格 floor/ceil 比较方向需写清。最终执行稿已按建议补正；原审阅输入快照、输入 pins 和补正记录全部保留。第三篇由 root 提出并由本线程逐步静核，不冒称前一份独审覆盖。所有分析都不是原生执行或真实模型改善证据。

前两个证明的完整报告与六文件归档见 `LIBRARY_RECEIPT.json` / `MANIFEST.json`；第三篇的独立保存见 `LIBRARY_FINITE_BIT_RECEIPT.json`。当前实际305事件的科学协议仍为 `20d0de340d857ee01605ce7120170cf9cc5e812897520d03121707b506b8ac03`；完整双律结果须等其原顺序构造、全局封存和审计完成。
