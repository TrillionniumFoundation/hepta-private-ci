# 不读取原始行的原生统计量导入：精确数值条件与边界

日期：2026-12-14。对象是 Hepta Neuron 的受限 action-head 二次优化，不是原 PFT 的全参数 FBSDE 逆问题。本稿给出独立证明、真实 packet 读回与可实现边界；SDD、Schur 补和 fraction-free 消元是已有矩阵方法，不作算法首创声明。

## 1. 结论和符号

本次真实两分片在还原到约定的 canonical 坐标后，均满足**对称且逐行非负对角占优**。因此只用 `i128` 范围内的精确加法、比较和整除条件即可接收这些矩阵，并保证原有 ridge 残差参数误差界成立；无需为了接受全部 PSD 矩阵而引入任意精度依赖。

本文将上述条件简称 SDD，即 *symmetric diagonally dominant*，不指 scaled diagonal dominance。它是充分条件；未通过不等于矩阵非 PSD，也不应投影或改变原统计量来使其通过。

设：

- Q24 单位 $Q=2^{24}$，允许 feature、target 和候选参数 word 的绝对值上限 $M=8Q=2^{27}$。
- feature 数 $1\le f\le64$，附加常数 bias 后 $r=f+1\le65$。动作数 $1\le a\le16$。
- 样本声明数量 $1\le n\le65536=2^{16}$，每个样本单位权重，bias word 固定为 $Q$。
- $G\in\mathbb Z^{r\times r}$ 是 Q48 Gram 声明，$B\in\mathbb Z^{r\times a}$ 是 Q48 RHS；原生 wire 中 RHS 为 action-major。
- 正则参数 $L=\lambda_{Q24}\in\{1,\ldots,2^{32}-1\}$，$d=nLQ>0$。

行构造时 $G=\sum_i a_i a_i^\top$、$B=\sum_i a_i t_i^\top$，因此必然 PSD。只读矩阵时不应再把这条事实当成已知。最小的新数值类型应明确表示**经检查的二次型声明**，与 `from_rows` 构造的统计量类型及其 digest domain 分开。

## 2. 原 ridge 界所需的准确条件

对一个动作，设 prior word 为 $p_0$，候选 word 为 $p$，RHS 列为 $b$，

\[
H=G+dI,\qquad h=Qb+dp_0,\qquad g=Hp-h. \tag{1}
\]

只要 $G\succeq0$，就有 $H\succeq dI\succ0$，唯一最优解为 $p^*=H^{-1}h$。于是

\[
\|p-p^*\|_2\le\frac{\|g\|_2}{d}
\le\frac{\sqrt r\|g\|_\infty}{d}
\le\frac{r\|g\|_\infty}{d}. \tag{2}
\]

用整数 ceiling 计算最后一式，得到对实际整数候选有效的参数误差上界。它不依赖浮点 Cholesky 是否准确；浮点只提出候选，最终残差与向上整除是精确整数运算。

这里 $G\succeq0\iff H\succeq dI$。仅验证 $H\succ0$ 不足以继续使用同一个分母 $d$。例如一维 $G=-d/2$，则 $H=d/2>0$，实际参数误差为 $2|g|/d$。若另有精确下界 $H\succeq\alpha I$，可以把分母改成 $\alpha$，但那会改变现有 API 的数学前提与输出语义；本次新类型保持原 $d$ 界。

对于任意 $b$，PSD 的 $G$ 和正 $d$ 已足以定义强凸二次函数

\[
J(p)=\tfrac12p^\top Hp-h^\top p+\text{constant}. \tag{3}
\]

这并不保证 $G,b$ 能由同一组样本得到。只有真实行存在时，(3) 才是原 mean-square proximal 目标的正比例变形：原实数损失乘 $nQ^4$ 即得到上述 Hessian 和 RHS，bias 也在同一个正则中。

## 3. 无需乘大整数的 SDD 证明与合并闭包

**命题 1。** 对称实矩阵 $G$ 满足

\[
\mu_i=G_{ii}-\sum_{j\ne i}|G_{ij}|\ge0 \quad(1\le i\le r), \tag{4}
\]

则 $G\succeq\mu I\succeq0$，其中 $\mu=\min_i\mu_i$。

**证明。** 对任意 $x\in\mathbb R^r$，逐项展开得到精确恒等式

\[
x^\top Gx
=\sum_i\mu_i x_i^2
+\sum_{i<j}|G_{ij}|\bigl(x_i+\operatorname{sgn}(G_{ij})x_j\bigr)^2. \tag{5}
\]

