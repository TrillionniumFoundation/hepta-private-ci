# HCSN 真实 renewal 算子的精确流、增益边界与下一步测量

日期：2026-12-30。固定研究对象：main 提交 `2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b` 中 Direct Stem 的输入驱动两状态算子。本文给出公开、可逐式复核的数学推导，并将它接到 [COUPLED_PLASTICITY_DERIVATION.md](COUPLED_PLASTICITY_DERIVATION.md) 的证据需求。没有修改生产源码、采用参数候选、执行模型训练或调用新的 HIA 数值核。

**已经成立的局部结论：** 对合法状态盒内的两个初态，在同一外部输入和同一内部时长下，理想实数 renewal 流满足

\[
\|\Phi_\Delta(s)-\Phi_\Delta(\tilde s)\|_\infty
\le e^{-\Delta/2}\|s-\tilde s\|_\infty.
\]

默认最短内部时长为 0.05，局部每 token 的解析上界为 `exp(−Δ_min/2)`，数值约 `0.9753099120283327`；显示小数不是经过向上舍入的可执行上界，严格有理包络见参数推导 P12。这是两状态算子的结论。完整 HCSN 的稠密层间传播、任务输出回馈以及被实际采用的参数更新，仍需要各自的增益证据；本文没有测得完整系统的 q、a、b、p，也没有证明实际 Hepta session 收敛或产生 RSI 净收益。

**更强的条件性结论也可以证明：** 在固定有限层数、固定有限权重、正 RMS ε、正最短内部时长、合法初态、相同任意合法有限外部 token 输入且没有 head/环境反馈的条件下，整个理想实数 HCSN 前馈层叠结构具有指数初态遗忘；第 9.1 节给出共同比较矩阵、显式正权重及换回普通 ∞ 范数后的瞬态系数。未数值量测权重不会阻止这个存在性证明，但实际衰减速率、瞬态大小、机器误差和闭环学习系统仍要分别量测或界定。

## 1. 源码身份与可执行范围

本文先读取固定 Git 对象；本地执行环境短暂离线期间，再通过 GitHub 连接器读取同一提交的原文件。两份原字节快照以 `.txt` 保存，只供身份核对，不导入执行。校验脚本同时检查完整 SHA-256 与 Git blob 身份。

| 源码 | 固定 Git blob | SHA-256 |
|---|---|---|
| [upstream/model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b/tools/hcsn/direct_stem_20261227/upstream/model.py) | `36f6c71d0b01cfab16bb28f2d6e22041587444cd` | `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3` |
| [upstream/config.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b/tools/hcsn/direct_stem_20261227/upstream/config.py) | `2d8cece354840fc1aa952d3d54ea67e97fe9d892` | `82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e` |

关键对应关系：`channels` 定义 Call/Put/Hit；`affine_coefficients` 定义冻结率下的有限时间仿射流；`renewal_scan` 复合各 token 的仿射映射；`HCSNBlock.forward` 在流外还有 RMS 归一化、drive/time/gate/out 四个稠密投影和残差。源码明确将同层旧 boundary 从通道率输入中移除；`one_step_from_preact` 也明确说明局部差分不是总序列导数。[源码原字节](flow_gain_validation/source_reference/model.py.txt)

本文的实数推导对应这些公式。生产实现使用 Float32 或 Float64 状态计算，另有近等速率的三次级数分支；机器舍入、量化、数据类型转换需要额外误差预算。这里的标准库计算没有资格替代已有 Direct Stem、HIA 或完整 Worker 的执行回执。

## 2. 符号、输入正负和合法域

令 d 为 `drive_pre`、τ 为 `time_pre`。源码使用

\[
x=0.825-d,\quad y=\max(x,0),\quad
\Delta=\Delta_{\min}+(\Delta_{\max}-\Delta_{\min})\sigma(\tau),
\qquad \sigma(v)=\frac1{1+e^{-v}}.
\]

默认 `dt_min=0.05`、`dt_max=1`。配置要求二者有限且 `0 < dt_min <= dt_max`；它们是模型内部时长，不是墙钟秒。d、τ、x 都可以为负。不能把输入或 preactivation 默认为非负；非负且有界的是经过通道函数后的 C=Call、P=Put、H=Hit。[配置原字节](flow_gain_validation/source_reference/config.py.txt)

记 a 为源码的 `ready`，b 为 `boundary` 的归一化前状态；源码 state tuple 的存储顺序是 `(b, ready)`，本文为了写三角矩阵使用列向量 s=(a,b)。`boundary=6(b-3/8)`。这些符号不是耦合比较矩阵的交叉增益 a、b；后文把那两个增益另记 α、β。

以下状态盒结论的条件是

\[
0\le a_0,b_0\le1,\quad C,P,H\in[0,1],\quad \Delta\ge0.
\]

默认初态在配置中检查，但底层 `flow_from_preact` 对外部传入的 state 主要做形状和 dtype 处理，不能把上述状态盒假设理解为所有入口自动验证过的事实。需要由实际消费者和测量夹具确认输入有限、状态合法。有限的实数输入也不自动保证任意极端 Float32 矩阵乘法不溢出；机器运行应记录实际范围与非有限值拒绝结果。

## 3. 通道值域和导数：不能遗漏负输入分支

源码 `_constants` 的有理数值为

\[
A=\frac{469}{2474},\quad U=\frac{2944}{11133},\quad W=\frac{640}{3711},
\qquad K=3A+4U-W=\frac{32375}{22266}.
\]

