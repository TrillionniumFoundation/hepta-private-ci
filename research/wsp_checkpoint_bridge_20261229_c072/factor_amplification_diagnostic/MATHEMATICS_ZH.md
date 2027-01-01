# 原 checkpoint 因子放大量：执行前数学与范围

本阶段在执行前固定，仅准备一个小型、只读的实际因子聚合诊断；当前尚未运行。它与合成 rank2 舍入反例、此前的实数区间资格分开，不修改任何已封存包。

## 1. 为什么补这个量

对当前研究目录和 `wsp_continuation_20261225_3b67` 的已读源码/报告做定向检索，尚未找到这两个固定 adapter 的同定义精确聚合比值。旧预算源码明确以有效权重范数计费，不以 LoRA 因子范数计费；旧 rank1 舍入反例也不能说明当前实际因子存在相同的数值问题。这不是对全仓库所有历史研究作穷尽性不存在声明。

需要区分两个问题：一般因子表示可以使 merged 与 nested FP32 路径不同；当前这两个固定 checkpoint 的 A、B 是否显示明显的乘积抵消或较大的因子幅度。这里仅给后一问题的精确聚合描述，不为“病态/安全”选择阈值。

## 2. 固定输入

只读原 parent adapter（9,572 B，SHA `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73`）和原 child adapter（9,988 B，SHA `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`），再核原 job/candidate manifest 身份。原 job SHA 为 `22f165d29acf615af26acf361d8b1dbaaa26e6644db443cb1a17ebf04648a1d7`；candidate manifest 是 219,353 B，SHA `4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9`，输入上限预先设为 262,144 B。

| checkpoint / 子层 | A | B | 处理 |
|---|---|---|---|
| parent / scorer.1 | 2×768 | 4×2 | 精确聚合 |
| parent / scorer.3 | 1×768 | 1×1 | 精确聚合 |
| parent / act_head.2 | 无 | 无 | 显式记 adapter absent |
| child / scorer.1 | 2×768 | 4×2 | 精确聚合 |
| child / scorer.3 | 1×768 | 1×1 | 精确聚合 |
| child / act_head.2 | 1×64 | 2×1 | 精确聚合，固定前 64 列 |

这里的 rank 是因子通道参数，不表示矩阵 BA 必定达到该秩。完整 adapter inventory、每个张量 dtype/shape、有限性与 SHA 均检查；不把 parent 缺失 ACT adapter 伪装成一对观测到的零因子。

## 3. 精确量及整数尺度

每个有限 binary32 值精确解码为 `integer / 2^149`。令 a、b 为两个整数矩阵，定义

\[
N_A=\sum a_{ki}^2,\quad N_B=\sum b_{jk}^2,\quad
P_{ji}=\sum_k b_{jk}a_{ki},\quad N_{BA}=\sum_{ji}P_{ji}^2.
\]

则

\[
\|A\|_F^2=N_A2^{-298},\quad
\|B\|_F^2=N_B2^{-298},\quad
\|BA\|_F^2=N_{BA}2^{-596}.
\]

所报放大量平方为

\[
\kappa_F^2=\frac{\|A\|_F^2\|B\|_F^2}{\|BA\|_F^2}
=\frac{N_A N_B}{N_{BA}},\qquad N_{BA}>0.
\]

因 Frobenius 范数次乘性，`N_A N_B >= N_BA`，从而定义时比值至少为 1。程序按整数验证这个恒等尺度和不等式，输出约分后的完整有理数，不使用浮点平方根或近似矩阵乘法。

零分母分两种情况：若 `N_BA=0` 且 `N_A N_B>0`，实数乘积精确抵消，标为 `ZERO_EXACT_PRODUCT_WITH_NONZERO_FACTORS`，比值字段为 null；若二者都是 0，至少一个因子为零，标为 `ZERO_FACTOR_NORM_PRODUCT_RATIO_UNDEFINED`，不将 0/0 写成 1。不存在的 parent ACT 则是第三种独立状态 `ADAPTER_ABSENT`。

五对实际因子共 4,692 个标量；精确 BA 共 7,808 个输出标量、13,952 次标量乘法。另有范数平方、加法、文件读取及摘要。无 SVD、矩阵重平衡、候选构造、base 读取、历史 32 行读取、encoder/PRICE/ACT forward、标签或损失计算。

## 4. 如何解释，不能如何解释

本指标是 Frobenius 因子乘积放大量，**不是已求出的谱条件数**。它同时受因子方向与表示影响：对非零 rank1 外积总有 `||BA||F²=||A||F²||B||F²`，所以其比值严格为 1；这并不排除原生舍入、base 合并吸收、极端缩放或其他数值路径问题。分别记录两个因子的平方范数，是为了不只剩一个无法表达个别幅度的比值。

对 rank 参数 2，比值可能显示通道抵消，但“有限”或“较小”不证明 native FP32 的全部中间值及误差界；“较大”也不直接证明当前 checkpoint 的分类错误由此造成。这里不设病态阈值，不据比值选择编辑或修改训练。有限 binary32 的一般误差也不能被描述为数学无界；零分母状态是这个比例的定义问题，不是观测到推理输出为无穷。

BA 是每个 adapter 相对其 base 的自身实数增量，**不是 child 与 parent 的权重差**，也不是包含 base 的完整有效权重。该诊断不重新判定原 0.5%/0.25% 编辑预算，不替代原 `norm_report` 或此前的资格结果。

## 5. 执行与保留合同

拟在 pocket4 的既有标准库 Python 3.14.4 通道运行一次，512 MiB、单 CPU、nice 15、60 秒；不安装依赖、调用网络、改服务、分配 GPU 或扩资源。通用 bounded-I/O/F16/F32 解码 helper 直接复用前一阶段已审、已做边界控制的原字节，SHA `70154e86fdb28b6ab6fa3f33c529ae51e5ebe5c2a43dd0383912725531c20e3d`，不重复原 79 控制。

输出仅为五组聚合有理数、一个 absent 状态、输入/因子摘要、操作计数和资源/生命周期。所有零分母、失败或超时如实保留；没有按结果改阈值、换 checkpoint、重平衡因子或重跑分支。需在源/协议审查之后才派发，不将准备完成写成实际结果。