零 off-diagonal 对应的项取零。右端不小于 $\mu\|x\|_2^2$。证毕。

因此接收门可以允许 $\mu=0$：退化 PSD 合法，正则项 $dI$ 仍给唯一 minimizer。无需用浮点容差判断“接近零”。现有求解器继续使用 (2) 的 $d$ 是保守且正确的；虽可使用 $d+\mu$ 改进界，本次无需改其科学语义。

**命题 2。** 若 $G_k$ 均满足 (4)，则对任意非负 $\alpha_k$，$G=\sum_k\alpha_kG_k$ 仍满足 (4)，而且

\[
\mu_i(G)\ge\sum_k\alpha_k\mu_i(G_k). \tag{6}
\]

**证明。** 对每个 off-diagonal 应用三角不等式，

\[
\sum_{j\ne i}\left|\sum_k\alpha_k(G_k)_{ij}\right|
\le\sum_k\alpha_k\sum_{j\ne i}|(G_k)_{ij}|.
\]

从对角和中相减即可。证毕。

实际单位权重 shard 的合并取 $\alpha_k=1$。输入幅度限制与 bias 条件也随 $n=n_1+n_2$ 相加保持。只要 contract、canonical 坐标、动作 wire 顺序一致，声明 ID 集不相交且总 $n\le65536$，重新运行同一个接收门是有限、精确的检查。全球 prior 和正则应在合并后的 $n$ 下只加一次；SDD 不改变这一点。

全矩阵 cone 不对一般 affine congruence 保持。若局部特征为 $a_{\rm local}=A a_{\rm canonical}$，则

\[
G_{\rm canonical}=A^{-1}G_{\rm local}A^{-\top},\qquad
B_{\rm canonical}=A^{-1}B_{\rm local}. \tag{7}
\]

可逆换基保持 PSD，未必保持 SDD。例：两个 canonical 行为 ((-1,1),(1,1))，其 Gram 为 $2I$。作 affine shift $A=\begin{pmatrix}1&2\\0&1\end{pmatrix}$，局部 Gram 为 $\begin{pmatrix}10&4\\4&2\end{pmatrix}$，第二行余量为 (-2)。所有行仍可处于允许幅度内。故 gate 必须在**声明接收坐标**下实施；一个本地包不通过这个充分条件不能成为 PSD 否定结论。

## 4. 实际两宿主包的有限精确读回

`shard_readback.py` 未生成原始行、未调用 solver，也未重跑 peer 实验。它逐字节核对已冻结 manifest 的 8 份实际来源，读取真实 packet 的 rational Gram/RHS 和映射，用独立 Fraction 消元求映射逆，再检查式 (7)、Q48 精确可表示性、全矩阵相加、actual oracle 与 native fixture。

| 对象 | n | 最小 canonical 余量 / Q48 | 最小余量整数 word | 本地坐标是否 SDD |
|---|---:|---:|---:|---|
| ROG shard | 384 | $383/4=95.75$ | 26951229020045312 | 是 |
| Colab shard | 384 | $1367/16=85.4375$ | 24048518322716672 | 否 |
| canonical 合并 | 768 | $3553/16=222.0625$ | 62505037015810048 | 按 canonical 检查，是 |

Colab 原本地矩阵第 0、1 行余量分别为 $-31/16,-219/4$。canonical 9 个合并余量为

\[
(3647/16,3947/16,4381/16,557/2,266,4259/16,2207/8,3553/16,2721/4).
\]

合并余量高于各分片最小余量之和是允许的：off-diagonal 的符号抵消使 (6) 可以严格。记录中的 25 项检查全部通过；包括按坐标的幅度限制、bias second moment/整数 first moment、n 和 ID 去重，以及逐项等于前次真实 native fixture 的 G/RHS。数值检查只接受约定的映射声明；矩阵算术不能认证映射代表真实 encoder 语义。

## 5. 具体原生整数范围与无 overflow 路径

先将全部输入视作不可信整数声明，按大小比较后才做绝对值求和。对 i128 最小值应使用 `unsigned_abs` 与正 u128 cap 比较，或 `checked_abs` 并拒绝；不能先执行会 overflow 的有符号绝对值。

令第 $i$ 个坐标的行 word 上限 $m_i=M$（feature）或 $Q$（bias）。必要的幅度条件为

\[
|G_{ij}|\le n m_i m_j,\quad
|B_{ia}|\le n m_i M,\quad G_{bb}=nQ^2. \tag{8}
\]

