# bounded integer congruence moments：独立静态审阅

## 结论与审阅对象

审阅的候选为 `congruence-work/head_congruence_moments.rs`，8,582 字节，SHA256 `2babe327005b0a5130fff848fe73de3f917f480971c573e707450a62a60fc8ea`。原字节保存在 `head_congruence_moments.rs.txt`，相关既有合同、SDD 类型、ridge 和 CellHead 源身份见 `SOURCE_AT_REVIEW.json`。

没有发现阻断该候选数学正确性或整数安全性的实质问题。本审阅没有执行、编译或修改候选，没有运行科学资格。此结论绑定该源快照，不代表后续 adapter、wire parser、测试或生产调用已经通过。

这一路验证的是原 Gram 的 PSD 核验：原始数值声明满足形状、语义合同及幅度必要条件，另提供一个有界可逆下三角整数矩阵 (C)，使 (B=CGC^\top) 弱对称对角占优。它保持原 (G,b) 和 ridge 目标；没有采用只证明某个加过正则的 Hessian 正定的另一语义。

## 1. 转置、可逆性与弱 SDD 证明

第一轮乘法按 `C[row, inner] * G[inner, col]` 计算 (CG)；第二轮按 `(CG)[row, inner] * C[col, inner]` 计算 ((CG)C^\top)。后一索引确为转置，不是右乘 (C)。原 (G) 先逐项验证对称，整数计算精确，因此最终 (B) 也对称。

代码要求 (C_{ij}=0\ (i<j))，并要求每个 (C_{ii}\ne0)。所以 \(\det C=\prod_iC_{ii}\ne0\)。不需要对角为正，负的合法变换词可以保留。

对弱 SDD 的对称 (B)，令 \(\mu_i=B_{ii}-\sum_{j\ne i}|B_{ij}|\geq0\)，则

\[
y^\top By=\sum_i\mu_i y_i^2+
\sum_{i<j}|B_{ij}|\bigl(y_i+\operatorname{sgn}(B_{ij})y_j\bigr)^2\geq0.
\]

由 (G=C^{-1}BC^{-\top})，任意 (x) 满足

\[
x^\top Gx=(C^{-\top}x)^\top B(C^{-\top}x)\geq0.
\]

因此弱门已经足够；不应把零 margin 改成拒绝。原 (G) 可以奇异，变换后的 (B) 可以有全零行。全零 **C 行** 被非零对角排除；全零 **B 行** 则允许。这两个情况必须区分。

一个纯代数例子是

\[
G=Q^2\begin{pmatrix}1&2\\2&4\end{pmatrix},\quad
C=\begin{pmatrix}2&0\\-2&1\end{pmatrix},\quad
B=Q^2\begin{pmatrix}4&0\\0&0\end{pmatrix}.
\]

这里 (n=4)，原 (G) 非 SDD，但可由四个 feature 均为 (Q/2)、bias 为 (Q) 的行产生；变换合法、margin 为零。这是静态说明，没有在本审阅中执行为测试。

## 2. 完整整数部分和范围

由既有 `HeadLearningContractV1::digest()` 的校验，feature width 为 1 至 64，action 数为 1 至 16。候选进一步要求 (1\leq n\leq2^{16})，因此含 bias 的矩阵维数 (d\leq65)。取 (Q=2^{24})、(M=8Q=2^{27})、(K=2^{20})。原 Gram 和 RHS 每条目都不超过 (nM^2\leq2^{70}) 的绝对值；变换词绝对值不超过 (K)。

| 中间对象 | 对每个条目及任意累加前缀的绝对值上界 | 机器范围 |
|---|---|---|
| 单项 (C_{ik}G_{kj}) | (2^{90}) | 小于 signed i128 上界 |
| (CG) 部分和 | (65\cdot2^{90}<2^{97}) | 安全 |
| 单项 ((CG)_{ik}C_{jk}) | (65\cdot2^{110}) | 安全 |
| (CGC^\top) 部分和 | (65^2\cdot2^{110}<2^{123}) | 安全 |

