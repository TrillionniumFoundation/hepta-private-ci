# 真实首次触及、重置和不应期的解析计数算子

这一阶段补足原 `hx_renewal` 的语义差距：其 $F(x,m)$ 是金融期限内的首次触及概率，代码明确将它另行声明为神经时间率。下面直接保留首次触及时刻，构造一个具有严格正重置距离和确定不应期的神经元。它给出可微的计数分布与风险算子，不以指数等待时间替换首次触及 law。

Brownian integrate-and-fire 与 renewal 的联系是已有方法，不能声称是新发明。原始参考包括 Paninski、Pillow、Simoncelli，*Neural Computation* 16 (2004), 2533–2561，[作者全文](https://www.cns.nyu.edu/pub/eero/paninski04-reprint.pdf)；该文说明重置后的独立噪声为何给出相邻间隔的 renewal 结构。以下列出本阶段的模型条件、计算公式及其与仓库 HX 特征的严格对应。

## 1. 模型和可相加的首次触及 law

在活跃期，正的对数安全距离满足

$$dX_t=\mu\,dt+\sigma\,dW_t,\qquad X_0=x_0>0,\quad\sigma>0.$$

首次到达零时记一次脉冲，随后进入长度 $d>0$ 的不应期；不应期结束时重新从距离 $a>0$ 出发，使用新的 Brownian 增量。所有周期的 $\mu,\sigma,a,d$ 相同。若某次首次触及时间为无穷，之后不再发放。它不是持续反馈或任意移动边界模型。

记 $\tau_x$ 为从 $x$ 出发首次触及零的时间，包含无穷的可能性。对 $u>0$，反射原理给出

$$F(x,u)=P(\tau_x\le u)
=\Phi\!\left(-\frac{x+\mu u}{\sigma\sqrt u}\right)
+e^{-2\mu x/\sigma^2}\Phi\!\left(-\frac{x-\mu u}{\sigma\sqrt u}\right),$$

$$f(x,u)=\frac{x}{\sigma\sqrt{2\pi u^3}}
\exp\!\left[-\frac{(x+\mu u)^2}{2\sigma^2u}\right].$$

取 $F(x,u)=0$ 于 $u\le0$。对于 $s>0$，

$$\mathbb E[e^{-s\tau_x};\tau_x<\infty]
=\exp\!\left[-\frac{x}{\sigma^2}
\bigl(\mu+\sqrt{\mu^2+2\sigma^2s}\bigr)\right].$$

Laplace 变换关于 $x$ 的指数可相加，等价地可用空间层级的强 Markov 性。因此独立的 $\tau_x+\tau_a$ 与 $\tau_{x+a}$ 同分布，包括无穷质量。第 $n$ 次脉冲时刻具有分布

$$T_n\overset d=(n-1)d+\tau_{x_0+(n-1)a}.$$

该等式首先是每个到达时刻的分布等式；不将分别抽取的 $\tau_{x_0+(n-1)a}$ 当作相互独立的一整条到达路径。

## 2. 有限个解析项给出完整单日期计数 law

令 $N(t)$ 为截至 $t$ 的脉冲数。定义

$$S_n(t)=P(N(t)\ge n)=F(x_0+(n-1)a,t-(n-1)d),\quad n\ge1,\qquad S_0=1.$$

因为 $d>0$，固定 $t$ 下仅有限项非零，$N(t)\le\lfloor t/d\rfloor+1$；整数边界处最后一项实际为零。于是

$$P(N(t)=k)=S_k-S_{k+1},\qquad
m(t)=\mathbb EN(t)=\sum_{n\ge1}S_n,$$

$$\mathbb EN(t)^2=\sum_{n\ge1}(2n-1)S_n,\qquad
\nu(t)=\frac{d}{dt}m(t)=\sum_{n\ge1}f(x_0+(n-1)a,t-(n-1)d).$$

最后一式的 $\nu$ 是群体平均的发放密度，单个样本仍有离散脉冲。分布可微不意味着随机样本路径对参数具有普通导数。

对 $\eta\ge0$，尾和恒等式给出严格非负的计算式

$$M(\eta,t)=\mathbb E e^{\eta N(t)}
=1+(e^\eta-1)\sum_{n\ge1}e^{\eta(n-1)}S_n.$$

使用 log-sum-exp、expm1 与 log1p 可计算 $\log M$，避免大计数下直接生成 $e^{\eta N}$。$\eta=0$ 时 $\log M=0$，$\partial_\eta\log M=m(t)$；熵风险 $\log M/\eta$ 的连续零极限是 $m(t)$。

## 3. 解析参数导数与不应期边界

令 $A=-(x+\mu u)/(\sigma\sqrt u)$、$B=e^{-2\mu x/\sigma^2}\Phi(-(x-\mu u)/(\sigma\sqrt u))$。恒等式 $e^{-2\mu x/\sigma^2}\phi(-(x-\mu u)/(\sigma\sqrt u))=\phi(A)$ 消去两个导数项，得到

$$F_x=-\frac{2\phi(A)}{\sigma\sqrt u}-\frac{2\mu B}{\sigma^2},\quad
F_\mu=-\frac{2xB}{\sigma^2},$$

$$F_\sigma=\frac{2x\phi(A)}{\sigma^2\sqrt u}+\frac{4\mu xB}{\sigma^3},\qquad F_u=f(x,u).$$

第 $n$ 项对 $(x_0,a,\mu,\sigma,d,t)$ 的导数依次为

$$\bigl(F_x,(n-1)F_x,F_\mu,F_\sigma,-(n-1)F_u,F_u\bigr).$$

固定正 $x_0,a$ 时 $F(x,u)$ 在 $u\downarrow0$ 比任意正幂更快趋于零，所有这些右导数也趋于零。因此穿过 $t=(n-1)d$ 时新增项是平滑接入的，不存在一个需要使用 surrogate gradient 的硬阶跃。可计算的梯度属于该分布算子，尚不等于任意网络的端到端任务收益。

## 4. 与原 HX 的对应和决定性模型差异

对原资产 GBM，固定边界下的 $X=\log(V/V_b)$ 满足 $\mu=r-\delta-\sigma^2/2$。这正是仓库 `kernel.first_hit` 的 $F$，不是额外拟合的 sigmoid。固定原参数时，$\partial_V=V^{-1}\partial_x$、$\partial_{V_b}=-V_b^{-1}\partial_x$；若自由边界由其他参数隐式确定，还须接入其真实导数。

当 $\mu>0$ 时，

$$q(x)=P(\tau_x<\infty)=e^{-2\mu x/\sigma^2}<1.$$

因此该重置系统最终几乎处处停止发放，且

$$P(N(\infty)\ge n)=q(x_0)q(a)^{n-1},\qquad
\mathbb EN(\infty)=\frac{q(x_0)}{1-q(a)}<\infty.$$

仓库 BASE 的对数漂移是正数 $0.08-0.02-0.23^2/2=0.03355$。直接照搬其固定漂移并反复 reset，不会自动成为持续活跃的神经元。两状态模型若使用固定正 hazard 和正恢复率，会有长期线性增加的事件计数；二者的不同来自模型，不是数值误差。

当 $\mu<0$ 时，每个周期几乎处处完成，平均间隔为 $d+a/(-\mu)$，长期平均率为其倒数。$\mu=0$ 时首次触及仍几乎处处发生，但平均活跃等待时间无穷。要获得其他持续发放机制，可以改变漂移、加入反射上边界或恢复反馈；相应生成元与公式必须重新推导，不能借用本节的齐次解析解。

## 5. 闭合范围与下一处接口

本阶段闭合固定参数、固定 reset 点、固定不应期下的真实首次触及计数和解析参数导数。它提供保留触及语义的连续 inter-layer 读数候选：$m(t)$、$\nu(t)$、$\log M$ 或安全距离的条件 law。

跨时间片传递仅一个平均 ready 或 $m(t)$ 并不足以重启此过程。一般情形必须携带尚未吸收的距离分布以及不应期年龄分布，或给出其受控近似。随输入变化的漂移和边界也破坏 $T_n$ 的上述同分布等式。本文不把单日期解析算子报告成已完成一般循环 HCSN 的闭合状态。

## 6. 首次实际资格

冻结协议的首次运行得到 **1,602/1,602 项通过**，本地 CPU 耗时 **79.1989 秒**。没有改门、失败后调参或重复科学运行。范围包括 480 个值案例、5 个完整参数 Jacobian 案例、3 个独立二周期密度卷积、整数不应期日期两侧的相邻 binary64 日期、原 HX 源对照、三类错误机制负对照和非法输入。

| 核对 | 实际最大误差或结果 |
|---|---:|
| mp80 独立计数值，按 $1+|\mathrm{reference}|$ 缩放 | $1.0058\times10^{-15}$ |
| mp80 独立参数微分，按同一尺度缩放 | $3.8592\times10^{-13}$ |
| 二周期密度卷积与直接尾式 | $7.0682\times10^{-17}$ |
| 压力案例的 $\log M$ | $792.2024759966041$ |
| 将有限期概率误当 hazard 导致的概率差 | $0.1289833916$ |
| 相同平均距离、不同距离分布的触及概率差 | $0.0553587975$ |
| 忽略线性边界速度造成的触及概率差 | $0.2785535413$ |

压力案例直接计算 $M$ 会超过常见 binary64 的有限指数范围，log-MGF 与全部解析导数仍为有限值。它验证数值表示，没有证明训练收益。

原 HX BASE 在 $x=0.25$、期限 1 的首次触及概率为 $0.23504840505280372$，本实现为 $0.2350484050528037$；同时核对了对距离、金融利率及波动率的链式导数。取初始和 reset 距离均为 $0.25$，原 BASE 正对数漂移下的最终平均发放总数为 **2.679883698907548**，长期平均率为零。这个有明确语义的反例说明，持续神经发放所需的恢复机制必须写入生成元。

实现只在事前声明的有界参数域上资格通过。对该域内剩余时间 $0<u\le10^{-12}$，Brownian 最大值界给 $F\le2e^{-1.9\times10^9}$；在最大允许计数与 tilt 下仍远低于 F64 范围，程序将这一支明确处理为数值下溢。近概率 1 的舍入修正和数值下溢的机器映射本身未被当作解析导数对象。返回导数是所声明实数分布的导数；全部网格检验也不是全浮点域的形式化误差证明。

首次记录的源身份：

| 文件 | SHA256 |
|---|---|
| `PROTOCOL.json` | `a77b107b33a7214ff6543fdadd8be41e34695fa96e6da3b7921b125acdde9ec7` |
| `model.py` | `633ccfcf192d9cc92d83a92271759f45a9e52edc71b64b293ab8c1dc7928aa27` |
| `oracles.py` | `f3d0d9e70779b8d13bf2e3266fdbb3fcfb0ae741e62243985ed91d54f479fd8b` |
| `qualify.py` | `7cc60aa434ca43f73ef7ae5e6c61095312246348b74b656cd526e2b6c9a9a9a1` |
| `RESULTS.local.v1.json` | `a638eba06ca70fd7315ee54b85ae5cc77fa14c317ded00cba0bfbd07c8b8e45b` |
