# 块内连续移动自由边界：固定绝对 reset 的非平稳 renewal 算子

## 新增范围

现有 `FINITE_RENEWAL.md` 给出固定边界/固定 reset margin 的有限 renewal 公式；`boundary_transport/BOUNDARY_TRANSPORT.md` 给出冻结块之间边界突然移动的概率状态推送。这里解决其间一个严格可解的新增情况：**边界在整个观察区间持续线性运动，reset 的绝对位置固定，因此每一轮的 reset margin 不同。**

过程为 `dY=mu dt+sigma dW`，边界 `b(t)=b0+c t`，固定绝对 reset 为 a，确定 refractory 时间 d>0。规定 `sigma>0`、初始 `x0=Y0-b0>0`，且整个有限区间 `[0,T]` 内 `a-b(t)>=g_min>0`。事件达到下边界，refractory 结束时才返回 a。没有对时间变化边界冻结。

换坐标 `X=Y-b(t)` 后，活动漂移为 `nu=mu-c`，而在绝对时间 u 释放的 reset margin 是 `g(u)=a-b0-c u`。同时改变这两项是精确移动边界梯度的关键。

## 1. 精确单次首达核

从正 margin x 出发，首达时间密度为

\[
f_\nu(t;x)=\frac{x}{\sigma\sqrt{2\pi t^3}}
\exp\!\left[-\frac{(x+\nu t)^2}{2\sigma^2t}\right],\quad t>0.
\]

该式允许 `nu>=0` 时到达质量不足 1；数值参考的独立 inverse-Gaussian 抽样只使用 `nu<0` 的参数例。

定义因果核

\[
k_c(t,s)=1_{t>s+d}f_\nu(t-s-d;g(s+d)).
\]

预期事件流密度 J 满足精确非平稳 renewal 方程

\[
J(t)=f_\nu(t;x_0)+\int_0^{t-d}J(s)k_c(t,s)ds.
\tag{1}
\]

证明只用 strong Markov 性与每次固定 refractory：在时间 s 发生的事件，于 s+d 从绝对位置 a 再启动；此后首次事件时间的条件密度正是 k。对所有以前的事件强度积分得到 (1)。这不是把输入历史换成平均 margin。

## 2. 有限解析核展开、完整质量与无歧义计数

令 `K_c` 为 (1) 的积分算子。每应用一次至少推进 d 时间，所以在有限 `[0,T]` 上，充分大的整数 m 满足 `K_c^m=0`。因此

\[
J=(I-K_c)^{-1}f_0=\sum_{k:\,kd<T}K_c^k f_0.
\tag{2}
\]

这是有限精确核展开，不需要无限级数收敛或 `||K||<1` 假设。一般 c≠0 时，各轮 margin 随释放时间变化，积分不再归并为固定边界的单一加距离 CDF；把它冒充旧有限和会改变模型。

累计事件数为 `M(T)=int_0^T J(t)dt`，也可由独立恒等式计算

\[
M(T)=F_\nu(T;x_0)+
\int_0^{T-d}J(s)F_\nu(T-s-d;g(s+d))ds.
\tag{3}
\]

令 `S=1-F`。完整状态的活动质量与 refractory 质量分别为

\[
A(T)=S_\nu(T;x_0)+\int_0^{T-d}J(s)S_\nu(T-s-d;g(s+d))ds,
\]
\[
R(T)=\int_{\max(0,T-d)}^T J(s)ds.
\]

由 (1) 积分，恰有 `A(T)+R(T)=1`。完整活动密度可将 S 换成对应 killed transition density；完整 refractory 年龄密度由 `J(T-age)` 给出。不能只保留 A 或 M 替代后续传播所需的密度/年龄状态。

## 3. 精确切线与反向梯度

记 `f_x`、`f_nu` 为密度偏导：

\[
f_x=f\left[\frac1x-\frac{x+\nu t}{\sigma^2t}\right],
\qquad f_\nu=-f\frac{x+\nu t}{\sigma^2}.
\]

速度导数同时通过相对漂移与 reset gap：

\[
\partial_c f_0=-f_\nu(t;x_0),\quad
\partial_c k_c(t,s)=-f_\nu-(s+d)f_x.
\tag{4}
\]

对 (1) 求导得

\[
(I-K_c)J_c=f_{0,c}+(\partial_c K_c)J.
\tag{5}
\]

其逆仍为同一个有限展开。对任何积分读出 `L=int w(t)J(t)dt`，令

\[
(I-K_c^*)\lambda=w,
\quad
L_c=\langle\lambda,f_{0,c}+(\partial_c K_c)J\rangle.
\tag{6}
\]

这给出反向 BP，而不通过判断脉冲的离散比较求导。正 reset gap 使核及其参数导数在重新启动的零时刻具有指数衰减，消除了积分核边界的伪奇点。若 reset gap 接近零，必须重新分析条件数和事件积聚；当前模型明确排除此情况。

## 4. 实现与独立验证

`affine_boundary_renewal.py` 实现精确核、因果 Volterra 复合梯形求积、切线和反向伴随。**解析核及方程精确，数值积分具有明确网格误差**；没有把数值积分称为完全闭式 forward。时间网格要求 d 与 T 对齐，外部输入不参与模型。当前参考计算为二次时间复杂度、线性存储，未声称加速器训练优势。

实测 `mu=-.7,sigma=.45,b0=0,c=.06,Y0=.5,a=.8,d=.2,T=3`：

- 最细 `h=.005` 的预期事件数 `2.6831275789700846`。
- 质量残差按 `.02,.01,.005` 从 `2.513e-6` 降至 `6.221e-7` 再降至 `1.555e-7`，符合二阶求积趋势。
- 移动边界速度梯度 `6.607058315756193`，与重新求解两次 forward 的中心差分相差 `1.662e-8`。
- 前向切线与反向伴随在浮点精度内一致，完整数值见 JSON。
- c=0 时回到现有固定边界有限 CDF 和；计数误差 `1.654e-9`。
- 400,000 条独立轨迹使用每一轮精确 inverse-Gaussian 首达时间，不做 Brownian 时间离散；其均值 `2.681955`，标准误 `0.0013444973`，与数值 renewal 结果相差 `-0.8722` 个标准误。

该 Monte Carlo 没有使用 CDF、密度导数或 Volterra 积分实现，因此提供了独立的 reset 时序与移动边界语义验证。

复验：`python affine_boundary_renewal.py --output /absolute/path/recheck.json`。首次结果在 `affine_boundary_renewal_validation.json`；增加独立伴随后记录在 `affine_boundary_renewal_validation_adjoint.json`。

## 5. 下一层扩展的准确接口

对任意给定平滑 b(t)，换坐标后的漂移为 `mu(t)-b'(t)`，仍有同样的非平稳 renewal 结构，但首次到达核需由对应非平稳吸收扩散求解，不能直接代入上述 inverse-Gaussian 公式。若 b 或 mu 又依赖全网 J 与记忆状态，得到耦合 Volterra/状态方程，其存在、稳定性和梯度需要额外条件。

本次闭合的是连续运动仿射边界这一严格非平稳子类；与非线性反馈 generator 的 QVI 求解是两项互补构造，尚未宣称把二者任意组合后仍有相同闭式解。
