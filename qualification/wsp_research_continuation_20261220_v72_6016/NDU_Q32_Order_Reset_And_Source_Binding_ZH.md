# 原生 NDU 的 Q32 保序、Reset 边界与源码绑定

本节绑定 `hepta-private-ci@6d52a895bec13a449d6c7e9248b688779bf1ffdc` 的实际 Rust 源码，采用源码推导；没有新增模型运行、训练、模拟轨迹或性能测量。目的在于把实数域 NDU 改进条件落到现有可移植的运算语义，并明确 HIA 重写时必须保留的细节。

## 1. 当前实现到底计算什么

[`recursive.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d52a895bec13a449d6c7e9248b688779bf1ffdc/codex-rs/hepta-ndu/src/recursive.rs) 是有限时域、标量、零噪声递推。它要求 1–512 个事件、sequence 恰好依次为 1..n、非零上下文摘要、无重复事件、上下界 `lower < upper`、终值和即时效用在界内，以及 `0 ≤ discount ≤ 1`。反向计算为

\[
u_k=\operatorname{clip}_{[\ell,h]}
\bigl(c_k+R_q(\gamma_k u_{k+1})\bigr),\qquad q=2^{-32},
\]

其中所有输入为已存储 Q32 值，`R_q` 是最近舍入、恰好中点取偶数。中间加法使用 i128，在裁剪之后才转换回 i64。函数返回整条价值序列与投影次数；它不认证上游行为、支付或输入来源，也不修改当前策略。

[`fixed.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d52a895bec13a449d6c7e9248b688779bf1ffdc/codex-rs/hepta-ndu/src/fixed.rs) 先对两个 i64 raw 值作 i128 乘法，取绝对值，除以 `2^32`，按余数与商的奇偶性舍入，再恢复符号。以下结论以这套确定语义为准。

## 2. 有限时域保序与算术范围

**命题。** 固定已通过校验的事件、上下界和全部身份字段，仅把终值从 u 提高至 v，且二者都在界内，则返回序列每一个位置的值都不会下降。

证明：最近偶数舍入的量化区间按输出整数单调排列，所以 `x≤y ⇒ R_q(x)≤R_q(y)`，包括负数及恰好中点。非负的 γ 保序，加上同一个 c 保序，区间裁剪保序。逐步反向归纳即得结论。改变事件即时效用时也可用同样论证，但仅限逐项不减、其他合同仍固定的比较。

在该函数允许的折扣范围内，Q32 乘法不会因 i64 结果溢出而失败。令 `S=2^32`、折扣 raw 为 `d∈[0,S]`、价值 raw 为 n，则 `|dn|≤2^95`，远小于 i128 正界；乘积不会是 i128 最小负数，`checked_abs` 也安全。因为 `0≤d/S≤1`，最近整数舍入后的幅度不超过整数 `|n|`。负 n 可保留最小 i64 值，正 n 不超过最大 i64 值。随后的两个 i64 raw 值之和由 i128 容纳；裁剪区间的端点本身是 i64，因此最后的转换安全。

此结果适用于 `evaluate_recursive_utility` 的已校验输入，并不声称通用 `mul_q32_ties_even` 对任意两个 Q32 因子都不会溢出。非负折扣条件也不能从这个零噪声递推外推到含 Z 回归反馈的随机 NDU 算子。

## 3. 实数收缩不能直接认证量化 Reset

若把这个有限时域原语扩展成重复 Reset 或无限时域固定点，不能只凭实数折扣 `γ<1` 宣称机器算子具有相同收缩率或唯一固定点。

取精确可表示的 `γ=3/4`、即时效用 c=0，界足够宽以使以下值不受裁剪。以 raw 整数计，机器算子为

\[
\widehat T(n)=\operatorname{roundEven}(3n/4).
\]

于是 `T̂(0)=0`，`T̂(1)=1`，`T̂(2)=2`：第二个等式来自 3/4 最近于 1，第三个来自 3/2 恰好中点取偶数 2。实数映射 T(u)=3u/4 只有固定点 0，机器映射至少有 0、q、2q 三个固定点，而且相邻的 0、q 之间距离不缩小。负侧同样可以出现固定点。

