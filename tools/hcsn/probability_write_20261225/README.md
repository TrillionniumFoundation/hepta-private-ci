# 完整 paired 概率目标的 minimax 原型

本目录在残差箱体和 a 行和之外补齐绝对目标 a≥|d|，对应逆变换后的全部概率非负。复用本轮已验证的 Guard 与 ConservedGuard；历史 frozen 来源保持原字节。

## 文件与运行

- polytope.py：无科学库依赖的单行投影和 linear oracle，均 O(k log k)。
- probability_write.py：CPU FP64 ProbabilityBox / ProbabilityGuard，显式接收 base=XW0。
- check_geometry.py：独立活动面枚举及 HiGHS LP / KKT 验收。
- check.py：PyTorch 整体核查及同数据 box / sum / full 对照。
- PROOF_ZH.md：条件、平台公式、证明、复杂度和反例。
- GEOMETRY_MAIN.json：首次纯几何记录，保留原始来源哈希。
- GEOMETRY_MAIN_v6.json：修复巨大冗余 box 容差漏洞后的当前几何记录，含零向量拒绝回归；PyTorch 面板仍独立记录。

在本目录运行：

    python check_geometry.py
    python check.py

完整运行需保留相邻 conserved_write_20261225/conserved_write.py 和 paired_renewal_20261225/active/guarded_write.py。check.py 记录自身和依赖源码哈希。

## 数值合同

输入是残差箱体 l≤T≤u 和配对坐标 base。归一化及非负约束作用于 base+T，不是 T。tensor 仅接受 CPU FP64，每行 2k 列、1≤k≤32；前 k 列为 a，后 k 列为 d。输出逆变换为 (a+d)/√2、(a−d)/√2。空集、错形状、非有限数和非 FP64 输入被拒绝，结果重新核对箱体、楔形约束和行和。概率容限仅由物理质量尺度决定；巨大冗余盒界不会放宽归一化要求。大 base 往返消减造成质量丢失时 fail closed。

投影二次代价保留原 y_d；截断值只是条件最优 d 的辅助变量。丢弃原值会消除真实平台，独立反例明确检查该情况。

## 保证与限制

同数据和约束下，完整目标集合缩小了 adversary 的可选集合，精确 minimax 保证因此不下降。该结论针对受保护线性写入的正则化平方损失，并不保证准确率、NLL、多模态质量或整体训练速度。

目标属于概率单纯形不代表更新后预测也属于单纯形；单 pair 解析反例明确记录该负结果。严格输出可行性需要进一步约束 Δ，目前没有闭合。

几何核逐行执行，未提供 GPU 或大规模性能主张。实数下有限段解精确，浮点验收提供实测误差，不是机器算术的形式化证明。本目录小型数值验收使用合成数据；真实 SHD 对照另存于相邻 conserved_write_20261225 的结果与 evidence。

## 实际验收

CPU FP64、Torch 2.5.1+cpu 的完整检查已通过：54 个独立活动面几何例、16 个十对 LP/KKT 例、9 个 minimax 三方对照；10 个 Torch 非法输入和 5 个几何非法输入被拒绝。投影最大误差1.12e-15、线性目标最大误差8.89e-16、可行性误差0。见 [CHECKS.json](validated_cpu/CHECKS.json) 与 [EXECUTION_CPU.json](validated_cpu/EXECUTION_CPU.json)。

单 pair 解析反例的完整目标最坏保证1.3372583，目标归一化误差1.12e-16；更新后的最小分数仍为−0.1828427。这直接区分了目标概率合法与模型输出概率合法。
