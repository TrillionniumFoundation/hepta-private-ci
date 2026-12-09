# 完整失败根 cycle 的 H2 / R64 截断偏差：带计数标记的生成函数

本文把既有无限根 cycle 梯度身份推进到一个单独定义的 root-phase primitive 截断。它不改变原 catalog 的 fresh-outer 输出、源码或人口。新结果只约束理想概率模型中的截断偏差；机器数值误差、有限 PRNG、实际调用故障和墙钟限制不并入该数学事件。

## 1. 精确对象与适用假设

固定 encoder、四模态生成器、actor 第一层、公开类分布、条件 leaf law 和 actor 参数 φ。仅 actor 最后一层随 φ 变化，合法动作支持固定，单决策 score 的欧氏范数不超过 B。内容深度恰为 H，没有额外提前 STOP；每个内容 query 使用 `i=β=1/2`，每个 terminal query 的条件 Bernoulli 概率 X 逐样本落在 `[1/2,1]`。全局数据根的 `i=0, β=1`。

一个 root attempt 先抽公开类，再完成其全部递归 query。它返回 bit A 和该完整 query 的所有 actor proposal score 之和 S；S 包含内层失败、重试分支，不能用最后成功 spine 代替。依次独立尝试到第一个成功根 J，定义

\[
G_c=\sum_{j<J}S_j,\qquad G_s=-S_J.
\]

在先前已证明的 stopped-score 条件下，`E G_c = E G_s = ∇φ log U_*`。一根的内部“失败 child”不等于一个“完整失败 root”；前者也可能属于最终成功根。

工作 W 是整个根阶段的 primitive 总数：每次公开类抽取与初始化计 1，每个内容 proposal 计 1，每个完整 leaf query 计 1。内部公平 coin 不另占该 primitive 计数，但其真实费用仍在实际账本中保留。一次 primitive 不是固定 FLOPs 或固定物理时间。

新的 root-phase 截断在首次成功根完整结束后立即停止；如果 R 个 primitive 用尽仍未完整接受一个根，整份向量归零：

\[
G_{c,R}=G_c\,1_{\{W\le R\}},\qquad
G_{s,R}=G_s\,1_{\{W\le R\}}.
\tag{1}
\]

发生 cap 时已经完成的失败根 score 也不能留在式 (1) 中。保留它们是另一个截断算法，本文没有证明其标量目标或偏差。式 (1) 同样不是限制独立完整根次数 N 的 `Φ_N` 估计器。

## 2. 同一潜在树上的计数支配

沿用逻辑树地址耦合：为每个根、第几次重试、各层 child 安排新鲜独立的潜在创新，保留内部 failure-stop coin；把每个潜在 leaf 的 X 降到 1/2，得到最坏结构树。这里没有要求两个实际程序共用顺序 PRNG 消费轨迹。

对任一完整 query，归纳得到实际 bit 不小于最坏 bit，实际内容数和 primitive 数分别不大于最坏数。若实际 child 成功而最坏 child 失败，实际已结束；最坏树仍需完成该分支或继续重试。若两者都失败，其 failure-stop coin 相同。因此实际全局根停止索引 `J≤J*`，且任何 `j<J` 的实际完整失败根在最坏树中也失败。

令 `K_f*` 为最坏根阶段中、最终成功根之前的全部内容 proposal 数，`K_all*` 为最坏根阶段所有内容 proposal 数。逐路径有

\[
W\le W^*,\qquad K_f\le K_f^*,\qquad K_J\le K_{all}^*.
\tag{2}
\]

最后一个不等式不把实际成功根错误地配成最坏过程的最终成功根：实际可能更早接受，故使用最坏过程的全部内容数作为上界。利用 score 范数和式 (2)，

\[
\begin{aligned}
\|E G_{c,R}-\nabla\log U_*\|
&\le B\,E[K_f^*\,1_{\{W^*>R\}}],\\
\|E G_{s,R}-\nabla\log U_*\|
&\le B\,E[K_{all}^*\,1_{\{W^*>R\}}].
\end{aligned}
\tag{3}
\]

成本与返回 bit 可以相关；这个论证没有将单根成本与停止次数假定为独立。

## 3. 带内容数标记的联合生成函数

对最坏深度 h query，令 C 为内容加 leaf 的 primitive 数，K 为内容数，定义

\[
S_h(z,t)=E[z^C t^K;A=1],\qquad
F_h(z,t)=E[z^C t^K;A=0].
\]

基底是 `S_0=F_0=z/2`，终端没有内容 proposal，故不乘 t。每个非终端提案增加一个 primitive 和一个内容标记；失败 child 后一半终止、一半重试：

\[
S_h=\frac{ztS_{h-1}}{1-ztF_{h-1}/2},\qquad
F_h=\frac{ztF_{h-1}/2}{1-ztF_{h-1}/2}.
\tag{4}
\]

仅标记完整失败根、而不标记最终成功根的 cycle PGF 为

\[
\mathcal C_H(z,t)=\frac{zS_H(z,1)}{1-zF_H(z,t)}.
\tag{5}
\]

