# 正 entropic 核作为径向风险代理：偏差与计算成本

本报告给出实数数学结论，不运行新案例、不修改既有算子或实验。结论是：在 Gaussian 仿射 continuation 类上，代理偏差可精确计算；在一般光滑类上，必须另证余项和传播条件。仅缩短步长不会消除两种风险生成元之间的差异。

## 1. 全局径向不等式

对任意实数 \(r\)，

\[
0\le r^2-\tanh^2r\le\frac23r^4.
\tag{1}
\]

证明只需考虑 \(r\ge0\)。由 \(0\le\tanh r\le r\)，令 \(a(r)=r-\tanh r\)，则

\[
a(0)=0,\qquad a'(r)=\tanh^2r\le r^2,
\qquad 0\le a(r)\le r^3/3.
\]

所以

\[
r^2-\tanh^2r=a(r)(r+\tanh r)
\le(r^3/3)(2r).
\]

偶性给出全部实数情形；\(r\ne0\) 时左端严格为正。系数 \(2/3\) 在原点附近不能减小：

\[
\frac{r-\tanh r}{r^3}
=\int_0^1\left(\frac{\tanh(rs)}{r}\right)^2ds
\longrightarrow\int_0^1s^2ds=\frac13,
\]

而 \((r+\tanh r)/r\to2\)。此外总有 \(r^2-\tanh^2r\le r^2\)，故可采用较紧的全局上界

\[
r^2-\tanh^2r\le\min\{r^2,\tfrac23r^4\}.
\tag{2}
\]

## 2. Gaussian 仿射情形的精确差

固定 \(h>0,\nu>0\)，令 \(\xi\sim N(0,I_k)\)、\(\Sigma\in\mathbb R^{d\times k}\)，

\[
X=\bar x+\sqrt h\,\Sigma\xi,\qquad
u(X)=m+g^\top(X-\bar x),\qquad
z=\Sigma^\top g,\quad r=\|z\|_2.
\]

因此 \(\mathbb Eu=m\)、\(\operatorname{Var}u=hr^2\)，且原一阶 Gaussian moment 恰为

\[
h^{-1/2}\mathbb E[u(X)\xi]=z.
\]

比较同一均值、协方差及同一 \(u\) 上的两种 pre-root score：

\[
S_D=m-h\nu\tanh^2r,\qquad
S_E=-\tau\log\mathbb E e^{-u(X)/\tau},\quad
\tau=\frac1{2\nu}.
\]

Gaussian 指数矩给出

\[
\mathbb E e^{-u(X)/\tau}
=\exp\left(-\frac m\tau+\frac{hr^2}{2\tau^2}\right),
\qquad S_E=m-h\nu r^2.
\]

于是精确地有

\[
\boxed{S_D-S_E=\nu h(r^2-\tanh^2r)\ge0.}
\tag{3}
\]

共同的 running-payoff 项加在两 score 上不改变此差。奇异 \(\Sigma\) 也适用；\(r=0\) 时两者相等。\(\nu=0\) 应单独定义为风险关闭、entropic 的 \(\tau\to\infty\) 极限，不能代入 \(1/(2\nu)\)。

非恒定仿射函数不属于 \(C_b^2\)。这里的等式依据 Gaussian 指数可积性成立，不能据此套用仅在有界函数类上证明的全局定理。仅匹配一般分布的均值、协方差也不足以确定其指数矩；Gaussian 假设是本等式的实质条件。

## 3. 外层反解与后置费用

固定相同的 \(\rho,\kappa\ge0\)，定义

\[
F_h(y)=y+h(\rho y+\kappa y^3),\qquad
V_D=F_h^{-1}(S_D)-c,\quad V_E=F_h^{-1}(S_E)-c.
\]

