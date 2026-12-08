# 将 harmonic NDU 接到混合生成过程时的跳跃项

本文件是已有正值 harmonic profile 的具体数学延伸，面向真正的有限
强度跳跃。它不把当前 Hepta interval-end reset 自动认作 Poisson 核，
也不主张所有 NDU 都有相同生成元。

## 1. 给定策略下的 profile

采用 BSDE 符号约定
\[
dU_t=-f_tdt+Z_t^\top dW_t+\int K_t(e)\,\widetilde N(dt,de).
\]
`N` 有可预测 compensator `nu_t(de) dt`。要求正值域内
`U_t>=m>0`、`U_(t-)+K_t(e)>=m`，并满足计算所需可积性。
设 `Y=-1/U`。Itô 公式的有限跳跃校正为
\[
-\frac1{U+K}+\frac1U-\frac K{U^2}
=-\frac{K^2}{U^2(U+K)}.
\]
因此
\[
dY_t=\left[-\frac f{U^2}-\frac{\|Z\|^2}{U^3}
-\int\frac{K(e)^2}{U^2(U+K(e))}\nu_t(de)\right]dt
+\frac Z{U^2}dW_t+\int\frac{K(e)}{U(U+K(e))}\widetilde N(dt,de).
\]

要与归一化生成元 `g(t,Y)=ell_t Y^2+delta_t Y` 相容，必须取
\[
f(t,U,Z,K)=\ell_t-\delta_tU-\frac{\|Z\|^2}{U}
-\int\frac{K(e)^2}{U+K(e)}\nu_t(de).
\]
代入后正好得到 `dY=-g(t,Y)dt+...`。
Brownian 情况下的 `-||Z||^2/U` 不能覆盖有限跳跃项。
跳跃坐标也不是简单的 `K/U^2`，而是 `K/[U(U+K)]`。

给定策略、usual conditions、足够的 martingale representation、bounded
positive terminal utility、bounded `ell>=0` 和 `delta>=0` 时，可在包含
确定性 barriers 的紧负区间上把 `g` 扩展成全局 Lipschitz driver。
对该标准有限时域 BSDE 作存在唯一性和比较，再用 barriers 确保解没有
离开扩展前区间，就得到这个受限正值 profile 的解。若信息过滤还有
未表示噪声，须增加相应 martingale 项；不能用一个拟合 Z 隐藏它。
这不是对任意未受界神经参数或整个控制最优化存在性的自动证明。
完整的正值区间、comparison 和逆变换证明见
[固定政策附录](POSITIVE_HARMONIC_JUMP_BSDE_WELLPOSEDNESS.md)。

## 2. Jump comparison 的具体检查

固定 `U`，单个 jump risk 项对 `K` 的导数为
\[
\frac{d}{dK}\left(-\frac{K^2}{U+K}\right)
=\frac{U^2}{(U+K)^2}-1>-1.
\]
如果跳前后都在 `[m,M]`，则 `1+derivative` 位于
`[(m/M)^2,(M/m)^2]`。这给出该 profile 的严格正 jump-comparison
系数；一般递归 driver 不自动拥有它。

## 3. HJB 中的有限跳跃和 first-passage reset 不同

对未补偿的有限强度 state generator，令
`K=V(t,s+Gamma)-V(t,s)`，普通 generator 的 jump 项是 `int K nu`。
与上面的 utility risk 项合并后为
\[
\int\left[K-\frac{K^2}{V+K}\right]\nu(de)
=\int\frac{VK}{V+K}\nu(de)
=-V^2\mathcal L_{jump}(1/V).
\]
这与 `Y=-1/V` 后的 generator 完全一致。如果 state SDE 改用
compensated convention，则其 generator 还包含 `-grad(V) Gamma`
校正和相应 drift；不能把两个约定混用或重复扣减 compensator。

真正的连续 first-passage reset 由边界命中触发。其值函数应满足
明确的 reset/impulse 边界条件；在没有独立瞬时成本或时长时，例如
`V(t,s_pre)=V(t,Reset(s_pre))`。若有 refractory state、reset cost、
duration 或交付事件，须把它们一起放进状态和对应边界算子。
不能为了使用上面的有限强度积分，随意给这类边界事件造一个 Poisson
强度。当前 interval-end reset 则应按它自身的离散转移核递归。

## 4. 小步展开与实现检查

固定当前 utility `u`，在一步 `dt` 内至多一次跳跃：不跳的概率为
`1-dt sum(lambda)`，跳 `k_j` 的概率为 `lambda_j dt`，且 `u+k_j>0`。
直接对这组离散结果做 harmonic 聚合得到
\[
H=u+dt\sum_j\lambda_j\frac{u k_j}{u+k_j}+O(dt^2).
\]
这正是上述 generator 的 jump contribution，不是单纯的期望跳幅，
也不是把 Brownian 局部二次项照搬到有限 jump。

例如 `u=2,k=-1.5`：真实归一化 jump 为 `-1.5`，错误线性化为
`-0.375`；真实 risk penalty 为 `4.5`，以 `k^2/u` 代替仅为 `1.125`。
在大幅负跳跃/重置附近，忽略分母中的 successor utility 会造成实质偏差。

`harmonic_jump_reference.py` 用有理数精确验证 180 组 Itô、坐标和
comparison 恒等式，并检查五个递减 `dt` 的离散展开。它没有神经、
训练或媒体调用。它提供 profile 实现的解析对照，不替代真实神经核
的完整离散图梯度、正值域和成本资格。
