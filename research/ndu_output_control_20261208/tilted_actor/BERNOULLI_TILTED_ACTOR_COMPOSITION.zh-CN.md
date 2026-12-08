# 用递归 Bernoulli 查询精确抽取 harmonic actor 辅助路径

日期：2026-12-08。本文组合两个已独立核对的数学算法：递归 Bernoulli continuation oracle，以及 killed tilted actor 路径。结果是一个不使用 learned critic 的 actor 梯度估计器。在下述特定 profile 中，它的期望原核调用线性于时域，梯度二阶矩有不依赖时域的上界；没有开展新的神经、provider 或 optimizer 实验。

## 1. 条件与两个不同的随机过程

冻结生成器、encoder、状态表示、合法动作支持和当前 actor 参数点。原条件联合核为 `ν=π_φ K`，条件状态必须是声明的完整合法信息状态。固定 STOP 边界，有限时域 `H`。非 STOP utility 为

\[
U_t=\tfrac12+\frac{1/2}{E_{\nu_t}[1/U_{t+1}]},\qquad C_t=1/U_t.
\]

边界 utility 位于 `[1,2]`，所以 `C∈[1/2,1]`。也允许 boundary oracle 在合法 terminal state 上，按与 actor 参数无关的正确条件 law 抽完整 `G∈[1,2]`，再返回 Bernoulli(1/G)；其均值为 `C_leaf=E[1/G|state]`。全部真实 emission/codec/observer 工作包含在该 leaf primitive 中。

这里的**内部 oracle tree**仅用来生成 continuation coin；**外部辅助路径**决定本次 actor 梯度。二者所需的 score 规则不同，不可把上一份“成功树 score”估计器直接叠加进本算法。

假设每条合法原 action 的 actor score 范数不超过 `B`。真实 tanh actor 仅训练最后一层时可取 `B=√(2(d_h+1))`。完整 MLP、生成器或 encoder 同时更新不自动满足本文条件。

## 2. 组合算法与正确的 score

在每个当前非 STOP 外部状态 `s`：

1. 设置内部 race 阶段，所有本轮 proposal 共享同一个冻结原状态 `s`。
2. 若还在 race，以独立概率 `1/2` 转入永久 alive；随后抽一个新的原 proposal `(A,S')~ν(·|s)`。
3. 从冻结的 `S'` 用新的独立随机流运行完整递归 Bernoulli oracle，得到 `B_child∈{0,1}`，条件均值为 `C_next(S')`。所有内部尝试和失败子树完整计费。
4. 若 coin 为零，回到第 2 步，从原 `s` 重试。
5. 若 coin 为一且仍在 race，外部路径吸收；本轮没有返回 edge。
6. 若 coin 为一且处于 alive，返回该 `(A,S')`，向梯度累计 `−∇_φ log π_φ(A|s)`；到 `S'` 后用**新的外部随机流**继续，直至固定 STOP/终端或辅助吸收。

内部 oracle 的 score 可以用于审计，但**不加入这份梯度**。也不能复用成功内部 oracle tree 的未来 trajectory 作为外部下一段，因为它已经被内部成功事件条件化。内部未来、当前接受 coin、后续外部路径之间必须保持上述声明的独立关系。

若当前根本身已是固定 STOP/终端，actor 梯度为零，无须启动外部辅助路径。这不允许上层需要 continuation coin 时省掉内部 leaf oracle。

## 3. 为什么不需要知道 q 或训练 critic

记 `q=Eν C_next∈[1/2,1]`。每个 proposal 的内层 coin 在给定 `(A,S')` 时成功概率恰为 `C_next(S')`，所以首个成功 proposal 的条件 law 是