\(F_h'(y)=1+h\rho+3h\kappa y^2\ge1+h\rho>0\)，故 \(F_h\) 在整个实轴上可逆。中值定理和 (3) 给出

\[
\boxed{0\le V_D-V_E\le
\frac{\nu h}{1+h\rho}(r^2-\tanh^2r)
\le\frac{2\nu h r^4}{3(1+h\rho)}.}
\tag{4}
\]

可用 (2) 改善最后一个上界。共同后置费 \(c\) 精确抵消；不能把它移入 \(F_h^{-1}\) 而仍声称等式相同。如果代理实际收费与原方法不同，另加 \(|c_D-c_E|\)，其误差系数为 **1**，不是 \((1+h\rho)^{-1}\)。参数、law 或均值不同也需要单列误差。

对固定非零 \(r\)，(3) 是每步 \(O(h)\) 的模型偏差，而非 \(O(h^2)\) 的离散误差。两者对应的风险生成元分别为 \(-\nu\tanh^2r\) 与 \(-\nu r^2\)；仅令 \(h\to0\) 不会使它们成为同一连续模型。

## 4. 一般 continuation 的边界

不能仅用当前点梯度或一阶 moment 的范数给所有函数套用 (4)。一个有界光滑反例是 \(d=k=1\)、\(X\sim N(0,h)\)，

\[
u(x)=A(1-\cos x),\qquad A>0.
\]

这里 \(u'(0)=0\)，对称性还给出 \(\mathbb E[u(X)X]=0\)。因此梯度版本和实际 Gaussian 一阶 moment 版本的 \(r\) 都为零，径向直接 score 为 \(\mathbb Eu\)。但 \(u(X)\) 非常数，严格 Jensen 不等式给出

\[
-\tau\log\mathbb E e^{-u(X)/\tau}<\mathbb Eu.
\]

所以把代理误差界只写成 \(Cr^4\) 会错误地给出零。

对具有统一导数、系数与指数矩控制的光滑函数，可以另外建立小步展开。例如统一有界的 \(C_b^4\) 函数、固定维数、有界 \(\Sigma\)、\(\tau\ge\tau_{\min}>0\) 和有界步长允许 Taylor 余项控制，得到形如

\[
S_D-S_E=\nu h(r_0^2-\tanh^2r_0)+R_h,
\quad r_0=\|\Sigma^\top\nabla u(\bar x)\|,
\quad |R_h|\le C_{\rm rem}h^2.
\tag{5}
\]

这需要同时控制 entropic 展开及实际一阶 moment 与 \(\Sigma^\top\nabla u\) 的差；不是直接把非仿射函数替成仿射。本文没有为实际 decoder 给出这样的统一 \(C_{\rm rem}\)，也不从有限保存的梯度推断其存在。余项符号未知，所以一般情形也不能照搬 (3) 的单侧顺序。硬 codec、非光滑 decoder 或仅训练 MSE 均不满足这一未验证前提。

## 5. 如何计入有限时域 epsilon

先明确参照算子。一般直接 Gaussian 径向 score 并不自动单调，不能因 entropic 代理为正核就把既有单调误差传播定理套到该参照算子上。

与既有正漂移路线的一个严格局部接口如下。令

\[
H(z)=-\nu\tanh^2\|z\|,\qquad L=\frac{4\nu}{3\sqrt3}.
\]

\(H\) 全局 \(L\)-Lipschitz。对固定包含当前 \(z\) 的集合 \(A\)，以及固定 \(B=\{\beta:\|\beta\|\le L\}\)，

\[
\inf_{\alpha\in A}\sup_{\beta\in B}
\{\beta\cdot(z-\alpha)+H(\alpha)\}=H(z).
\tag{6}
\]

因为内层值为 \(H(\alpha)+L\|z-\alpha\|\ge H(z)\)，取 \(\alpha=z\) 达到等号。对于同一仿射 \(u\)，漂移后的正 Gaussian 期望为

\[
\mathbb E u(\bar x+h\Sigma\beta+\sqrt h\Sigma\xi)
=m+h\beta\cdot z.
\]

故连续控制的正漂移 inf-sup 算子在此类上精确还原 \(S_D\)。这给出了可与正 entropic 核比较的单调参照，而没有宣称一般直接径向 Gaussian 算子也单调。集合必须预先固定并覆盖整个比较域；若采用有限控制网格或 softminmax，还应另计这些误差。

因此，在有限时域证明的其余前提确实满足、且**整个所需比较域**上已有仿射或余项控制时，每个动作可添加已经通过外层反解的误差

\[
\epsilon^{\rm risk}_{t,a}
\le\ell_{t,a}\nu_{t,a}h_t
\min\{R_{t,a}^2,\tfrac23R_{t,a}^4\},
\quad\ell_{t,a}=(1+h_t\rho_{t,a})^{-1}.
\tag{7}
\]

在已证 (5) 的光滑情形，直接径向 score 与 entropic 之间需再加 \(\ell_{t,a}C_{{\rm rem},t,a}h_t^2\)。若实际参照是一般光滑的正漂移 inf-sup，还须独立控制其 pre-root score \(S_P\) 与直接 score 的差 \(\delta_{\rm bridge}\ge|S_P-S_D|\)，再加 \(\ell_{t,a}\delta_{\rm bridge}\)；仿射等式 (6) 不能替代这个一般函数桥接证明。

上述各项已经是 value 层的 epsilon，接入既有 `action_error` 时不能再乘一次 \(\ell\)。数值积分、求根残差、控制网格、后置费差分别按原合同加入，不互相替代。仿射函数类通常也不在非线性反解与动作选择下闭合，故终端仿射不等于全部中间 continuation 仿射。

若已有统一各时刻误差及有效传播系数，其对通常双侧贪心策略界的保守新增项为 \(2\sum_t\Lambda_{0,t}\epsilon^{\rm risk}_t\)。对固定非零 \(R\)，一般量级为 \(O(T\nu R^4)\)，并不随细分时间自动消失。该式不取消可容许反馈、共同域、完整核覆盖、可积性及单调传播条件，也没有给当前 B2 的 action CE 改成 outer-max。

## 6. 成本与偏差的具体取舍

| 路线 | 主要工作 | 可支持的结论 |
|---|---|---|
| 正漂移 inf-sup 网格 | 对每个漂移点求期望；该期望可跨 \(\alpha\) 缓存；仍有 \(|A||B|\) payoff 比较 | 控制维数增加时网格可昂贵；保持原径向生成元的小步一致路线 |
| 正 entropic 核 | 一次正指数期望、一次 log 和同一 \(F_h^{-1}\) | 避开内层控制网格；引入本文量化的风险模型偏差，积分成本仍在 |
| 仿射 Gaussian 闭式 | \(\Sigma^\top g\) 与显式 Gaussian 矩 | 偏差精确；原仿射径向 score 同样有闭式，不能由此声称代理已有实测提速 |

只有在已控制的小 \(R\) 区域，四次项才可能使偏差预算足够小。较大梯度下原惩罚有界、代理二次惩罚无界，方法选择可明显变化。实际求期望的采样/求积误差、保存成本及硬件费用还要各自核算；固定样本的 log-平均不是完整 Gaussian 积分恒等式。

本文建议把 (7) 作为**有条件的代理误差项**供后续固定协议评估。没有自动部署或动态切换，没有训练、推理或自然任务质量增益声明，没有执行任何新实验。
