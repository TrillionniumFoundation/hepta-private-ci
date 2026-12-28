# Fit53 F32 目标精度下的 reference 保值修复：单次冻结协议

日期：2026-12-17（America/New_York）。这是观察到前次 F32 失败后的新设计实验，不能覆盖前次负结果，也不是新 holdout。

## 问题与可写范围

前次四臂完整回放中，v2_F32 在 train_06 state 87 将 WAIT 改为 READ。原唯一最大值的余量仅约 1.4552e−11，接近 2^-36 数值 guard；F32 后相对扰动约 −1.7091e−9。不是 exact tie。该变化使原 reference 的 1 个根与 5 个状态在两套 law 下受损。

本次保持三个不变量：所有非 network 物理参数/表不变；W1 只有已声明的 charges 列删除；安全值下限仍是原 FP64 improved reference 的完整状态价值。原 parent 先转成既已冻结的 F32 文件，新的 196 维 head 距离围绕这个实际原生基线计算。W1 列删除仍不计入 head 半径，完整模型修改量另列。

可写共享 head 是 w2[4,48] 和 b2[4]，共 196 字，包含 Q147 与 Belief49。W1/b1 均使用前次实际 F32 文件的数值，不能继续拿原 FP64 hidden 代替。

## 单次算法

1. 核验全部固定输入和同一 CPU 数值 profile。重读原 Actor / 原 physics 闭包，使用原 `represent`，逐状态按原 `tanh(W1 @ [public,mass,bank] + b1)` 运算顺序生成实际 F32-carrier hidden。已有 8,202 个分组和 witness 不搜索、不换标签；若分组内 hidden 或 mask 不再一致则本次失败。
2. 重新核对原 reference 的全部 Bellman 等式及每状态 safe set。沿用固定 reference witness，用同一有向 tanh 区间与二阶上界编译联合凸 QCQP。对每一个 unsafe 动作，不论编号大小，一律要求 **2^-14** 的理论 score 余量。head 半径 4，逐组 Belief logit 信赖域 1。
3. 单次 SLSQP，固定 reference 初始化、最多 200 步、ftol 1e−12、解析目标/约束 Jacobian；不进行神经反向传播。对原连续问题做 Fraction 原始约束检查及非负乘子强凸对偶下界；要求精确可行且 gap ≤1e−8。
4. 只对这一个连续候选做一次 F32 round-to-nearest 存储，完整导出四张量 safetensors，再全部加载为原 Actor 的 FP64 参数。不能搜索邻接字、重复候选、调小余量或退回旧成功版本。
5. 舍入后用相同 frozen hidden / tanh 区间，按 **2^-15** 部署余量再做精确多项式原始检查。所有 trust、半径条件仍须成立。然后唯一一次完整原 Actor 前向，要求原始 FP64 score 词的 witness−unsafe 差逐项至少 2^-15、所选动作位于固定 common safe set，并在两套 law 的完整 DP 中逐状态不低于原 reference。

任何环节失败，保留该候选和诊断，按原结果发表，不自动重试。

## F32 舍入余量的数学依据

所有 hidden 加 bias 坐标满足 |h_j|≤1，共 49 个。连续候选每个 head 系数需满足 |θ_j|<8；实际执行还会逐字核验 F32 舍入误差不超过 ε=2^-22。

对 continuation readout，固定 hidden 下

\[
|q_k(\theta+\delta)-q_k(\theta)|\le\|h\|_1\|\delta_k\|_\infty\le49\epsilon.
\]

两个 terminal score 是 ±tanh(z/2)，全局 Lipschitz 常数为 1/2，因此其变化不超过 49ε/2。STOP 固定为 0。任意两个动作的 score 差变化均不超过 98ε，所以

\[
2^{-14}-98\,2^{-22}=\frac{79}{2097152}
=0.000037670135498046875>2^{-15}.
\]

这里的 tanh 公式是理想数学函数。原 Actor 用 sigmoid 组合并有 FP64 dot/exp 舍入，最终必须通过实际完整 Actor 的每条有效比较和完整价值检查。不能把理想函数界直接当作任意数值实现的证书。

连续 QCQP 的强凸对偶 gap 只约束该次固定连续问题。一次 F32 舍入不会自动继承同样的最优误差界，也不证明离散 F32 参数格上的全局最优。舍入候选的可行性、余量、修改范数和原 Actor 结果分别报告。

## 数据与预算

仅原已曝光 design33：13,452 状态、8,202 组。零新世界、零种子、零 test/Fresh128 读取、零统计 alpha 消耗。前次 F32 缓存作为已曝光失败比较，所有 SHA 绑定；无架构或 witness 搜索。

单次 continuous solver，180 秒独立硬上限；外层进程组 300 秒硬上限。最多 13,452 次原 represent、13,452 次原 Actor.predict、66 次完整固定策略 DP、26,904 次精确状态更新；对原 reference、parent、旧 v2_F32 共 80,712 个保存状态值做 Bellman 直接代入。保存全部输入、精确问题、乘子、连续和舍入候选、每状态前向与完整值。

计算使用与前次四臂相同的单线程 CPU profile。原生 owner / 真实 complete-episode provider 已交另一路并行资格；本实验自身不宣称 HIA 全模型执行、未知 law 保证、FullHX packet 解码或交易部署完成。