对 x≥0，令 z=e^{-x}，把源码表达式展开得到

\[
C(x)=1-Kz+Az^3+(U+Wx)z^4,\quad
P(x)=(1+3x)e^{-3x},\quad
H(x)=\left(\frac58+\frac{x}{2}\right)e^{-2x}.
\]

对 x<0，源码真正使用的是

\[
C(x)=0,\quad P(x)=1,\quad H(x)=1-\frac38e^{2x}.
\]

因此负 x 的 Hit 接近 1，而不是被裁为零。对 x≥0，导数为

\[
\begin{aligned}
C'&=Kz-3Az^3+(W-4U-4Wx)z^4,\\
P'&=-9xe^{-3x},\\
H'&=-(3/4+x)e^{-2x}.
\end{aligned}
\]

对 x<0，C'=P'=0，H'=−(3/4)e^{2x}。三个函数及一阶导数在零点连续；二阶导数一般不连续。尤其 P 的左二阶导数为 0，右二阶导数为 −9，因此跨零点的中心差分只有一阶截断误差。

**C 值域的证明。** 2A+3U−W=1，C(0)=0。又

\[
C'=z\{3A(1-z^2)+(4U-W)(1-z^3)-4Wxz^3\}.
\]

由 e^{3x}−1≥3x 可得 xz³≤(1−z³)/3；而 4U−7W/3=2432/3711>0，所以 C'≥0。另一方面 4U>W，展开式给出 C'≤Kz≤K。结合 C(+∞)=1，得到 0≤C≤1。P 从 1 单调趋于 0；H 从 x→−∞ 时的 1 单调趋于 x→+∞ 时的 0。因此，理想实数公式本身已给出 [0,1] 值域，源码 endpoint clamp 用来处理舍入端点。

可用的全域一阶上界是

\[
0\le C'\le K<1.455,\quad
-\frac3e\le P'\le0,\quad -\frac34\le H'\le0.
\]

这里的相反符号对后面的输入增益有用；把三个导数绝对值无差别相加会丢失一个可证明的更紧界。

## 4. 冻结单步率的精确流

把 C、P、H 在一个 token 的内部时段固定，设

\[
\lambda=\frac12+H,\quad \mu=\frac34,\quad
c=\frac{3C+9P}{16},\quad \kappa=\frac{3H}{16},\quad
a_* =\frac{1}{2\lambda},\quad b_*=c+\frac H4a_*.
\]

真实两状态方程为

\[
\dot a=\frac12-\lambda a,\qquad
\dot b=\mu\left(c+\frac H4a-b\right).
\tag{1}
\]

其齐次矩阵是

\[
J(H)=\begin{pmatrix}-\lambda&0\\\kappa&-\mu\end{pmatrix}.
\]

先解第一式：a(t)=a_*+(a_0−a_*)e^{−λt}。把它代入第二式，并乘积分因子 e^{μt}，得到

\[
\begin{aligned}
a(\Delta)&=a_*+(a_0-a_*)d_a,\\
b(\Delta)&=d_b b_0+(1-d_b)b_*+g(a_0-a_*),\\
d_a&=e^{-\lambda\Delta},\quad d_b=e^{-\mu\Delta},\\
I(\lambda,\mu,\Delta)&=\int_0^\Delta e^{-\mu(\Delta-u)}e^{-\lambda u}\,du,\quad
g=\kappa I.
\end{aligned}
\tag{2}
\]

当 λ≠μ 时，I=(d_b−d_a)/(λ−μ)；λ=μ 时，I=Δe^{−μΔ}。对应源码仿射系数：`ra=(1-da)*a_*`、`rb=(1-db)*b_*-g*a_*`。两状态是同时从旧 a、b 更新，不能把新 a 代入 `b'=db*b+g*a+rb`。

源码 `events` 还计算 H∫a(t)dt，其冻结率表达式为

\[
H\left[a_*\Delta+(a_0-a_*)\frac{1-e^{-\lambda\Delta}}{\lambda}\right].
\]

这是连续量的积分，不应直接当成已经发生的离散任务事件数或平台调用计数。

**状态盒不变性的证明。** 在 a=0 边界，导数为 1/2；在 a=1，导数为 −H≤0。对 a∈[0,1]，0≤c+Ha/4≤(3+9+4)/16=1，故 b=0 时向内、b=1 时也向内。唯一解始终留在 [0,1]²。这是后续增益证明使用的真实不变域，不要求把合法驱动 d 限为正数。

## 5. 等速率极限与数值稳定

等速率条件是 H=1/4，此时 λ=μ=3/4。它不是方程奇点，只有直接计算 `(db-da)/(lambda-mu)` 会出现 0/0 或消减。

设 r=(λ−μ)Δ。可用无正指数的大范围形式

\[
I=\Delta\,e^{-\min(\lambda,\mu)\Delta}
\frac{-\operatorname{expm1}(-|r|)}{|r|},\quad r\ne0.
\tag{3}
\]

当 r→0，其连续极限是 Δe^{−μΔ}。源码已经采用慢衰减缩放；这避免负 gap 时先产生 e^{|r|}、再乘已下溢的快衰减所造成的 `inf*0`。本文没有把已有修复冒记为新改动。

在 |r|<10⁻⁴ 时，源码使用

\[
I_3=\Delta e^{-\mu\Delta}
\left(1-\frac r2+\frac{r^2}6-\frac{r^3}{24}\right).
\]

