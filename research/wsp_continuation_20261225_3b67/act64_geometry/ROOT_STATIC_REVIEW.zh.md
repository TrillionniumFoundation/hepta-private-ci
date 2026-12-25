# ACT64 几何执行前静审

已完整审读固定 SOURCE（24,384 B，682971a959bd96c14a83de73783ff447643bd64a0274d5aa6cab61145e985630）、PROOF（8,721 B，4f7f8af02996679ea0e7ceccaf00153dea431cde64a955f178c047ed02d1af58）与 PROTOCOL（6,411 B，3ed866c73423ecccfe1ea502928e7b41ae7454efc8c8dbf4ad1117143bcadd6b）。同意依固定协议进行唯一一次有界资格计算。

固定非零反对称 B 时，64 维 A 与间隔向量 v 的映射是双射；保留完整层 512 字分母。child 参考按声明的两个 RNE32 步骤重建，投影后保留 off-rank-one 残差，未将舍入参考直接等同于 W+BA。两个预算中心的 PRICE 保持使用各自仿射约束与被迫行空间范数；平方根采用外包围，空集合单独报告。

精确 rank、整数 Gram 的 74 个 RHS、原方程残差、Pythagoras 和 PRICE 零投影构成计算检查。逐样本区间是共同分类可行性的必要条件，不构造同一 A 同时通过所有行的解。raw tie 归 ACT0，ESCALATE 要求严格负间隔；推荐层分别处理固定 T、5/6、OOD 与向外 log 阈值。

条件机器界仅针对声明的 IEEE 合同及原 gate 与新增精确 layer 预算的交集；原 F64 pow 与实际 softmax 的全域误差没有被假定已经证明。PRICE 理想等式也不等价于实际八字节保持。global gate 被略去只扩大排除用集合，不形成完整 gate 通过结论。

执行限 256 MiB、1 CPU、nice19、90 CPU 秒/110 内部墙钟秒；新增 head、encoder、decoder、backward、LP、候选和 native 调用均为零。正或负结果都保留，失败不自动更改支持、预算、标签或阈值后重跑。