这是对未来无限时域/Reset 扩展的精确反例，**不是当前有限时域函数的缺陷**；当前代码既没有固定点循环，也没有宣称其唯一性。HIA 不能将实数域 Banach 收缩结论替换成未经证明的 Q32 结论。

## 4. 可用的误差结论与停止准则

固定相同的已存储 c、γ、上下界，把实数参照算子定义为 `T(u)=clip(c+γu)`，机器算子定义为 `T̂(u)=clip(c+R_q(γu))`。区间裁剪是 1-Lipschitz；唯一的乘法舍入误差至多 q/2，故

\[
|\widehat T(u)-T(u)|\le q/2.
\]

若真实目标系数还需量化，它的系数误差必须另计，不能包含在这个 q/2 中。对于相同终值的有限时域路径，令 E_k 为机器值与实数参照值之差的上界，则

\[
E_n=0,\qquad E_k\le\gamma_k E_{k+1}+q/2,
\qquad E_0\le\frac q2\sum_{j=0}^{n-1}\prod_{i=0}^{j-1}\gamma_i.
\]

空乘积取 1。所有 γ_k≤1 时，最坏界为 nq/2；若统一 γ_k≤β<1，则为 `q(1−β^n)/(2(1−β))`。真实裁剪可能减小误差，但不能凭经验舍入抵消来减小确定上界。

令 I 为非空闭区间，T:I→I 在该完备域上以 `0≤β<1` 收缩；本节的区间裁剪算子满足自映射条件。若机器候选 u∈I 的实际机器残差为 `r=|u−T̂(u)|`，则相对实数唯一固定点 u*∈I 有

\[
|u-u^*|\le\frac{r+q/2}{1-\beta}.
\]

证明：三角不等式给出 `|u−u*|≤r+q/2+β|u−u*|`。这提供可复核的残差停止界，**不推出机器固定点唯一，也不保证任意未来随机/向量 Reset 都会收敛**。对上述三固定点例子，r=0 时界为 2q，恰好包含 n=2 的机器固定点。

## 5. 两个相邻源码模块不能混作同一策略语义

[`sngr_affine_shadow.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d52a895bec13a449d6c7e9248b688779bf1ffdc/codex-rs/hepta-ndu/src/sngr_affine_shadow.rs) 实现零噪声仿射 fully coupled FBSDE 的 characteristic shooting。单段 continuation 把 `(a,b)` 变成 `(a,b)/(1−aΔt)`，要求分母大于 `1e−10`；正确路径从后继边界反向传递，再正向接状态。文件中的 `naive_sngr_terminal_reset_shadow` 明确是把原终值反复重置的错误对照。不能把该对照函数的存在报成生产实现错误，也不能把它视作 learned stochastic solver。

[`sngr_graph_shadow.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d52a895bec13a449d6c7e9248b688779bf1ffdc/codex-rs/hepta-ndu/src/sngr_graph_shadow.rs) 是最多 256 节点、1024 边、深度 64 的有限 DAG。它验证全部声明节点的形状和深度，拒绝环；chance 使用给定非负概率，允许总和误差 `1e−10`，没有隐式重新归一化；decision 最大化 `task_reward−compute_cost+next_value`，只考虑合法边。精确并列时选**动作名称字典序较小者**，不是其他 actor 可能使用的“合法动作列表中第一项”。一次评分内 memoize 节点；没有把其缓存当作跨修改仍有效。

这三个模块分别是 Q32 零噪声递推、F64 仿射 shooting 和 F64 加性 DAG。后两者的中间舍入需要独立误差分析。它们没有证明 Hepta Neuron 八维 NDU、First-Passage/Reset、CVaR 风险控制或真实 checkpoint 的全局收益改善。

## 6. 对 HIA Weight-Space Programming 的直接要求

规划器应在编辑规格中绑定精度、舍入、裁剪、合法动作和各模块的并列选择规则。Q32 路径可沿用已证明的有限时域保序与显式误差预算；Reset 固定点路径要保留机器残差及实数参照误差界；含 Z 回归反馈的路径还必须满足另文中的完整偏导保序条件。

比较候选与基线时，舍入、拟合、浮点执行和系数量化各自消耗剩余优势裕量。仅有代理平方误差更小、局部解析算子通过或实数收缩，都不足以直接批准权重修改。当前源码已提供可精确移植的局部原语；端到端收益仍需同一可达状态、效用和实际机器动作下的验证。
