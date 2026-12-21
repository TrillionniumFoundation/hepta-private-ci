# 有符号动作价值接入现有 HIA 选择核

本桥把上游控制器给出的四个有限动作价值接入已编译的 `choose` ABI。已有 17 状态桥使用恰好能被 Q16 表示的动作矩，本桥补充有负数、非零量化误差及临近并列值的情形。上游可以给出 CE 价值、负的动作指数矩或其他统一尺度的动作价值；必须明确该尺度，不能混加各模态原始分数。

## 输入与保留语义

可行集为 \(I=\{i: \mathrm{mask}_i=1,\ c_i\le b\}\)。预算与费用为非负 u32，费用须为已知费用或已成立的上界。上游应先证明剩余预算能够完成必需输出，再给出可行 mask。`choose` 返回 4 只表示这个菜单无可行动作，不自动授权 Emit。

给定有限估计价值 \(\widehat Q_i\)，定义每状态共同偏移与定点编码：

\[
 L=\min_{i\in I}\widehat Q_i,\qquad
 z_i=\lfloor S(\widehat Q_i-L)\rfloor,\qquad S=2^{16}.
\]

`z_i` 放高 32 位，费用放低 32 位；保持原 HIA 函数和原生文件不变。只编码可行动作的价值；未通过 mask 或预算的动作仍由原核拒绝。若 \(I\) 为空，直接保留原 sentinel 语义。若任何可行编码超过 u32，主机桥明确报错，绝不截断或饱和。共同偏移允许所有原始价值均为负，也允许非常大的共同基线；实际可编码的价值跨度仍有限。

Python `float` 使用 `Fraction.from_float` 精确保留输入二进制值，再完成减法和 floor。因此接口不会在打包前先把 u64 转为 JavaScript Number，也不会加入额外十进制舍入。已经发生在上游 float 计算中的精度损失不由本桥恢复。NaN、无穷、bool 伪整数、负成本和越界 mask 被拒绝。

## 命题一：单侧 floor 的局部误差界

令 \(\delta=1/S\)，重构值为 \(\widetilde Q_i=L+z_i/S\)。精确有理数计算直接给出

\[
 0\le \widehat Q_i-\widetilde Q_i<\delta.
\]

若原生选择满足 \(\hat a\in\arg\max_{i\in I}z_i\)，并列取最小编号，则

\[
 \max_{i\in I}\widehat Q_i-\widehat Q_{\hat a}<\delta.
\]

证明：取估计值最优动作 \(a\)，写 \(\widehat Q_i=\widetilde Q_i+e_i\)，其中 \(0\le e_i<\delta\)。因 \(\widetilde Q_{\hat a}\ge\widetilde Q_a\)，有
\(\widehat Q_a-\widehat Q_{\hat a}\le e_a-e_{\hat a}<\delta\)。证毕。

此处可以用一个量化单位，原因是所有误差同向。若改为任意双侧误差且只有绝对值上界，则不能直接使用该收紧结果。

## 命题二：分离 critic 误差与量化误差

若同一可行集上有 \(\max_i|Q_i-\widehat Q_i|\le\varepsilon\)，则

\[
 \max_i Q_i-Q_{\hat a}<2\varepsilon+\delta.
\]

证明：在真实最优动作和选中动作处各用一次估计误差界，再应用命题一。若真实最优动作唯一且与次优动作的间隙大于 \(2\varepsilon+\delta\)，则原生选择必为该最优动作。

量化以内的近并列值可以改变动作。固定方案故意包含 16 个这样的菜单：原生核按定点值正确选较小编号，精确价值的最优编号却不同，真实损失仍严格小于一个量化单位。将这些不同决定保留下来，比把离散化笼统称作“与连续求解完全相同”更准确。

## 多步控制中的位置

若有限时域每个状态的 \(\widehat Q_t\) 已经满足对真实最优 continuation 动作值的统一误差界 \(\varepsilon_t\)，且 Bellman 聚合器对 continuation 是单调、\(\beta_t\)-Lipschitz，则逐步贪心的价值损失不超过

\[
 \sum_{t=0}^{T-1}\left(\prod_{j=0}^{t-1}\beta_j\right)(2\varepsilon_t+\delta_t).
\]

这是局部残差递推的直接结果；空乘积取 1。它依赖上游价值和可行集假设，不能将当前接口资格检查解释为已证明神经 critic 的 \(\varepsilon_t\)。若传入的是负指数矩而报告 CE，还需要明确正的指数矩下界来控制对数变换误差。

## 实施范围

`signed_q16_bridge.py` 是主机编码接口，HIA 执行现有整数选择核。它没有把指数、对数、encoder、decoder 或矩阵训练编译进 HIA。核的功能依据来自保留的原始源码、原生字节与既有验证；新检查仅增加实际 ABI 在非零定点误差、有符号价值和受控 critic 误差下的证据。完整对照仍须由真实训练和生成实验提供。