\[
P(da,ds'\mid s)=\frac{\nu(da,ds'\mid s)C_{next}(s')}{q}.
\]

独立 race coins 使该 proposal 返回 alive edge 的概率为

\[
\kappa=\frac1{1+q}\le\frac23.
\]

因此组合程序精确实现原 `κP` 与 `1−κ` 的完整 killed kernel。算法没有显式估计 `q`、`C` 或 reciprocal normalizer；它只依赖正确的条件 Bernoulli oracle。

已有 actor 恒等式直接给出

\[
\boxed{G=-\sum_{\text{outer alive returned edges}}\nabla_\phi\log\pi_\phi(A_t|S_t),
\qquad E G=\nabla_\phi\log U_0.}
\]

这不是再对整个采样算法作一次反向传播。内部 queries 虽然使用当前固定 actor 来抽动作，但它们只实现所需的 sampling law；另加其 score 将构成不同估计量。

## 4. 完整期望成本

在还剩 `d≥1` 条外部 edge 的一行，child oracle 还剩 `d−1` 层。其原核调用数 `T_child` 与 primitive 数 `W_child` 已有条件界

\[
E[T_{child}|S']\le2(d-1)C_{next}(S'),\quad
E[W_{child}|S']\le2dC_{next}(S'),\quad
E[W_{child}^2|S']\le a_d C_{next}(S'),
\]

其中 `a_d=(4/3)d³+3d²−d/3`。primitive 包括每次非终端循环尝试及每次 terminal/固定 STOP Bernoulli 查询。

当前一轮尝试的成本包含一个外部原 proposal 加完整内部 oracle。重复直到首个 child coin 为一；此时无论 race 是 kill 还是 alive 都结束该行。cost 与 coin 可以相关，renewal 公式仍给

\[
E[T_{row}]\le\frac{1+2(d-1)q}{q}\le2d,
\quad E[W_{row}]\le\frac{1+2dq}{q}\le2(d+1).
\]

到第 `t` 个外部节点仍存活的概率不超过 `(2/3)^t`，所以所有内部失败、成功和外部调用之总成本满足

\[
\boxed{E[T_{total}]\le6H,\qquad E[W_{total}]\le6(H+1).}
\]

这两个常数不把已发生的失败工作删掉。它们是原核/primitive 调用次数，不是实际墙钟、RAM、媒体 bytes 或能耗上界。节点复制和所有叶端媒体操作须按真实费用记录；拒绝 candidate 不推进所模拟原状态的物理预算，训练采样开销另行计入 planner ledger。

## 5. 与时域无关的梯度二阶矩

令 `N` 为外部返回的 alive edge 数。每一步条件存活率至多 `2/3`，因此

\[
P(N\ge n)\le(2/3)^n,\quad E N\le2,
\quad E N^2=\sum_{n\ge1}(2n-1)P(N\ge n)\le10.
\]

由 `‖G‖≤BN` 得到

\[
\boxed{E\|G\|^2\le10B^2.}
\]

与完整成功-tree score 方法相比，这个估计器只累加短的外部路径 score；内部查询仍全部计费。此绝对二阶矩界不保证相对信噪比：真实梯度可能很小或为零，特定正流效用也可能弱化远期收益的影响。

## 6. primitive 硬预算的二阶成本与偏差

令一次候选的完整 primitive 成本为 `L=1+W_child`，并写

\[
m_{fail}=E[L1\{B_{child}=0\}].
\]

有

\[
E L^2\le1+4dq+a_dq,\qquad
m_{fail}\le(1-q)+2dq.
\]

若 `S=W_row` 是重复直到首个 child coin 为一的完整行成本，则

\[
E S^2=\frac{E L^2+2m_{fail}E S}{q}
\le \mathcal L_d:=a_d+8d^2+16d+6.
\]

令全路径成本 `W_total=Σ_t I_t S_t`，`I_t` 表示到达第 `t` 行。用加权 Cauchy–Schwarz、`λ=5/6`、`E[I_t S_t²]≤(2/3)^t 𝓛_H`，得到

\[
E W_{total}^2
\le\left(\sum_{t\ge0}\lambda^t\right)
\sum_{t\ge0}\lambda^{-t}E[I_tS_t^2]
\le\boxed{30\mathcal L_H}.
\]

预先规定最多 `R` 个完整 primitive，任何内部层都共享这个总预算。若预算内没有完成整个外部路径，就返回**整份零梯度**，而非已发生的部分 outer-score 和；原始 partial trees 与全部费用仍保留。该明确算法可耦合为 `G_R=G1{W_total≤R}`。

因此

\[
\boxed{\|E G_R-\nabla_\phi\log U_0\|
\le\frac{B\sqrt{300\mathcal L_H}}R,
\qquad E\|G_R\|^2\le10B^2.}
\]

这是一条可能较松的上界，不是有限 R 的无偏性声明。H=0 或初始固定 STOP 时直接取零梯度，单独处理。某次 primitive 内部的非预期 numerical failure、外部超时或失联不自动等于这个预登记的计数 cap。

## 7. 条件 oracle 与实际 native 接口

内部递归的每个分支必须从正确的信息条件 law 抽取；hidden target 未由 observed history 确定时，复用同一个 target 并仅更换 core/emission RNG，一般不能提供 exact oracle。shared-latent residual 的保守误差界不能替代此处的 exact 条件 law。

公开可计算、正值的终端 preference 可形成一个不需要 hidden-target posterior 的新资格 profile，但其训练目标必须明示；它不自动具有正确自然数据分布的 propriety，也不等同于现有固定-target 或全局 proper-pair 目标。

对原生实现的最小接口是：冻结完整条件状态；原 `ν` proposal（action 与 transition 同时记录）；独立 recursive-coin 子查询；完整边界 emission/codec/observer；只对外部 returned edges 建立 actor-score 图；全局 primitive cap 和 zero-gradient cap outcome；保存所有内部/外部状态版本、随机流与成本。此处没有执行该 native adapter。

Learned STOP 的 lifted utility 可能达到 3，动作相关流效用、生成器同时训练、变动信息 filtration 或实际费用依赖 actor 参数的转移 law 均需重新推导，不能继承这里的 `[1,2]`、`2/3` 与 `10B²` 常数。

## 8. 一个极小的精确 law 核验

`bernoulli_tilted_actor_composition_reference.py` 在**单个两步、两动作有限模型**中，独立用二阶 PGF jets 解析求和内部无限重试和外部 race。两个 cost profile 分别数 K calls 与完整 primitives，共 6 个 marked-PGF rows；没有扩大为新的大网格。

对每条返回 edge，marked PGF 为

\[
A_{1,e}(z)\left\{\frac1{1-A_0(z)}-
\frac{1/2}{1-A_0(z)/2}\right\};
\]

kill PGF 为 `(A₁(z)/2)/(1−A₀(z)/2)`。外部后续 PGF 与该 edge 的 PGF 相乘，显式使用 fresh future 的条件独立性。程序将外部梯度与直接递归 Dual 求导比较，并核全部 cost 一、二阶矩及 outer-score 二阶矩。

- 源码 172 行，SHA `3bf0f94130f7326e138bd1611021a39ba39ecfc34e614dc8b008f0670fd5a726`；依赖已发布 Dual/hex 源 `3c08c4993bfb17b2bbbe6f8b40153d3e369cf116a3854cb5315d286e841e7c99`。
- 实际结果 `BERNOULLI_TILTED_ACTOR_COMPOSITION_REFERENCE_RESULTS.json`，3,137 bytes，SHA `ed6778a736ebbe1a188760a49c004d3a0501abfe7bbf2d8fb23dc145d30ac783`，全部通过。
- 该有限 law 的期望完整 K calls 约 2.929、primitive 约 4.757；梯度二阶矩约 0.03211。这里只是精确有理数结果的显示近似，不是 native 费用或训练收益。

本参考未随机抽树、未模拟硬 cap 的分布、未运行 Torch/神经或 optimizer。一般成本、矩与 cap bias 来自解析证明；正确 observed-info oracle 与实际多模态执行资格仍是后续 gate。