bias-cross 和 bias RHS 还应被 $Q$ 整除，因为分别等于 $Q\sum x_i$、$Q\sum t_i$。这些是低成本必要条件，仍不是行存在性判定。

| 中间量 | 对全部准入域成立的上界 |
|---|---:|
| feature/feature Gram 与 feature RHS 绝对值 | $C=nM^2\le2^{70}$ |
| feature/bias Gram 与 bias RHS 绝对值 | $nMQ\le2^{67}$ |
| bias/bias | $nQ^2\le2^{64}$ |
| 入门检查前一行 off-diagonal 绝对值和 | $(r-1)C\le2^{76}$ |
| 正则整数 $d=nLQ$ | $0<d<2^{72}$ |
| SDD 接收后一行 Gram 的绝对值和 | $\sum_j\lvert G_{ij}\rvert\le2G_{ii}\le2C\le2^{71}$ |
| Hessian 单个对角 | $G_{ii}+d<2^{73}$ |

在已检查的候选与 prior 都满足 $|p_i|,|p_{0i}|\le M$ 时，完整残差以及其任何按项累加的中间值都可由绝对值和界控制：

\[
\begin{aligned}
|g_i|&\le(2C+d)M+QC+dM\\
&=2CM+2dM+QC\\
&<2^{98}+2^{100}+2^{94}<2^{101}. \tag{9}
\end{aligned}
\]

因此 $r\max|g_i|<65\cdot2^{101}<2^{108}$。normal RHS $Qb+dp_0$ 也小于 $2^{100}$。这些远小于 signed i128 的上限；向上除法采用不会先形成可能 overflow 的 `numerator + d - 1` 的库方法时同样安全，现实现使用整数 `div_ceil`。

所有动作参数变化的平方和满足

\[
\Delta=\sum_{a=1}^{A}\sum_{i=1}^{r}(p_{ia}-p_{0ia})^2
\le16\cdot65\cdot(2M)^2<2^{67}. \tag{10}
\]

全域的可计算安全性来自 (8)、维度和 word 范围，不能用实际 9×9 数据较小作为安全证明。若允许任意 full-range i128 矩阵而取消 (8)，上述界失效；`checked_*` 至少应返回明确错误，不得 wrapping 或根据溢出后的结果接收。

原 float proposal 可能因为数值未解析、参数超界或固定预算拒绝；精确 PSD 准入不保证所有合法矩阵都被现有浮点求解器成功编译。SDD gate 仅保证数学前提与已接受候选的精确误差解释。

## 6. PSD、联合矩、离散样本、来源和 ID 是不同命题

### 6.1 SDD 不能接受所有真实 PSD

取 $n=1,r=3$ 的合法整数行 $a=(Q,Q,Q)$，最后一维为 bias。其 Gram 为 $Q^2\mathbf1\mathbf1^\top\succeq0$，rank 为 1，但每行余量为 $-Q^2$。受限 importer 应拒绝或返回“不属于支持的充分条件”，不能称它不是有效 Gram。

### 6.2 PSD 不能保证 G、B 来自同一实数样本组

若 $G=\operatorname{diag}(0,2Q^2)$，$b=(1,0)^\top$，它通过 weak SDD、bias、幅度和 bias 整除。任何真实行实现都必须有每个 feature word 为零，因为 feature 平方和为零，于是对应 RHS 必须为零，与 $b_1=1$ 矛盾。带正则的二次函数仍严格凸，但不能称其是这些声明样本的经验 MSE。

更一般地，若仅要求不带幅度/整数限制的**实数行**，已知 $G,B,n$ 与常数 bias，则存在联合行实现的充要条件为

\[
G\succeq0,\quad \operatorname{rank}G\le n,\quad
G_{bb}=nQ^2,\quad \operatorname{range}B\subseteq\operatorname{range}G. \tag{11}
\]

**证明。** 必要性由 $G=X^\top X,B=X^\top Y$ 与 $X_b=Q\mathbf1$ 直接得出。充分性：PSD 与 rank 条件允许取 $X\in\mathbb R^{n\times r}$ 使 $X^\top X=G$。bias 列范数为 $Q\sqrt n$，可左乘一个正交矩阵将其映为 $Q\mathbf1$，其余 Gram 不变。令 $Y=XG^+B$，则 $X^\top Y=GG^+B=B$。证毕。这个存在性证明不产生有界整数行，更不证明来源诚实。

若还输入完整 target second moment $T=Y^\top Y$，则改为检查联合矩阵