这里约束的是绝对项之和，故中途发生抵消也不会隐藏更大的临时数。两轮仍使用 `checked_mul` 和 `checked_add`，没有依赖 release 模式溢出行为。

未验证输入中的 `i128::MIN` 通过 `unsigned_abs()` 先进入幅度门并被拒绝，不会先调用会溢出的 signed abs。`i32::MIN` 同样被变换幅度门拒绝。所有直接的 (nM^2,nMQ,nQ^2) 乘法在 n 上限成立后执行，均远小于 i128 上界。

## 3. 非对角总和采用逐减门是正确的

所有单个变换条目虽小于 (2^{123})，完整 off-diagonal sum 的统一粗上界却不能保证落在 signed i128 范围。代码先令 `remaining=Bii` 并拒绝负对角，再对每个 off-diagonal 项执行：

1. 取无符号绝对值；
2. 若该值大于当前非负 `remaining`，立即拒绝；
3. 否则转回 i128 并相减。

这样每一步都保持 (0\leq remaining\leq B_{ii}<2^{123})。在转回 i128 前已经知道幅度不超过 `remaining`，因此类型转换和相减均安全。若所有项扣减完成，最终值精确等于该行 margin；这与弱 SDD 条件等价，没有把数值剪裁成更有利的矩阵。

作为纯范围说明，令 n 达上限，64 个 feature word 都等于 (8Q)，bias 为 (Q)，(G=naa^\top)，且 C 的下三角词均为 (2^{20})。变换末行的对角是 (513^2\cdot2^{104}<2^{123})，完整 offsum 是

\[
513\cdot8\cdot\left(\sum_{i=1}^{64}i\right)2^{104}
=8{,}536{,}320\cdot2^{104}>2^{127}.
\]

这个例子说明“所有输入都在幅度门内”不提供任意完整 offsum 的 signed i128 上界；它在当前逐行顺序下会更早因首行非 SDD 被拒绝。本审阅没有声称该例实际触发了当前代码溢出，也没有把它报告为已发生的失败或漏洞。

## 4. moment、bias 和 RHS 条件

候选保留原 SDD 声明的必要条件：

- 原 (G\) 和 RHS 的形状由固定 d、action 数决定；RHS 为 action-major。
- (G_{bb}=nQ^2)，bias 交叉项幅度不超过 (nMQ)，并被 (Q) 整除。
- RHS 的 bias 分量幅度不超过 (nMQ)，也被 (Q) 整除。
- 其余矩和 RHS 的幅度不超过 (nM^2)。
- sample IDs 非零、无重复；计数在上限内。

新的 PSD 核验不应施加在另一套经过投影或修补的矩阵上。accessors 返回原 (G,b)，这与“把 C 仅作为变换见证、继续在原坐标求解”的方案一致。

这些条件仍不证明有限 Q24 行联合可实现、样本身份真实、数据来自被声明的任务或允许共享。例如 (n=1)、(G=Q^2\operatorname{diag}(0,1))、(b=Q^2(1,0)^\top) 满足 PSD 和当前幅度/整除条件，但任何真实行的 feature 都必须为零，因而真实 feature-target 交叉矩不可能等于 (Q^2)。带正 ridge 的声明二次函数仍可有唯一最优解；它不因此成为真实有限样本 ERM。候选文档已经保留这一区分。

## 5. 复用原 ridge 时的界

后续 adapter 必须把原 (G,b) 交给既有 private ridge view，继续使用相同 objective/prior digest、action 顺序、bias 正则和全局 n。候选本身尚不包含该 adapter；本静态结论不提前证明集成。

若 \(\ell>0\) 是 Q24 正则词，\(\delta=n\ell Q\)，则原 Hessian (H=G+\delta I\succeq\delta I\)。既有 exact residual 仍给出

