# 输出组合协方差的精确准入修复

## 问题与修改

基线 `7f467abbd6d64bf4c939010d2f0863499f3fd09c` 的 `hepta-prompt-optimizer/resource_portfolio.rs` 只检查非负 variance 和 covariance 的绝对上界。原测试中 variance 为 0.25、covariance 为 8，矩阵特征值为 8.25 与 −7.75，不可能是随机变量的协方差。

新私有模块 `resource_covariance.rs` 被公开 `validate_action_risk_profile_v1` 在原有身份、维度、规范顺序和 digest 校验之后调用。它要求 profile 的全部已声明 action 都有完整 covariance，先做精确 Cauchy–Schwarz 检查，再做整个矩阵的半正定检查。risk aversion 为零也不使非法统计量有效。

修改沿用既有 Q32、最大 32 actions、固定 profile digest 和 shadow-only 调用链。没有增加依赖、改变目标、改写 covariance 数值或引入浮点容差。原来的正相关测试改用方差和协方差均为 0.25 的合法秩一矩阵，以及对应的合法候选净收益；两个动作在预算上均可执行，第二个因正相关的边际风险罚项被拒绝。

源码已实现；真实编译、crate 测试、格式与 scoped fix 状态由后续 `COVARIANCE_GATE_RESULTS.json` 记录。写作时尚未将这些执行项计作通过。

## 为什么必须检查整个矩阵

每个二维边际合法还不够。例如

\[
A=\begin{pmatrix}3&2&2\\2&3&-2\\2&-2&3\end{pmatrix}
\]

的三个二阶主子式均为 5，但整体行列式为 −25，特征值为 5、5、−1。全部 pair 都满足 Cauchy–Schwarz，仍不能代表联合协方差。新增测试将该矩阵通过实际 profile 入口送入，要求拒绝整体非半正定性。

## 有界精确算法与证明

Q32 covariance 的实矩阵是 raw 整数矩阵乘以正数 `2^-32`。正缩放不改变半正定性。先除去全部 raw 数值的最大公约数可以降低中间整数大小；对角矩阵直接按对角非负性处理。

整数保持消元的基础是 Bareiss 的 [Sylvester's Identity and Multistep Integer-Preserving Gaussian Elimination](https://www.ams.org/mcom/1968-22-103/S0025-5718-1968-0226829-0/S0025-5718-1968-0226829-0.pdf)，*Mathematics of Computation*（1968）。这里给出本实现对称矩阵、零 pivot 和算术拒绝规则所需的直接证明。

以下消元处理实对称整数矩阵。初始化 previous=1；在第 k 步，以当前正对角 p 为 pivot，对剩余上三角计算

\[
C'_{ij}=\frac{pC_{ij}-C_{ik}C_{kj}}{\mathrm{previous}},
\quad i,j>k,
\]

并镜像下三角，随后 previous=p。所有乘法、减法均用 checked i128；除法前检查余数为零。

证明使用 Schur complement。设当前剩余矩阵 C=dS，其中 d=previous>0，S 为原矩阵对已经消元的正 pivot 变量的 Schur complement。则 p=dS_kk>0，并且

\[
C'=p\left(S_{\rm rest}-
 S_{{\rm rest},k}S_{k,{\rm rest}}/S_{kk}\right).
\]

因此新矩阵仍是新 Schur complement 的正倍数；新 previous=p 保持不变式。实对称块矩阵在正 pivot 下与 pivot 及其 Schur complement 经可逆合同变换等价，所以二者的半正定性等价。

负 pivot 立即证明不是半正定。零 pivot 时，半正定矩阵必须在该剩余行列上全为零：若另有非零 c，则相应二阶主子式为 `-c^2<0`。所以只在整个剩余行列都为零时跳过该坐标，不改变 previous；否则拒绝。该规则支持合法的零方差和奇异 covariance。

归纳至末端，所有被接受的 raw 矩阵都确实半正定。这个结论是整数算法的性质，不依赖一个人为的最小特征值浮点容差。算法不保证观测给出的统计估计本身真实、无偏或可用于新 context。

## 明确的算术范围

输入是 i64 raw 数值，任意单个 Cauchy–Schwarz 乘积都可由 i128 精确表示。后续 fraction-free 消元的中间量可能增长；若 checked 运算溢出或不能精确整除，则返回既有 `Arithmetic`，不会接受、裁剪、投影或用近似负特征值容差放行。

这意味着某些合法但中间整数过大的非对角矩阵会暂时不可用。新增测试保留一个严格对角占优、数学上正定却超出中间 i128 范围的例子，并要求明确返回 `Arithmetic`。该限制不能解释成矩阵不是半正定；未来支持更宽范围时可使用另行验证的任意精度整数实现。

完整 profile 的缺失 covariance 现在在 profile 入口即返回 `MissingCovariance`，包含本次 selection 未使用的已声明 action。原实现只在实际 selection 子集中检查完整性；调用方若持有部分矩阵，必须先提供完整同条件矩阵或明确缩小其声明的 profile。既有完整、合法且可在算术范围内处理的 profile 字节和 digest 不变。

## 验证设计

新增六项行为测试覆盖：

1. 原不可能 pair 与缺失矩阵通过公开入口被拒绝。
2. pair 全部合法但三维矩阵不合法，且风险权重为零时仍拒绝。
3. 奇异矩阵、零方差行列和全零矩阵可精确接受。
4. 在较大 raw 值下，奇异边界前后一单位的区分不依赖浮点舍入。
5. 算术范围耗尽时返回不可用，并保持输入 profile 不变。
6. 枚举对角为 0..3、非对角为 −3..3 的 **21,952** 个三维实对称矩阵，与七个主子式均非负的独立判据逐个比较。

此外修复既有 portfolio 行为测试，使用合法 covariance 展示正相关确实改变选择。实际已执行数量、工具链、源哈希和结果以 gate 记录为准，设计清单本身不算测试通过。

## 闭合范围

该修复堵住了“无法作为联合协方差的矩阵仍进入风险组合”的准入缺口。它不把后续贪心选择变成全局组合优化，也不把静态平方风险罚项变成时间一致的递归 NDU；那些区别及其反例仍保留在仓库审计与 `RESOURCE_DUALITY_ZH.md`。