由 `(1-e^{-r})/r = ∫_0^1 e^{-rv}dv` 的 Taylor 余项，有

\[
|I-I_3|\le\Delta e^{-\mu\Delta}e^{|r|}\frac{|r|^4}{120}.
\tag{4}
\]

这说明实数 ODE 有精确闭式，而已实现的近等速率机器路径还含一个极小的三次截断项；不能笼统宣称所有 Float32/Float64 位模式都精确。对合法初态，这一积分近似单独造成的 b 误差不超过 κ|I−I₃|，因为 |a₀−a_*|≤1。其余指数计算、系数舍入和矩阵运算误差仍应独立计量。

数值校验覆盖正负 gap、等速率和分支阈值两侧。另用 Δ=4000、H=0 证明旧式负 gap 求值会发生溢出，而慢衰减形式保持有限；4000 是数学压力样本，超出默认 Δ≤1 的配置范围。此时指数下溢到零，不代表浮点获得了无误差实数极限。

## 6. 初态增益与统一衰减界

固定输入下，式 (2) 对初态的 Jacobian 是

\[
D_s\Phi_\Delta=
\begin{pmatrix}d_a&0\\g&d_b\end{pmatrix},\qquad
q_{\infty,\mathrm{exact}}=\max(d_a,d_b+g).
\tag{5}
\]

各元素非负，因此这里的行绝对值和就是精确的局部 ∞ 算子范数。

更有用的是一个不依赖具体 H 的界。两个解的误差 z 满足 z'=J(H)z。令 E=max(|z_a|,|z_b|)。当 |z_a| 取得最大值，右上 Dini 导数不超过 −λE；当 |z_b| 取得最大值，它不超过 (κ−μ)E。因为

\[
\lambda\ge\frac12,\qquad
\mu-\kappa=\frac34-\frac{3H}{16}\ge\frac9{16},
\]

所以 D⁺E≤−E/2，积分即得

\[
q_{\infty,\mathrm{exact}}\le e^{-\Delta/2}.
\tag{6}
\]

若固定 H，可进一步把 1/2 换成 min(1/2+H,3/4−3H/16)，但该界仍可能比式 (5) 保守。多个冻结率 token 在相同输入序列下的误差乘积不超过 exp(−∑Δ_t/2)；H 可以在 token 间改变。

这一结论只描述初态扰动。它不表示 a、b 在任意持续变化的输入下趋于同一个常数；它表示同输入下的两条理想轨迹遗忘初态差异。有限精度每步扰动 η_t 会产生

\[
E_{t+1}\le q_0 E_t+\eta_t,
\quad E_t\le q_0^t E_0+\sum_{j=0}^{t-1}q_0^{t-1-j}\eta_j.
\]

若 η_t≤η，稳态上界为 η/(1−q₀)。未量测 η 时，不能把实数衰减定理直接变成真实 Float32 或 Q24 系统的误差资格。

## 7. 从真实 drive/time 到状态的 Lipschitz 界

### 7.1 将三个通道先当独立输入

对 f 为式 (1) 的右侧，在状态盒内有

\[
D_{(C,P,H)}f=
\begin{pmatrix}
0&0&-a\\
3\mu/16&9\mu/16&\mu a/4
\end{pmatrix}.
\]

它的 ∞ 范数不超过 1。比较两条不同率函数驱动的轨迹并使用第 6 节的同一齐次界，得到

\[
E(t)\le e^{-t/2}E(0)+
\int_0^t e^{-(t-u)/2}\|\delta(C,P,H)(u)\|_\infty\,du.
\tag{7}
\]

这里采用的是非负误差上界，不能用有正有负的平均 Jacobian 抵消最坏扰动。

### 7.2 保留真实通道的符号关系，得到更紧的 drive 界

对通道自变量 x，第一状态方程满足 |∂f_a/∂x|=a|H'|≤3/4。第二状态方程为

