# HCSN：He–Xiong 方程独立复核、边界微分与近边界数值修补

用户日期：2026-12-09（America/New_York）。本文件是并行研究的中间交付。重新推导的 killed-resolvent、boundary moment 和 renewal 公式在仓库历史研究中已经存在；本轮不把它们记作新增理论。新增交付是独立原方程参考、完整九参数边界导数、历史价格求值器的近边界修补及 80 位独立验证。

## 1. 文献身份与原模型

正式来源：Zhiguo He and Wei Xiong, “Rollover Risk and Credit Risk,” *The Journal of Finance* **67**(2), 391–430 (2012), DOI [10.1111/j.1540-6261.2012.01721.x](https://doi.org/10.1111/j.1540-6261.2012.01721.x)。作者官网的[正式发表版 PDF](https://www.princeton.edu/~wxiong/papers/rollover.pdf)共 39 页。

原模型包含有限期限滚动债务、股权、最优违约自由边界及首次触达量。债务的流动性折现率为 \(q=r+\ell\)，股权折现率为 \(r\)。其 Eq. 8、Eq. 11、Eq. 12 分别对应债券、股权方程和边界。Call 可以作为股权型继续价值的神经通道名；Put 必须明确指信用损失、首达概率还是折现首达量。它们不是原文提供的一对普通欧式期权。原模型终止于 default，重复发放需要另行加入再生语义。

本轮核实的历史实现确实保留完整有限期限模型，不应误称为只有永久首达指数。已有 SOURCE_MODEL_MAPPING.md 已区分金融定价生成元与神经 force 生成元，并记录了特殊受约束参数族的双通道 C1 延拓。下面的数学是独立重推与数值修补依据。

## 2. 完整有限期限模型的矩量表达

令 \(b=V_B\)，\(x=\log(V/b)>0\)，并定义

\[
\nu=r-\delta-\sigma^2/2,\quad
\mathcal L=\nu\partial_x+\tfrac12\sigma^2\partial_{xx},\quad
d_r=\sqrt{\nu^2+2r\sigma^2},
\]
\[
\eta=(d_r-\nu)/\sigma^2>1,\qquad
\gamma=(d_r+\nu)/\sigma^2>0.
\]

上述 \(\eta>1\) 使用 \(\delta>0\)。设 \(m>0\)，\(p=P/m,c=C/m,R=\alpha b/m,q=r+\ell\)。首次触达概率和折现触达量分别为

\[
F_m(x)=\Phi\!\left(\frac{-x-\nu m}{\sigma\sqrt m}\right)
 +e^{-2\nu x/\sigma^2}\Phi\!\left(\frac{-x+\nu m}{\sigma\sqrt m}\right),
\]
\[
G_{q,m}(x)=e^{(-\nu+d_q)x/\sigma^2}
 \Phi\!\left(\frac{-x-d_qm}{\sigma\sqrt m}\right)
+e^{(-\nu-d_q)x/\sigma^2}
 \Phi\!\left(\frac{-x+d_qm}{\sigma\sqrt m}\right),
\quad d_q=\sqrt{\nu^2+2q\sigma^2}.
\]

指数乘高斯尾概率应先计算 log-CDF；\(1-F\) 宜由负的 expm1(logF) 取得。债务价值为

\[
d(x,m)=c/q+e^{-qm}(p-c/q)(1-F_m(x))+(R-c/q)G_{q,m}(x).
\]

股权源项可以写成

\[
f_b(x)=\delta b e^x-A-BF_m(x)+(\alpha b/m-D_0)G_{q,m}(x),
\]
\[
A=(1-\pi)C+(1-e^{-qm})(p-c/q),\quad
B=e^{-qm}(p-c/q),\quad D_0=c/q.
\]

股权满足 \((r-\mathcal L)E=f_b\)，\(E(0)=E_x(0)=0\)，并排除增长过快的齐次模态。

### 2.1 独立推导：Green 核与自由边界

在零点被吸收的固定边界扩散，其 resolvent 核为

\[
R_r(x,y)=\frac{e^{\nu(y-x)/\sigma^2}}{d_r}
\left[e^{-d_r|y-x|/\sigma^2}-e^{-d_r(y+x)/\sigma^2}\right].
\]

它可由带漂移热核的 reflection 结构对时间作 Laplace 积分取得。边界导数为

\[
\partial_xR_r(0,y)=\frac2{\sigma^2}e^{-\eta y}.
\]

因此 smooth fit 等价于

\[
\int_0^\infty e^{-\eta y}f_b(y)\,dy=0.
\]

令 \(I_F=\int_0^\infty e^{-\eta y}F_m(y)dy\)，\(I_G=\int_0^\infty e^{-\eta y}G_{q,m}(y)dy\)，则

\[
\boxed{b=\frac{A/\eta+B I_F+D_0I_G}
 {\delta/(\eta-1)+(\alpha/m)I_G}}.
\]

分母中第一项应计算为

\[
\frac\delta{\eta-1}=\frac{\sigma^2}{2}(\gamma+1),
\]

以免 \(\eta\approx1\) 时发生相消。该式来自特征方程恒等式。它保持完整有限期限模型，旧 RolloverCell 已采用相同矩量思路。

### 2.2 Gaussian-CDF 积分

定义

\[
J(k,c,h)=\int_0^\infty e^{-ky}\Phi((c-y)/h)\,dy
=\frac{\Phi(c/h)-e^{-kc+k^2h^2/2}\Phi(c/h-kh)}k
\]

以及可去极限

\[
J(0,c,h)=c\Phi(c/h)+h\phi(c/h).
\]

令 \(a=\nu/\sigma^2,z_q=d_q/\sigma^2,h=\sigma\sqrt m\)，可得

\[
I_F=J(\eta,-\nu m,h)+J(\eta+2a,\nu m,h),
\]
\[
I_G=J(\eta+a-z_q,-d_qm,h)+J(\eta+a+z_q,d_qm,h).
\]

\(\eta+a-z_q\) 可以为负。高斯尾衰减保证 J 对任何实数 k 有限，不能擅自要求 k 正。实现使用 log-CDF、expm1 和可去极限；独立参考对极端尾部小 k 分支使用数值积分。

## 3. 九参数边界导数

令 \(Q=e^{-kc+k^2h^2/2}\Phi(c/h-kh)\)。利用高斯密度恒等式，

\[
J_c=Q,\qquad J_h=\phi(c/h)-khQ,
\]
\[
J_k=\frac{(c-kh^2)Q+h\phi(c/h)-J}{k}.
\]

在 \(k=0\) 取连续极限 \(-\int_0^\infty y\Phi((c-y)/h)dy\)。沿边界商式 \(b=N/D\) 传播得到

\[
\partial_\theta b=
\frac{\partial_\theta N-b\,\partial_\theta D}{D}.
\]

无需对 root-finding 迭代反传，也没有错误地除以 smooth-fit 的零导数。boundary_with_gradient 为 r、delta、sigma、coupon、principal、maturity、recovery、tax、liquidity 九个参数提供上述导数。固定绝对状态还应链入

\[
\partial_\theta x=\frac{\partial_\theta V}{V}
-\frac{\partial_\theta b}{b}.
\]

这只是原有限期限算子的局部精确导数，不是整个任务网络权重的闭式最优解。

## 4. 本轮可复现修补：近边界股权相消

### 4.1 问题

历史纯数学 producer native_contract.py 默认参数给出
\(b=67.44151539060368\)。一般域解析 resolvent 把若干 O(1) 项相减，得到 O(x²) 的股权；x 很小时舍入相消压过真实值。

| log-margin x | 历史 float64 equity | 同一方程稳定值 |
|---:|---:|---:|
| \(10^{-14}\) | \(-3.62794\times10^{-14}\) | \(4.63723\times10^{-26}\) |
| \(10^{-8}\) | \(-1.08838\times10^{-13}\) | \(4.63723\times10^{-14}\) |
| \(10^{-6}\) | \(4.63623\times10^{-10}\) | \(4.63722\times10^{-10}\) |
| 0.1 | 3.872219899612998 | 3.872219899613058 |

合法默认模型中的这些负数是舍入问题。不能简单截断为零后声称正确实现。接近零时相对误差很大，绝对误差仍约 \(10^{-13}\)；本轮没有测定对实际任务准确率的影响。

### 4.2 等价 Volterra 修补

由于边界矩量为零，Green 表达可重写为

\[
E(x)=\frac1{d_r}\int_0^x
[e^{-\gamma(x-y)}-e^{\eta(x-y)}]f_b(y)\,dy.
\]

括号通过
\(-e^{-\gamma z}\operatorname{expm1}[(\eta+\gamma)z]\)
计算，\(z=x-y\)。导数同样可稳定计算：

\[
E_x(x)=\frac1{d_r}\int_0^x
[-\gamma e^{-\gamma(x-y)}-\eta e^{\eta(x-y)}]f_b(y)\,dy.
\]

由此得到近边界独立检查

\[
E(x)=-f_b(0)x^2/\sigma^2+O(x^3),\qquad
E_x(x)=-2f_b(0)x/\sigma^2+O(x^2).
\]

修补在短区间使用固定八节点 Gauss–Legendre 求积，一般域保留历史闭式实现。源项写成边界值加增量。短区间依据高斯宽度和特征根尺度选择。它没有增加负值截断，没有修改参数、边界、期限或金融动力学。

这是局部数值稳定化，不是新的纯闭式实现。切换处仍有浮点量级差异，已作检查；更广生产域需要自适应误差阈值或严格余项界。

### 4.3 独立高精度验证

高精度程序以原始一般域 closed resolvent 在 80 位精度求值，没有使用相同 Volterra 求积作为自身对照。覆盖两份历史实现、七组 maturity/liquidity、\(10^{-14}\) 至 \(10^{-2}\) 的八个 margin，并同时检查股权与 x 导数，共 224 个比较。

| 项目 | 结果 |
|---|---:|
| 修补后最大相对误差 | \(6.74750\times10^{-12}\) |
| 切换点最大归一化差异 | \(3.34763\times10^{-12}\) |
| 九参数显式边界导数对 80 位 mpmath.diff 的最大归一化误差 | \(1.24213\times10^{-14}\) |
| 20 组有限期限矩量闭式对独立积分最大绝对误差 | \(3.74700\times10^{-16}\) |
| 基准边界独立 smooth-fit 矩量残差 | \(4.44089\times10^{-15}\) |

**真实负值保留。** 七组参数中的 \(m=.02,\ell=.2\) 有 32 个比较的高精度延续值或导数为负。这属于该正 smooth-fit 根不满足最优股权 admissibility/QVI 条件；旧研究已有独立 gate。修补准确保留这些符号，没有将模型域问题混作舍入问题，也不替代 admissibility 判定。

## 5. 连续再生信息流

对固定 log drift、扩散和边界，正距离 x 的首达密度为

\[
f(t;x)=\frac{x}{\sigma\sqrt{2\pi t^3}}
\exp\!\left[-\frac{(x+\nu t)^2}{2\sigma^2t}\right].
\]

其 Laplace transform 为

\[
H_s(x)=e^{-\beta_sx},\qquad
\beta_s=\frac{\nu+\sqrt{\nu^2+2s\sigma^2}}{\sigma^2}.
\]

当 \(\nu<0,s>0\)，计算
\(\beta_s=2s/(\sqrt{\nu^2+2s\sigma^2}-\nu)\)
更稳定。固定 reset gap g>0、不应期 d≥0，期望事件率满足

\[
j=f_x+j*k,\qquad k(t)=\mathbf1_{t>d}f(t-d;g),
\]
\[
\boxed{\widehat j(s)=\frac{H_s(x)}
{1-e^{-sd}H_s(g)}}\qquad(s>0).
\]

这是一种严谨的连续通量；单条路径依然有离散触达，群体期望可连续。既有仓库还拥有更丰富的完整密度/年龄、移动边界及正延迟反馈理论。

本轮 renewal_laplace 的五参数解析导数与有限差分最大绝对差约 \(1.05\times10^{-10}\)。它把 log drift 和 sigma 当独立参数；若外层参数关系使二者关联，仍需链式求导。

### 5.1 正性与记忆

核离散优先使用区间首达概率质量，而非尖峰处单点密度；极窄峰需要稳定 tail difference 或积分。不应期应有因果移位，active mass、age、reset 注入共同保持守恒。离散网格递推不能称为原连续 semigroup 的无误差更新。

只传边界或少数价格均值不能确定一般初态的未来首达流。旧 no_finite_closure 已有反例。压缩密度和年龄状态需要误差控制与任务收益证据。

### 5.2 解析通道不自动等于脉冲动力学

标量自治 ODE 没有非平凡周期轨道；单次首达模型在吸收后停止。重复脉冲需要 reset、refractory、额外恢复状态、延迟、时变驱动或噪声。若两个通道只是同一标量 x 的函数，瞬时 Jacobian 秩至多为 1；非线性双特征可能有用，却不等于两个独立动态自由度。

Call 的值不是天然恢复力。将其或其导数加入 drift 后，实际生成元变了，价值方程通常须重解。最新历史 force/gauge 理论已有一致子类，但独立双力可学习性、任意时变输入可解性和真实任务收益仍须分别证明。

## 6. PenPhase 的既有代数性质

主线 phase 版本为 \(v'=u-v,z'=-z\)，在 v=.5 重置 v=0 并使 z 增加 1。因此 \(q=z+2v\) 在事件时连续，且满足 \(q'=2u-q\)。没有额外 bump 时，消息精确等价于一阶低通。

这是旧 PHASE_ALGEBRA_AND_INTEGRATION.md 已记载的性质，本轮只独立核实。它也表明不能仅凭阈值 if 判断完整输出不光滑：observable 可以抵消事件跃迁。额外 phase bump 的贡献仍需要消融；完整事件时刻与状态导数不能遗漏。

## 7. 文件与范围

- hx_exact_reference.py：完整有限期限独立参考、九参数边界导数、首达与 renewal Laplace 导数。
- hx_exact_reference_results.json：矩量、PDE、近边界二阶系数、梯度和极端 margin 的检查。
- verify_hx_stabilization.py：读取固定历史源，生成修补副本与 diff，作 80 位验证。
- he_xiong_reference_stabilized.py、native_contract_stabilized.py：修补副本。
- 两份 stabilization.patch：最小统一 diff。
- hx_stabilization_high_precision.json：224 个比较、切换点与九参数高精度导数。
- hx_prior_comparison.json：最初发现问题的默认参数逐点对照。

原历史文件未被本子任务改动。这些标量数值检查不是大模型实验，未证明多模态质量/成本优势，也没有把剩余 blocker 宣布全部完成。下一轮任务实验可在接近边界的可训练参数域比较旧/新求值器的稳定性与完整成本；普通域一致性已有当前证据。
