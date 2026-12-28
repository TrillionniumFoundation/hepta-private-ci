# LEARN R1 设计的独立审查与解释限定

此目录保存数据读取与科学执行前冻结的原始设计。六份设计、两份冻结记录均逐字保留；下面的解释不改写原文或原始散列。

## 已完成的设计工作

- 固定实际 Sequence Reader 的因果注意力、Q24 运算与舍入顺序，建立 25 个可塑参数的连续仿射 surrogate。
- 给出真实整数 Reader 与 surrogate 的输出/目标误差界、HIA eligibility 的量化误差界，以及离散 box 投影下的有限步充分下降条件。
- 预先固定 8 个 seed、按受试者分开的 T/V/E、两代训练与独立验证门；固定 7 个主方案/基线/消融和共同信息预算，保留实际 CPU、原生调用、发布与控制开销的分别计量。
- 真实采用必须走原 Artifact Owner、参数 Reader、Cell commit、Agentd 与独立 scorer；第二代必须实际加载第一代采用后的字节。固定学习规则的两次权重更新不构成 RSI。

## 两项必须同时阅读的澄清

1. THEORY_ZH.md 第 3 节“对整个 K 一致”的整数前向近似界，准确域是 **K ∩ Δℤ²⁵ 的合法 Q24 参数**，且使用所列固定输入、固定注意力权重与实际舍入顺序。连续 surrogate 在整个 box K 上定义；整数 Reader 不在任意非网格实参数处定义。第 5 节的 lattice 投影证明已经使用合法网格。
2. DESIGN_FREEZE_V2.json 和 ARM_CONTRACTS_V1.md 是数据读取前增加的明确约定：E 只评估 θ₀、第一代实际采用参数、第二代实际采用参数。它们覆盖 DESIGN_ZH.md §8 曾允许额外观察 rejected candidate E 的措辞。被拒候选仍完整保留训练与 V 记录，不能用 E 选择、调参、补跑或改阈值。

## 数学核查范围

本次静态审查检查了固定 W 的精确 eligibility、范数上界 33/32、L ≤ 1057/1024、输出误差 7Δ/4、梯度误差各舍入项，以及从最近 lattice 点性质得到的系数 991/2048。该系数采用 1/(2η)，没有把连续凸投影的 1/η 直接套到非凸网格。

积分 trace 的自保持增益为 1；本版本的有界性依赖固定 16 行、幅度约束和 reset，没有声称其收缩。单个固定 batch 的充分下降条件没有被推广成全训练集、独立 V/E、跨任务或自修改学习器的改进定理。

## 当前执行状态与未闭合依赖

设计冻结时：新公开数据读取 0、新训练 0、新模型执行 0、新 HIA 调用 0。设计 publication 不改变这些计数，也不预先宣布任何实验结果。

后续执行仍依赖：
- R1 参数 Reader 在最终共同源码父提交上的编译、正常路径与故障路径资格；
- 新 HIA eligibility/update 的独立 ABI、逐表达式有符号范围与溢出证明、人工输入资格及实际普通 Reader 对照；
- 数据归档、完整 split/normalizer、所有依赖和 runnable harness 的实际散列；
- 固定科学协议下的首次真实运行与全成本日志。

上游 encoder/adapter 的前向、可塑 Q/K、跨 Cell 信用和 persistent MEM 信用均未由这个 head-local 实验实现。真实递归自我改进还须让学习器本身产生并采用下一代学习规则，在独立 meta-task、等信息与全成本控制下优于固定原学习器；本目录只固定其前置可验证步骤。

## 原始外部材料

数据出处采用 UCI 官方 [Human Activity Recognition Using Smartphones](https://archive.ics.uci.edu/dataset/240/human+activity+recognition+using+smartphones)，DOI [10.24432/C54S4K](https://doi.org/10.24432/C54S4K)。其公开说明是数据结构依据，不是本实验已经读取归档、产生划分或取得表现的证据。其他计算神经科学与工具来源保存在 SOURCES_V1.json，并保留各自证据范围。