\[
J=\begin{pmatrix}G&B\\B^\top&T\end{pmatrix}\succeq0,
\quad\operatorname{rank}J\le n,\quad J_{bb}=nQ^2. \tag{12}
\]

同样通过因子分解和正交旋转可证明这是无幅度/整数限制的实数联合行实现充要条件。本次 API 不输入 $T$，也未声称完成 (11) 或 (12) 的额外判定。

### 6.3 即使满足实数条件，也可能没有整数 Q24 行

取 $n=2,r=2$，

\[
G=\begin{pmatrix}1&0\\0&2Q^2\end{pmatrix},\qquad B=0. \tag{13}
\]

它严格 SDD、PSD、rank $2\le n$，满足精确 bias、first moment 整除与全部幅度限制，且 (11) 成立。若存在整数 feature words $x_1,x_2$，bias-cross 给 $x_1+x_2=0$，feature Gram 给 $x_1^2+x_2^2=1$。于是 $2x_1^2=1$，矛盾。实数实现 $(1/\sqrt2,Q),(-1/\sqrt2,Q)$ 确实存在。

因此精确 PSD/LDL 不能自动升级为有限个有界整数样本的可实现性判定。额外检查 parity、rank 或 Cauchy 条件可以拒绝部分不可能输入，但有限几个必要条件不是充分性证明。

### 6.4 来源真实性、ID 归属和隐私

矩阵 PSD 不说明这些数值来自指定 encoder、指定 teacher、指定现实样本或指定时间。摘要相等只绑定声明字节；调用者需要另外验证 source evidence、canonical basis 约定、owner 发出的 allocation 以及 packet 与这些声明的关系。

ID 集的非零、内部唯一和跨 shard 不相交，只解决**同一 ID 字节是否重复**。它既不证明 ID 属于提交者，也不阻止同一样本用另一 ID 再提交。owner allocation 边界须独立维持，不能由矩阵 shape 或 PSD 推出。

“不传原始行”也不等于隐私保证。例如 n=1 时 bias-cross 直接给出 feature word $G_{ib}/Q$，bias RHS 给出 target word $B_{ba}/Q$。是否需要最低 cohort、额外噪声或访问限制属于另一个协议目标，不能从本次数值准入结果推出。

## 7. 一般精确 PSD 的可实现备用：fraction-free Schur/LDL

本节不要求本次原生实现。其目的是明确：一般 PSD 检查可以精确做，但直接把传统 i128 乘除写成 LDL 并不能覆盖现有数据域。经典整数保持消元的正式来源是 Bareiss, *Mathematics of Computation* 22(103), 565–578 (1968), DOI `10.1090/S0025-5718-1968-0226829-0`；本节的准入推导在下文自足给出。

对称整数矩阵使用正对角 pivot 和 Schur 补：

1. 当前残余矩阵某个对角负，立即判非 PSD。
2. 某个对角为零但同一残余行有非零 off-diagonal，立即判非 PSD，因为相应 2×2 principal minor 为负。
3. 对角为零且整行/列为零，可以从活动集合移除；这不增加 rank，也不更新上一正 pivot。
4. 若仍有正对角，选它并同步排列行/列，作下一步 Schur 消元。
5. 剩余全零则接受，rank 是正 pivot 数；不允许用 epsilon 把负值或小非零值改为零。

精确有理实现可直接用上述 Schur 规则；每次四则运算均规范化 numerator/denominator。为更清晰地控制整数增长，可采用 fraction-free 版本。

设已选的正 pivot 集为 $I_k$，$\Delta_k=\det G[I_k,I_k]>0$，$\Delta_0=1$。真实 Schur 补为 $S_k$，保存整数矩阵

\[
W_k=\Delta_k S_k. \tag{14}
\]

每个 $W_{k,ij}$ 是原矩阵的一个 bordered minor，所以是整数。选中正 pivot $p=W_{k,\ell\ell}=\Delta_{k+1}>0$ 后，更新其余项：

\[
W_{k+1,ij}
=\frac{pW_{k,ij}-W_{k,i\ell}W_{k,\ell j}}{\Delta_k}. \tag{15}
\]

**整除与符号证明。** 代入 $S_k=W_k/\Delta_k$ 的 Schur 补式，

\[
S_{k+1,ij}=\frac{W_{k,ij}}{\Delta_k}
-\frac{W_{k,i\ell}W_{k,\ell j}}{\Delta_k p}.
\]