\[
\frac{\partial f_b}{\partial x}
=\frac{\mu}{16}(3C'+9P'+4aH').
\]

由于 C'≥0、P'≤0、H'≤0，有

\[
\left|\frac{\partial f_b}{\partial x}\right|
\le\frac{\mu}{16}\max\left(3K,\frac{27}{e}+3\right)
\le0.606223<\frac34.
\]

又 x=0.825−d，因此 ∥∂f/∂d∥∞≤3/4。对同一固定时长、任意合法初态和两个 drive，变参数积分给出

\[
\|\Phi_\Delta(s;d)-\Phi_\Delta(\tilde s;\tilde d)\|_\infty
\le e^{-\Delta/2}\|s-\tilde s\|_\infty
+\frac32(1-e^{-\Delta/2})|d-\tilde d|.
\tag{8}
\]

这在所有有限实数 d 上成立，包括通道零点的两侧；不需要排除 x=0，但高阶差分误差分析要处理其二阶不连续。

### 7.3 time_pre 的单独贡献

在状态盒内，|f_a|≤1、|f_b|≤3/4，所以 ∥f∥∞≤1。固定 C/P/H 时，∂Φ_Δ/∂Δ=f(Φ_Δ)，因此对时长的 Lipschitz 常数不超过 1。又

\[
\left|\frac{d\Delta}{d\tau}\right|
=(\Delta_{\max}-\Delta_{\min})\sigma(\tau)(1-\sigma(\tau))
\le\frac{\Delta_{\max}-\Delta_{\min}}4.
\]

把初态、drive 和 time_pre 的变化分开作三角不等式，就得到可直接用于一层测量的统一界

\[
\|\delta s^+\|_\infty
\le q_0\|\delta s\|_\infty+L_d\|\delta d\|_\infty+L_\tau\|\delta\tau\|_\infty,
\tag{9}
\]

\[
q_0=e^{-\Delta_{\min}/2},\quad
L_d=\frac32(1-e^{-\Delta_{\max}/2}),\quad
L_\tau=\frac{\Delta_{\max}-\Delta_{\min}}4.
\]

默认近似显示值分别是 0.9753099120283327、0.5902040104310499、0.2375；严格界以对应解析式或已证明的向上有理包络为准，不把显示小数当作机器准入上界。它们使用同一个预先固定的 ∞ 范数；参数单位改变时不能原样套用。

### 7.4 供实现核对的精确局部偏导

令 a_*'=−1/(2λ²)，并令 I_λ=−∫₀^Δ u e^{−μ(Δ−u)}e^{−λu}du。则

\[
\begin{aligned}
\partial_H a^+&=a_*'(1-d_a)-\Delta d_a(a_0-a_*),\\
\partial_H g&=\frac\mu4 I+\kappa I_\lambda,\\
\partial_H b^+&=\frac{1-d_b}{16\lambda^2}
+(\partial_Hg)(a_0-a_*)-g a_*',\\
\partial_C b^+&=\frac3{16}(1-d_b),\quad
\partial_P b^+=\frac9{16}(1-d_b),\quad
\partial_C a^+=\partial_P a^+=0.
\end{aligned}
\tag{10}
\]

λ=μ 时，I_λ=−Δ²e^{−μΔ}/2，仍然有限。对 drive 的导数是上述三列与 −(C',P',H') 的乘积；对 τ 的导数是 f(s⁺)Δ'(τ)。计算 I_λ 时也应使用连续极限或稳定矩积分，不能在等速率附近硬除 `(lambda-mu)^2`。本轮用独立 80 位 Decimal 公式核对这一偏导，并以中心差分复查输入与初态 Jacobian。

## 8. 输入随时间变化时的真实区别

冻结率并不是“输入随时间变化也可使用平均率”的近似许可。设 C(t)、P(t)、H(t) 是有界可测的外部输入，λ(t)=1/2+H(t)，Λ(t)=∫₀^tλ(v)dv，则精确变参数表达式是

\[
\begin{aligned}
a(t)&=e^{-\Lambda(t)}a_0+
\frac12\int_0^t e^{-[\Lambda(t)-\Lambda(u)]}\,du,\\
b(t)&=e^{-\mu t}b_0+
\mu\int_0^t e^{-\mu(t-u)}\left[c(u)+\frac{H(u)}4a(u)\right]du.
\end{aligned}
\tag{11}
\]

同输入的初态变化仍满足第 6 节的统一衰减，因为该证明逐时刻成立。不同 drive 轨迹的误差满足

\[
E(t)\le e^{-t/2}E(0)+\frac34\int_0^t e^{-(t-u)/2}|\delta d(u)|du.
\tag{12}
\]

若输入逐段常值，逐段使用式 (2) 并按时间顺序复合就是精确解；源码的 affine scan 利用的是这种结合律。结合律不等于交换律，更不等于使用平均率。数值例子采用真实通道 x₁=−0.8、x₂=1.2，每段长 0.5、初态 (0.35,0.65)：

| 执行顺序 | 终态 a | 终态 b |
|---|---:|---:|
| x₁ 然后 x₂ | 0.47365736964748645 | 0.5045658829900665 |
| x₂ 然后 x₁ | 0.4110075401979677 | 0.5551924747005768 |
| 先平均三个率，再执行 1.0 | 0.4402307606857136 | 0.5302045472928488 |

两种顺序的最大状态差为 0.06264982944951875；第一种与平均率结果相差 0.03342660896177285。[实际校验记录](flow_gain_validation/run_02/RESULT.json)

源码的 time_pre 只选择一个 token 的积分终点 Δ，并没有定义连续变化 τ(t) 应怎样变成钟速。如果后续研究想让钟速在内部时段变化，需要先明确例如 `ds/dt=v(t)f(s,d(t))` 的执行语义，然后重推时间变换；不能直接在式 (2) 中塞入最后一个 τ。

## 9. 稠密层间传播为什么仍要单独审计

固定源码中的一层是

\[
\begin{aligned}
n(x)&=\frac{x}{\sqrt{\|x\|_2^2/m+\epsilon}},\\
d&=W_d n(x)+c_d,\quad \tau=W_\tau n(x)+c_\tau,\\
h&=\sigma(W_h n(x)+c_h),\\
s^+&=\Phi(s;d,\tau),\\
x^+&=x+\rho\,[W_o\{6(b^+-3/8)\odot h\}+c_o].
\end{aligned}
\tag{13}
\]

其中 m 是宽度，ε 默认 10⁻⁶，ρ 默认 layers⁻¹ᐟ²。ρ 的默认值不能代替实际矩阵范数资格。

RMS 的 Jacobian 记 v=√(∥x∥₂²/m+ε)，则

\[
D n(x)=v^{-1}I-\frac{x x^T}{m v^3},\qquad
\|Dn(x)\|_2\le v^{-1}\le\epsilon^{-1/2}.
\]

若保持前文的 ∞ 范数，需使用真正的行和范数 L_N=sup∥Dn(x)∥∞；一个无需额外域信息的保守界是 √m/√ε。不能把 2 范数的 1/√ε 直接当成 ∞ 范数常数。另一方面 ∥n(x)∥₂≤√m，因而固定有限权重给出 `|d_i| <= sqrt(m)*||row_i(W_d)||_2+|c_di|` 的实数范围；实际测量应报告更紧的占用范围与浮点溢出情况。

令各权重范数均为 ∞ 诱导范数，定义

\[
K_l=L_{N,l}(L_d\|W_{d,l}\|_\infty+L_\tau\|W_{\tau,l}\|_\infty),\quad
G_l=\tfrac14L_{N,l}\|W_{h,l}\|_\infty.
\]

由 |6(b−3/8)|≤15/4 以及 gate∈[0,1]，可逐层得到

\[
\begin{aligned}
\|\delta s_l^+\|_\infty&\le q_l\|\delta s_l\|_\infty+K_l\|\delta x_l\|_\infty,\\
\|\delta x_{l+1}\|_\infty&\le R_l\|\delta x_l\|_\infty+S_l\|\delta s_l\|_\infty,\\
R_l&=1+\rho_l\|W_{o,l}\|_\infty(6K_l+\tfrac{15}{4}G_l),\\
S_l&=6\rho_l\|W_{o,l}\|_\infty q_l.
\end{aligned}
\tag{14}
\]

对相同外部 token 输入，δx₁=0。消去各层 x，得到所有旧状态到所有新状态的非负下三角比较矩阵 T：

\[
T_{ll}=q_l,\qquad
T_{lj}=K_lS_j\prod_{r=j+1}^{l-1}R_r\quad(j<l),\qquad T_{lj}=0\quad(j>l).
\tag{15}
\]

这是一条能接到真实权重的上界构造。完整单 token 状态增益的证据应检查 ∥T∥∞ 或更紧的实际总 Jacobian，而不能把所有对角 q_l 的最大值直接叫作完整模型 q。对角局部衰减与大的瞬态层间放大可以同时存在。本轮没有数值量测实际 T，但利用其共同下三角结构，仍然能够严格证明下一节的条件性初态遗忘。

如果输出经 head、工具、环境、下一 token 输入回馈到网络，δx₁ 就不再为零，比较图也不再仅是下三角；这些边必须计入实际 q。若重新加入同层 `d=d(s)` 的连续即时反馈，式 (1) 的 Jacobian 还要加上 `(∂f/∂d)(∂d/∂s)`，原来的固定率仿射 scan 不再直接适用。例如只存在这一反馈且它的 ∞ 增益≤L 时，前面的证明只能给出 D⁺E≤(−1/2+3L/4)E；L<2/3 是这个特定延伸的充分条件，绝不是已测得的 Hepta 事实。

### 9.1 固定参数、无输入闭环的整层叠结构：初态遗忘定理

**先核对真实源码的次序。** `_Backbone._forward_blocks` 逐层执行 `hidden,final_state=block(hidden,state[i])`。`HCSNBlock` 的 drive/time/gate 只由该层输入的逐 token RMS 和稠密投影产生；该层的旧状态只进入自身 renewal scan。`HCSNStem` 先做逐 token input projection，所有层结束后才计算 heads；`HCSNLanguageModel` 的 embedding 与 lm_head 也没有在该次 forward 内建立反向边。因而在理想实数语义中，状态节点 `(layer l, token n)` 只依赖 `(l,n-1)` 与较低层当前 token，完整序列按层计算与逐 token 按层计算是同一个因果依赖图的两种有效顺序。[固定源码](flow_gain_validation/source_reference/model.py.txt)

因此，下面的定理覆盖这份源码的开放输入前馈堆栈，但不覆盖调用方在 forward 之间自行加入的输出采样回馈、工具/环境闭环或权重采用。

**条件。** 层数 L 与宽度有限；权重、bias 固定且有限；残差系数沿用合法配置，固定、正且有限；ε>0；0<Δ_min≤Δ_max<∞；两条轨迹的所有初态在 [0,1]²；每个 token 的外部输入相同、有限，且满足输入形状与 embedding 索引等原入口条件。没有训练/采用、reset、迁移、动态增删层、同层即时状态率反馈，也没有以模型输出生成不同外部输入的闭环。运算先按理想实数公式定义。

**共同上界的存在。** 选择第 9 节的全域 RMS 界 `L_N <= sqrt(m)/sqrt(eps)`，再使用式 (9) 的全域局部常数。所有固定权重范数有限，所以式 (15) 给出一个有限、非负且与 token 输入无关的下三角 T。令 e_{l,n} 是第 l 层两条轨迹在 token n 后的普通 ∞ 状态误差，e_n 为这些非负误差组成的列向量。逐层应用式 (14)，得到对所有 n 和所有共同外部输入序列成立的

\[
e_{n+1}\le T e_n,\qquad
T_{ll}=q_l\le q_0<1.
\tag{17}
\]

使用仅在若干轨迹点估得的局部常数，不能自动得到这个共同 T；存在性在这里由全域解析包络保证。两条轨迹的 learned duration 可以不同，其影响已经包含在 K_l 的 time 通路中。

**谱半径。** 三角矩阵的特征多项式是 ∏_l(z−q_l)，所以

\[
\rho(T)=q_*:=\max_l q_l<1.
\]

这并不要求 ∥T∥∞<1；严格下三角部分可以很大。

**显式共同权重与误差界。** 任取 q_*<r<1，按层顺序定义

\[
v_l=1+\frac{\sum_{j<l}T_{lj}v_j}{r-q_l}.
\tag{18}
\]

分母为正，有限次递归给出有限 v_l≥1。直接代入得到逐分量恒等式

\[
r v_l-(Tv)_l=r-q_l>0.
\tag{19}
\]

定义加权范数 ∥z∥_{∞,v}=max_l |z_l|/v_l。因为 T 非负，诱导范数为

\[
\|T\|_{\infty,v}=\max_l\frac{(Tv)_l}{v_l}=:\gamma<r<1.
\]

由式 (17) 归纳，有 ∥e_n∥_{∞,v}≤γ^n∥e_0∥_{∞,v}≤r^n∥e_0∥_{∞,v}。再换回原来所有状态坐标的普通 ∞ 范数，得到

\[
\|S_n-\tilde S_n\|_\infty
\le C r^n\|S_0-\tilde S_0\|_\infty,
\qquad C=\frac{v_{\max}}{v_{\min}}<\infty.
\tag{20}
\]

这证明的是：任意共同外部输入下，整个理想堆栈对初态差异有一致指数遗忘。输入可以持续变化，因此状态不必趋于常数。所有 token 共用同一 T 和 v；证明没有把“每步分别稳定”误当成任意矩阵乘积稳定。

**瞬态系数必须公开。** 例如非负比较矩阵 `T=[[1/2,0],[4,1/2]]` 的普通单步 ∞ 范数是 4.5。取 r=3/4，式 (18) 给 v=(1,17)，γ=25/34<3/4，因而普通状态范数上界是 `17*(3/4)^n`，而不是 `(1/2)^n`。这只是比较代数例子，不是已测得的 HCSN 权重。大模型的 C 可能非常大；构造权重用于证明存在性，不能省略 C 后把短期物理误差放大藏起来。

对机器扰动，若能够另外证明逐步 `e_{n+1} <= T e_n + eta_n`，则

\[
\|e_n\|_{\infty,v}\le r^n\|e_0\|_{\infty,v}
+\sum_{j=0}^{n-1}r^{n-1-j}\|\eta_j\|_{\infty,v}.
\]

若普通 ∞ 误差输入统一不超过 η，则可进一步给出 `C*r^n*E0 + C*eta/(1-r)` 的普通范数上界。当前没有资格化实际全模型的 η、C 或有效时间尺度；没有该机器误差前提，就不能把式 (20) 宣称为所有部署 dtype 的已验证行为。

该定理不包含慢更新映射 G。若参数随两条轨迹的不同状态而改变，必须回到 q、α、β、p 的耦合比较；若 head 或环境产生不同输入，也必须计入该闭环。理论上证明固定参数开放输入堆栈具有初态遗忘，既不证明其任务答案正确，也不证明 RSI。

如果把上述加权范数用于耦合可塑性判据，α、β、误差输入和参数范数之间的转换也必须在同一范数体系重新计算，并公开 C。不能只把 q 换成 γ，却沿用另一套单位下的交叉增益。

## 10. 与可塑性比较矩阵 q、a、b、p 的精确接缝

沿用已有推导的状态误差 e、慢参数误差 d_θ，避免重名，把交叉增益写成 α、β：

\[
\begin{pmatrix}e^+\\d_\theta^+\end{pmatrix}
\le
\begin{pmatrix}q&\alpha\\\beta&p\end{pmatrix}
\begin{pmatrix}e\\d_\theta\end{pmatrix}
+\begin{pmatrix}r\\s\end{pmatrix}.
\]

设 F 是**真实一次状态推进**，G 是**真实一次被采用的更新**，在同一不变域、同一预先固定范数及执行顺序内，光滑分支所需的常数是

\[
q\ge\sup\|D_SF\|,\quad
\alpha\ge\sup\|D_\theta F\|,\quad
\beta\ge\sup\|D_SG\|,\quad
p\ge\sup\|D_\theta G\|.
\tag{16}
\]

非光滑分支应改用有限增量不等式或明确的跳变误差预算。当前推导已经提供 F 中局部 renewal、drive、time 的解析贡献，以及真实稠密堆栈的组合办法；它没有提供 G 的 β、p。

| 所需证据 | 本文已提供 | 尚须沿真实路径补齐 |
|---|---|---|
| q：状态到状态 | 两状态式 (5)/(6)，稠密层组合式 (14)/(15) | 固定模型权重、总状态坐标、head/环境反馈、总序列导数和域上界 |
| α：参数到状态 | 式 (9)/(10) 的局部输入敏感度 | 所有被编辑张量、输入投影与 out/gate 通路、参数单位以及实际旧状态传播 |
| β：状态到更新 | 没有冒充测得 | 真实提案/评价/采用顺序中的更新器，含资格迹、优化器状态和门控 |
| p：参数到更新 | 没有冒充测得 | 真实更新映射及其参数/优化器状态响应 |
| r、s：误差输入 | 近等速率截断界和误差传播形式 | Float32/Q24 量化、迁移、恢复、reset 及采用跳变的实测/证明预算 |

几个必须保留的语义条件：

1. `Candidate` 是候选，不能把提案产生当成参数已经采用。G 应绑定原有的评价和采用路径；本任务没有新增 owner，也没有改变更新授权。
2. 纯推理 HOLD 参数时，参数差异保持不变，即 p=1、β=0；它不满足已有严格双变量收缩命题的 p<1 前提。可以证明固定参数状态的遗忘，不能借此宣称参数子系统也收缩。
3. 若 G 使用优化器动量、eligibility trace 或持久记忆，那些量必须包含在所选慢状态中，或者作为有界外部输入明示。省略它们会让同一个 θ,S 对应多个不同的下一步，连映射定义都不完整。
4. 既有判据 `(1-q)(1-p)>αβ` 要求非负有效上界和 q,p<1。只把学习间隔拉长，不能代替交叉通路证据；改变实际更新率后需要重新求常数。
5. 更新前后读取旧/新快照的顺序应与已有耦合推导一致；否则先重推周期矩阵。reset、分化、合并、阈值采用和离散 rank 选择的跨分支变化，不能由某一光滑分支的局部导数包办。

## 11. 可以直接实施的测量计划

### 11.1 先冻结一个明确的测试对象

通过现有研究消费者选定一个已接纳的源 profile、不可变权重与配置，记录全部 blob/权重摘要、dtype、scan 模式、state tuple 顺序以及输入序列。首个对象应为当前已资格化的小型 stem，不应换成另一个标量图来填数。为状态与各组参数预先规定范数和单位；报告 raw 误差，不能事后扩大单位让比较矩阵看起来收缩。

冻结四类域：合法 state 盒；外部输入与其真实编码域；实际参数允许变化的闭集；允许的采用/恢复/迁移分支。对每层记录 d、τ、gate、Δ、H、norm 分母和权重行和的范围。先用式 (14)/(15) 算保守上界；失败说明这个上界不足，不能据此宣布真实模型不稳定。

对于第 9.1 节覆盖的固定参数开放输入堆栈，应直接报告 T、γ、v 与 C。即使普通 ∞ 单步上界大于 1，初态遗忘存在性仍已成立；可以选明确的多 token 长度 N，使 C·r^N<1，并报告 N、累计成本和全段误差预算。这样的块增益不能冒充单 token 性能，接入更新 G 时也要重新计算该完整块的交叉增益。

### 11.2 同时做解析上界和总导数诊断

在小型真实模型上，按实际一 token 或完整序列的 F 计算所有初态坐标到输出状态的总 Jacobian，或者逐坐标 JVP/VJP 得到同等结果；必须保留 lower-layer、scan、normalization、time 和 gate 的链式依赖。不要 detach 旧状态，也不要用 `one_step_from_preact` 的局部结果冒充总序列导数。

对可完整形成的 Jacobian，∞ 范数取最大行绝对值和。随机方向、幂迭代和少量中心差分只给出诊断或下界，不能称为域上的 Lipschitz 证书。要把逐点结果升级为式 (16) 的上界，应使用可审计的区间/分段导数传播，或解析包络加明确余量。穿过 x=0 的二阶不连续时应切分区域，不能假定全域 Hessian 平滑。

先做单 token、短序列、冷重开前后相同 frontier 的一致性，确认计算的是同一个 F；随后才扩展序列长度。记录所有实际 forward、backward、native 调用、失败样本及读取成本。单步测量和完整序列测量分开，不能把更多 token 的单位工作量藏在同一“步”里。

### 11.3 沿真实更新接缝测 α、β、p

α 的扰动必须施加到实际可编辑张量，并经过原有 loader/角色约束；比较同一旧状态下 F_θ 与 F_{θ+δθ}。例如在固定输入 x 下，归一化输出有界，可以先用 `||δW_d||_∞ sqrt(m)+||δc_d||_∞` 接入式 (9)，再把所有更早层和 out/gate 参数的贡献继续传播。不能只测 drive 权重却报告“全部参数增益”。

β、p 要在隔离、可丢弃且保留原 owner 合同的实验分支中，调用真实学习器产生候选，经过既有评价与采用语义定义 G。纯候选诊断可以先做，但结果必须命名为 candidate-map gain。门控阈值两侧、Rejected/HOLD/Candidate/Adopted、fenced parent、旧 frontier 与 cold reopen 都应保留具体响应；不允许为方便求导跳过原有拒绝路径。

若没有可接通的真实 G，这一项明确保持开放。先得到小模型可复现的四条通路和误差预算，再决定是否需要 Colab/Kaggle 的全模型计算；没有必要用长时训练替代这个接缝问题。

### 11.4 进入稳定性结论的门槛

只有当同一域、同一单位、同一执行语义上的非负共同上界 q、α、β、p 已成立，并把机器与迁移误差计入 r、s 后，才可应用已有小增益判据。还应单独报告未用于拟合这些界的任务质量、资源成本和更新后的持续效果；稳定性本身不证明能力提升，能力提升一次也不证明递归自改进效率。

## 12. 本轮实际数值校验、失败保留和成本

程序：[validate_flow_gain.py](flow_gain_validation/validate_flow_gain.py)。它只使用 Python 标准库，不导入 upstream 文件。正式通过记录：[run_02/RESULT.json](flow_gain_validation/run_02/RESULT.json)；1,114 条通道/流/Jacobian 明细：[CASES.jsonl.gz](flow_gain_validation/run_02/CASES.jsonl.gz)。同一个结果文件还保存输入顺序反例、极端负 gap、两类时变输入和阈值两侧样本。

| 检查 | 数量或结果 |
|---|---:|
| 通道值域、单调性、导数与差分样本 | 256 |
| 两状态流对独立 80 位 Decimal 闭式 | 840 |
| 等速率/近等速率分支边界样本 | 7 |
| 独立 512 子步 RK4 固定率流 | 36 |
| 初态、drive、time_pre Jacobian 点 | 18 |
| 成对输入扰动界 | 240 |
| 连续时变输入 profile，分别做 256/512/1024/4096 子步 | 2 |
| 最大 Decimal 状态误差 | 2.220446049250313×10⁻¹⁶ |
| 最大 Decimal 积分误差 | 1.1102230246251565×10⁻¹⁶ |
| 同率半群复合最大误差 | 2.220446049250313×10⁻¹⁶ |
| 固定率独立 RK4 最大误差 | 7.532863222081687×10⁻¹⁴ |
| 输入 Jacobian 中心差分最大误差 | 5.683877079762367×10⁻⁷ |
| 初态 Jacobian 中心差分最大误差 | 6.774347749427534×10⁻¹¹ |
| 样本状态增益/输入增益/成对扰动上界的正超额 | 均为 0 |

输入 Jacobian 的较大差分误差发生在跨通道零点的设置，不能与 Decimal 闭式误差混为一谈。时变输入的 4096 子步是数值参考而非区间证明；零点穿越 profile 的 1024 与 4096 子步最大差为 6.64171495579069×10⁻¹⁰，不能据此声称全域四阶误差资格。

首次校验在通道中心差分阶段失败，已保留 [run_01/FAILURE.json](flow_gain_validation/run_01/FAILURE.json) 和当时脚本摘要。原因是 x=0 的 P 左右二阶导数不同：h=10⁻⁶ 时，中心差分约为 −(9/4)h，误差 2.2500334928565735×10⁻⁶，超过原定 10⁻⁶ 阈值。把差分步长改为 10⁻⁷ 后，误差为 2.2537527399890678×10⁻⁷；保留了原接受阈值。只改了本轮校验脚本，没有修改生产公式或放宽接受标准。

正式通过运行使用 Python 3.12.16、binary64 有效位数 53、Decimal 精度 80，脚本测得墙钟 1.3771190729967202 秒。它不是完整对话成本，首次失败和诊断还另有成本。模型 forward、Torch import、native 调用、backward、optimizer、Cell owner/journal 调用均为 **0**。因此它不会增加此前 53,760 次 native 图回放计数，也不会增加任何完整 HCSN 模型资格计数。

复现命令，输出目录必须不存在：

```sh
python3 -B research/cell_system_review_20261230/flow_gain_validation/validate_flow_gain.py \
  --output /tmp/hepta-hcsn-flow-gain-recheck
```

此命令对旁边的固定源码快照验摘要后，执行独立参考计算；不需要 GPU、Torch 或 Git 对象目录。本轮环境短暂离线没有导致改用长实验，也没有改变任何模型与运行权限。连续域结论来自前文证明，有限样本用于发现推导/公式/实现顺序错误；它们不测完整模型增益。

### 12.1 整层叠证明的独立精确 Fraction 检查

新增 [check_cascade_fraction.py](flow_gain_validation/check_cascade_fraction.py)，结果保存在独立目录 [cascade_fraction/RESULT.json](flow_gain_validation/cascade_fraction/RESULT.json)，没有覆盖前面的 run_02。它用 Fraction 对 150 个非负下三角比较矩阵核对式 (18)/(19) 的精确残差、加权范数以及 1 至 32 次矩阵幂的普通 ∞ 上界，共 4,800 次幂上界检查。其中 50 个矩阵另外由逐层误差递推构造，并对每个基向量核对式 (15) 的独立消元结果；111 个矩阵的普通单步 ∞ 范数大于 1，仍全部满足共同加权衰减结论。

它还拒绝四个不满足假设的例子：单位对角元、反向层依赖、负比较系数，以及 r 不大于最大对角元。所有有理数案例保存在 [EXACT_CASES.jsonl.gz](flow_gain_validation/cascade_fraction/EXACT_CASES.jsonl.gz)。包含 40/41 这样的对角元仅用于覆盖慢衰减比较量；由 `exp(1/40)>1+1/40` 可知它也是默认局部 `exp(-1/40)` 的严格有理上界，但这些矩阵都不是实际训练权重。

该独立检查的脚本墙钟为 1.8829247370013036 秒；模型/native/optimizer 调用和实际权重矩阵读取均为 0。连续参数域的结论由第 9.1 节证明给出，有限 Fraction 网格只核对代数实现与层次顺序。

```sh
python3 -B research/cell_system_review_20261230/flow_gain_validation/check_cascade_fraction.py \
  --output /tmp/hepta-hcsn-cascade-fraction-recheck
```

## 13. 本轮闭合了什么，下一项是什么

本轮闭合的是：从固定源码的真实 Call/Put/Hit 映射，到有限 Δ 的两状态精确流，再到合法域上的初态衰减、drive/time 敏感度和近等速率数值处理的推导链，并给出独立有限核验。通过真实源码的同 token 三角依赖，还证明了固定参数、无外部输入闭环的理想完整堆栈具有一致指数初态遗忘，保留普通范数下的瞬态系数 C。这把耦合可塑性讨论中的 F 接到了实际算子及其真实层序，而没有把 G 也假定为收缩。

下一项已经具体到可以实施：选定现有消费者能接纳的真实小 stem，保存权重与状态域，按式 (14)/(15) 计算全层比较界，按完整状态执行测总 Jacobian，再接真实候选/采用映射测 α、β、p。完整模型增益、输出反馈闭环、更新器的共同上界及真实 RSI 净收益仍保持开放；本报告没有用一个稳定的标量回放替代这些证据。