每个外层 z 是公开类抽取 primitive；它不是 actor 内容决策。分子用 `S_H(z,1)`，因为最终成功 query 的内容不属于 `K_f*`。因此

\[
R_H(z)=\mathcal C_H(z,1)=E[z^{W^*}],\quad
M_f(z)=\partial_t\mathcal C_H(z,t)|_{t=1}=E[K_f^*z^{W^*}].
\tag{6}
\]

另令 `𝒯_H(z,t)=z S_H(z,t)/(1-z F_H(z,t))`，则 `M_all(z)=∂t𝒯_H|1=E[K_all*z^{W*}]`。这些函数是支配变量的联合分布与计数矩，不是实际模型的成本账本。

## 4. H=2 的闭式与唯一 R=64 的精确结果

设 `d(z)=8−2z²−z³`、`D(z)=d(z)−z⁴`。式 (4)–(6) 化为

\[
\boxed{
R_2(z)=\frac{4z^4}{D(z)},\quad
M_f(z)=\frac{8z^8(8-z^2)}{d(z)D(z)^2},\quad
M_{all}(z)=\frac{8z^4(8-z^2)}{D(z)^2}.}
\tag{7}
\]

有 `R_2(1)=1`、`R_2′(1)=27/4`、`M_f(1)=7/10`、`M_all(1)=7/2`。其中 `7/10` 是完整失败根内容总数的最坏均值，不是一个失败根的条件均值。

令 `m_n=[z^n]M_f`、`a_n=[z^n]M_all`。R64 的两个尾矩为

\[
\begin{aligned}
\eta_{64}&=\frac7{10}-\sum_{n=0}^{64}m_n
=\frac{\mathtt{0x167ac778ae29}}{\mathtt{0x2800000000000000}}
\approx 8.575289227344753\times10^{-6},\\
\zeta_{64}&=\frac7{2}-\sum_{n=0}^{64}a_n
=\frac{\mathtt{0xa527f37775}}{\mathtt{0x100000000000000}}
\approx 9.844068214651114\times10^{-6}.
\end{aligned}
\tag{8}
\]

根阶段最坏 cap 概率为 `1−Σ₀⁶⁴[zⁿ]R₂ = 0x8e1d6509e7 / 0x2000000000000000 ≈ 2.647094856536407×10⁻⁷`。它不能乘上一个被当作独立的平均 score 大小来取代式 (8)。

当前 tanh hidden 宽 32、末层 weight 和 bias 联合欧氏 score 可取 `B=√66<65/8`，所以式 (3) 的精确有理上界分别为

|独立定义的 root-phase R64 输出|理想梯度偏差的有理上界|小数显示|
|---|---|---:|
|完整失败根 cycle|`65η64/8 = 0x1243c2120d815 / 0x4000000000000000`|`6.967422497217613×10⁻⁵`|
|完整成功根负 score|`65ζ64/8 = 0x29ef24d154b5 / 0x800000000000000`|`7.998305424404030×10⁻⁵`|

这些是绝对偏差上界，不是实际偏差估计、相对梯度误差或两个截断后端的方差顺序。上界彼此大小也不证明实际偏差大小顺序。原 fresh-outer 共享 root 加 outer 的 `2Bτ64` 界独立保留，不把它的总费用换成这里只有根阶段的费用。

## 5. 计算验证与原件后处理边界

`failed_root_cycle_primitive_tail_reference.py` 使用两条独立构造：先对带标记 renewal 做形式幂级数与 t 导数递推，再从式 (7) 的整数分子、分母直接做系数递推。只计算同一个 H2 / R64，三个函数的前 65 项全部 Fraction 相同，逐项非负，且失败内容矩系数不超过全部内容矩系数；同时核对最小支持、首项、归一化和上述均值。没有抽样树、神经前向、模型网格、provider 任务或优化器。

第一次精确运行通过，结果文件为 `FAILED_ROOT_CYCLE_PRIMITIVE_TAIL_RESULTS.json`，SHA256 为 `9d4b2b04b897efed11410ef2d9dcaa4dc15007d99aa4bed55c1ca0983d1b1abf`。该文件保留全部 195 个系数及两个构造一致性的记录；小数仅供显示。

原 catalog trace 在根接受之前还没有执行 outer 工作，可供另 profile 对全部八个原 estimate 做完整根树的只读派生分析。根已接受而 outer 后来 cap 时，式 (1) 可以保留根阶段结果；根尚未接受而真正 primitive cap 时，式 (1) 才输出整零。原 source/gradient/actual total cost 必须保持原样，外部额外工作只能分解，不能从账本抹去。

如果有普通 callback/数值异常、墙钟超时、UNKNOWN、缺件或未通过原完整资格，本文不允许将该项改称数学 cap，也不提供事后恢复的准入规则。新的完整根 score 后处理还需要自己的源码、协议、完整八项身份绑定、运行前审查及原件准入。无限根的协方差支配不自动传递到式 (1)；这里没有新增 primitive-cap 标量势、同 optimum、训练提升或全参数梯度结论。