乘以 $\Delta_{k+1}=p$ 即得 (15)，其结果又是下一个 bordered minor，故除法精确。对角符号与零行条件因 $\Delta_k>0$ 而与真实 Schur 补完全一致。每次 Schur 消元对应一次可逆合同变换，原矩阵 PSD 当且仅当正 pivot 与剩余 Schur 补 PSD。因此该流程接受当且仅当原 $G\succeq0$。实现仍应验证余数恰为零，若不为零则报内部算术/输入状态错误，而非舍入。

### 7.1 中间量位数上界

在本次强制的 $|G_{ij}|\le2^{70},r\le65$ 下，任意 s 阶 minor 的 Hadamard 界为

\[
|D_s|\le s^{s/2}2^{70s}
\le65^{65/2}2^{4550}
<2^{4778}. \tag{16}
\]

最后一个粗但严格的不等式使用 $65<2^7$，并未依赖浮点 logarithm。所有保留的 $W_k,p,\Delta_k$ 都由 minor 表示，因此绝对值小于 $2^{4778}$。式 (15) 分子两个乘积之差的绝对值小于 $2^{9557}$。一个实现可以选用 checked 任意精度整数并加这些 bit-length 上限，或使用例如 8192-bit signed 存储 minor、16384-bit signed 临时乘减的固定多 limb 算术，并对精确除法和最终范围作检查。这给出有限且可实现的防 overflow 方案；本稿未实现原生多 limb 类型、未测其时延，也不建议为本次实际包增加该依赖。

**i128 普通乘法不够的真实行例。** 取 $n=65536$，一半 feature word 为 $M$，一半为 $-M$，bias 都为 $Q$。合法 Gram 为 $\operatorname{diag}(2^{70},2^{64})$。直接 fraction-free 首次乘法/行列式已达到 $2^{134}$，超过 i128，而矩阵本身是严格 SDD 且完全合法。这不是说无法用多 limb 或特殊化的分解处理，而是不能把 i128 输入可表示性误当成 i128 分解中间量可表示性。

如果取消原 moment 幅度条件、接受 full-range signed i128，minor 界必须按 $|G_{ij}|\le2^{127}$ 重算：保留项可接近 $2^{8483}$，临时分子可接近 $2^{16967}$，上述 8192/16384-bit 选择也不再成立。

## 8. 本轮采用与未采用的边界

本次实际 packet 满足 SDD，选择受限、无新依赖的 `HeadSddMomentsV1` 是充分的工程路径。它接收经过相同 canonical 对齐的有界矩阵声明，以独立 digest domain 标记来源层级，并让原 ridge 核心只从两个已检查的具体类型进入私有数值 view。

本稿不把 SDD 导入等同于完整 Gram 合法性判定；不把数值摘要等同于 source truth、ID owner 或部署权限；不宣称该头部闭式求解恢复任意 LLM 全权重。真实 native stats-only 编译/merge 尚须由新 API 的固定输入执行记录单独建立，之前的全行见证 conformance 保持原有记录和信息条件。

## 9. 来源索引

代码基线/限制来自 `codex-rs/hepta-neuron/src/head_learning_contract.rs`（SHA256 `f42eec4f6025f8a02803671a4f0429f6879d403dff18e0e7a54e8e7a2578d171`）、原 `head_ridge.rs`（SHA256 `04fb962b564d42cf0a7f0c7260304b7096dba8e2e47facd37dddb0565fa000d9`）以及 `cell_head.rs` 的 $8Q$ word 限制。新 SDD 代码由独立实现分工提供，冻结版本须另记 SHA 后审阅，不覆盖这些旧来源身份。

实包与数值文件：`PROTOCOL.zh-CN.md`（首个读回前写定）、`SHARD_READBACK.first.json`（SHA256 `123dabaf5a8205d8ac7c4622766722eb97bb4b49f40da9e04ae60994154afb74`）、`shard_readback.py`（SHA256 `28047645c10600c85fab9ad78393e0c80b31e893b0b1935ad00aa5c4c2d175df`）。其中保存每个来源的路径、完整 SHA、全部 Gram/RHS 和余量，可逐整数复核。

正式一手文献：Bareiss, “Sylvester’s Identity and Multistep Integer-Preserving Gaussian Elimination,” *Mathematics of Computation* 22(103), 565–578 (1968). [AMS 正式 PDF](https://www.ams.org/mcom/1968-22-103/S0025-5718-1968-0226829-0/S0025-5718-1968-0226829-0.pdf)。本次检索已读取 AMS 索引中的正文片段（bordered-minor identity 与 integer-preserving recurrence），直接 PDF open 工具返回不可访问；不伪称已下载或通读全文。