\[
\|p-p_*\|_2\leq\sqrt d\|Hp-(Qb+\delta p_0)\|_\infty/\delta
\leq d\|Hp-(Qb+\delta p_0)\|_\infty/\delta.
\]

原 G 不再要求 SDD，因此不能沿用“原矩阵每行 l1 ≤ 两倍对角”的 SDD 专用更紧界。改用当前幅度门即可得到

\[
\delta<2^{72},\quad |p_i|,|p_{0i}|\leq2^{27},\quad |Qb_i|\leq2^{94},
\]

\[
|r_i|\leq65\cdot2^{97}+2^{94}+2\cdot2^{99}<2^{104},\qquad
d\max_i|r_i|<2^{111}.
\]

所以原残差累加、宽度乘子及向上整除仍有充足机器范围。原浮点 Cholesky 只提出候选；病态但合法的 G 可以因二进制浮点精度被报为 `NumericallyUnresolved`，不能把“真实问题有唯一解”写成“这个数值实现必接受”。

`minimum_transformed_margin_q48` 命名准确。它是 B 的 margin，不能直接当作 G 的曲率。若另想利用正 margin μ，需要同时考虑 C 的范数，例如 (G\succeq\mu/\|C\|_2^2\,I\)。本方案只使用原 \(\delta\) 的下界，避免了该误用。

## 6. 有界变换见证家族确实不完备

理论 agent 给出的反例可直接独立核对：(n=1\)、真实单行 (x=(1,Q)\)，所以

\[
G=xx^\top=\begin{pmatrix}1&Q\\Q&Q^2\end{pmatrix}
\]

是 PSD 且满足全部 bias/幅度必要条件。对任何合法下三角

\[
C=\begin{pmatrix}a&0\\b&c\end{pmatrix},\quad
1\leq|a|,|c|\leq K,\quad |b|\leq K,
\]

有 (Cx=(a,b+cQ)\)，其中

\[
|b+cQ|\geq Q-K>K\geq|a|>0.
\]

rank-one 的 (B=(Cx)(Cx)^\top) 第一行要求 (a^2\geq|a|\,|b+cQ|\)，不可能成立。因此该受限 gate 可拒绝真实 PSD Gram；拒绝诊断是“这个 bounded lower witness 不成立”，不是已证明负曲率。这一限制无需执行随机搜索即可成立，也不应在首验后悄悄放宽变换见证幅度去消除反例。

## 7. 身份、费用及后续边界

新域 `hepta.head-moments.congruence-psd.q48.v1\0` 绑定已验证合同、样本计数、排序后的全 ID 集、原 G/RHS 与行主序 C 的有符号 big-endian 编码。合同固定矩阵/action 形状，所以当前编码各段长度可由合同确定。改变 C 会改变声明身份，即使两个 C 都证明同一个 G PSD；这是“绑定具体变换见证”的含义，不应误称同一数值问题必有唯一变换见证摘要。所有字段私有，公开 getter 只返回不可变引用；Clone 也不会绕过构造门。

矩阵验证固定执行两次稠密乘法，最大为 (2\cdot65^3=549{,}250) 个乘加项；两个额外 i128 矩阵各有 4,225 项，共 135,200 字节的元素存储，另有 allocator、ID 集等开销。完整行主序 i32 C 在 d=65 时增加 16,900 字节的定长二进制元素内容；JSON 或网络 envelope 可能更多。这些是静态计数，不是实测时间或通信加速。

本候选没有 merge API。相同 C 下的正系数合并保持变换 SDD；若两个 shard 使用不同 C，各自有 PSD 变换见证，并不能直接推出任选其中一个 C 会使合并矩阵 SDD。未来若添加合并，应重新核验一个共同变换见证，或明确引入另一种受检 PSD 类型，不能把旧 SDD merge 闭包原样套在不同 C 上。

下一步的具体验证仍是 root 将该受限 API 与原 private ridge view 集成后，按冻结协议在固定源码身份上执行有效、拒绝及边界输入。本审阅不新增资格样例、不修改现有源码、不派发云任务。
