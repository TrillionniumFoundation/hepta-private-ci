# 一维漂移扩散的阈值 reset：折现价值、梯度与受限逆构造

本稿是一份独立解析合同。它不修改现有 HCSN/Phase/金融 first-hit 公式，不声称已运行 Brownian 模拟或实测。首次到达变换与强 Markov 性核对了一手来源[S1,S2]；以下给出所需推导，不把确定性 ODE 的路径盐跃公式迁入扩散。

## 1. 合同、非爆炸与费用存在

固定实数 \(\mu,\ell,\kappa,x,r,h\)，满足 \(x<h,r<h\)，并固定 \(\sigma>0,\rho>0\)。两次事件之间
\[
dX_t=\mu\,dt+\sigma\,dW_t.
\]
在首次到达 \(h\) 时支付事件成本 \(\kappa\)，立即把状态置为 \(r\)，继续同一系数的扩散；每次如此。事件前后分别为 \(X_{T_n-}=h,\ X_{T_n}=r\)。没有其他终止、等待、控制、边界或外生现金流。常数 running 成本 \(\ell\) 在整个无限时间轴持续发生。数学允许成本为负；若要求非负成本，再加 \(\ell,\kappa\ge0\)。

\(W\) 相对通常增广滤过为标准 Brownian motion；到达时间是停止时。强 Markov 性使每次有限事件之后的驱动增量重新成为独立 Brownian motion[S2]。从 \(r\) 到 \(h\) 的周期长度可取为独立同分布的扩展正随机变量 \(\tau^{(n)}\in(0,\infty]\)。连续路径与 \(r<h\) 保证周期严格正。存在 \(\varepsilon>0,p>0\) 使 \(P(\tau^{(n)}\ge\varepsilon)=p\)；独立性和 Borel–Cantelli 给无限多个这样的周期，故周期和发散。若某一周期为无限，则之后不再发生事件。两种情况均无有限时刻内无限次 reset；这个论证不需要有限平均周期。

令首次到达自由过程的时间为
\[
\tau_h^{\,z}=\inf\{t\ge0:z+\mu t+\sigma W_t=h\},\qquad z<h,
\]
并约定 \(e^{-\rho\infty}=0\)。\(T_n=\infty\) 时也不支付事件成本。定义
\[
V(x)=E_x\left[\int_0^\infty e^{-\rho t}\ell\,dt+
 \sum_{n\ge1}\kappa e^{-\rho T_n}\mathbf1_{\{T_n<\infty\}}\right].
\]
下一节将证明 \(E\sum_n e^{-\rho T_n}<\infty\)，因此此定义绝对可积，即使 \(\ell,\kappa\) 有符号也无条件求和歧义。瞬时 reset 不占 Lebesgue 时间，不重复收取 running 成本。

## 2. 首次到达变换：直接证明及尺度

置
\[
\nu=\sqrt{\mu^2+2\rho\sigma^2},\qquad
k=\frac{\nu-\mu}{\sigma^2}=\frac{2\rho}{\nu+\mu}>0.
\]
这是 \(\frac12\sigma^2k^2+\mu k=\rho\) 的唯一正根；\(k\) 与事件成本 \(\kappa\) 不同。

**命题。**
\[
q_z:=E_z[e^{-\rho\tau_h}\mathbf1_{\{\tau_h<\infty\}}]
       =e^{k(z-h)},\qquad 0<q_z<1.
\]

**证明。** 对未 reset 的自由过程，令
\[
M_t=e^{-\rho t+k(X_t-h)}
=e^{k(z-h)}e^{k\sigma W_t-\frac12k^2\sigma^2t}.
\]
指数 martingale 与有界停止给 \(E M_{t\wedge\tau_h}=e^{k(z-h)}\)。在 \(\{\tau_h>t\}\) 上，连续路径仍在 \(h\) 下方，故
\(0\le M_t\le e^{-\rho t}\)；在 \(\{\tau_h\le t\}\) 上，停止值为 \(e^{-\rho\tau_h}\)。令 \(t\to\infty\)，余项由上述确定上界趋零，得到公式。无需假设到达时间几乎必然有限。证毕。

[S1]的单位扩散系数公式用 \((X_t-z)/\sigma=W_t+(\mu/\sigma)t\)、正阈值 \((h-z)/\sigma\) 变换后与此式一致。这里没有把 \(\sigma\) 和方差 \(\sigma^2\) 混用。另令 \(\rho\downarrow0\) 并用单调收敛，可得
\[
P_z(\tau_h<\infty)=
\begin{cases}1,&\mu\ge0,\\
\exp(2\mu(h-z)/\sigma^2),&\mu<0.
\end{cases}
\]
这是对永不触发路径的处理，不是额外停止策略。

## 3. Renewal、价值边界与有界解唯一性

记 \(q=q_x,\ s=q_r,\ D=1-s>0\)。强 Markov 性逐次给
\[
E_x[e^{-\rho T_n}\mathbf1_{\{T_n<\infty\}}]=q s^{n-1}.
\]
对非负项使用 Tonelli，
\[
E_x\sum_{n\ge1}e^{-\rho T_n}\mathbf1_{\{T_n<\infty\}}=\frac qD.
\]
所以绝对成本期望不超过 \(|\ell|/\rho+|\kappa|q/D\)，且
\[
\boxed{V(x)=\frac{\ell}{\rho}+\frac{\kappa q_x}{1-q_r}.}
\]
同一结论的 renewal 方程为
\[
V(x)=\frac{\ell}{\rho}(1-q_x)+q_x[\kappa+V(r)].
\]
首段 running 积分使用 \(E\int_0^{\tau_h}e^{-\rho t}dt=(1-q_x)/\rho\)，在 \(\tau_h=\infty\) 上也成立。解 \(x=r\) 的标量方程后得到盒中结果。

取左极限 \(x\uparrow h\)：
\[
\boxed{V(h-)=\kappa+V(r).}
\]
这是碰到边界即付费并跳转的价值匹配，没有声称两侧普通空间梯度相等。给定 \(r<h,\rho>0\)，它也确定唯一有界的 \(C^2\) 内部解：
\[
\tfrac12\sigma^2V_{xx}+\mu V_x-\rho V+\ell=0,\quad x<h.
\]
常系数方程的另一个指数根为负，其指数项在 \(x\to-\infty\) 发散；有界性排除它。剩余解 \(\ell/\rho+C e^{k(x-h)}\) 经边界式给 \(C=\kappa/D\)。若不加有界性或等价左端条件，仅非局部边界一式不足以指定一般二阶 ODE 解。

严格 \(r<h\) 不能省略：\(r\uparrow h\) 时 \(D\downarrow0\)，\(\kappa\ne0\) 的事件费用量级发散；\(r=h\) 的立即再次触发不是本合同。

## 4. 参数偏导：始终固定初始坐标再求导

在开参数域 \(x<h,r<h,\sigma>0,\rho>0\) 内，闭式为光滑函数。以下偏导把未列参数及初始坐标 \(x\) 固定：
\[
a=h-x,\quad b=h-r,\quad A=\frac qD,\quad
H=a+\frac{bs}{D}>0.
\]
由根方程求导，
\[
k_\mu=-\frac k\nu,\qquad
k_\sigma=-\frac{\sigma k^2}{\nu},\qquad k_\rho=\frac1\nu,
\qquad A_k=-AH.
\]
因而
\[
\boxed{
\begin{aligned}
V_h&=-\frac{\kappa kq}{D^2},&
V_r&=\frac{\kappa kqs}{D^2},\\
V_\mu&=\frac{\kappa A H k}{\nu},&
V_\sigma&=\frac{\kappa A H\sigma k^2}{\nu}.
\end{aligned}}
\]
完整链式所需的其余偏导为
\[
V_x=\kappa kA,\quad V_\kappa=A,\quad V_\ell=1/\rho,\quad
V_\rho=-\ell/\rho^2-\kappa A H/\nu.
\]
例如 \(A_h=-kq/D^2\)，分母 \(D_h=ks\) 的贡献不能漏；\(A_r=kqs/D^2\) 是固定初始 \(x\) 的 reset 设计导数。若 \(\kappa>0\)，提高阈值降低价值，提高 reset 点、漂移或扩散系数提高事件成本部分；若 \(\kappa<0\) 则相应符号反转。这只是这个固定常系数/常成本模型的结论。

这些是从已证明的期望闭式求导，不需要把“对每条路径求导”与期望交换，也没有证明某种 Monte Carlo pathwise 梯度估计器成立。

## 5. 移动边界链：法向项与 reset 参数项都保留

令任意设计参数 \(\theta\) 改变系数、成本、阈值或 reset 点；\(V_\theta\) 表示在空间自变量固定时的参数导数。对边界恒等式沿设计族求导，得到
\[
\boxed{
V_\theta(h-)+V_x(h-)\,h_\theta
=\kappa_\theta+V_\theta(r)+V_x(r)\,r_\theta.}
\]
边界处的导数取内部光滑公式的左极限，不假定已把价值定义到 \(x>h\)。若还改变最初状态 \(x(\theta)\)，总目标的梯度另加 \(V_x(x)x_\theta\)。

四个独立参数分别满足
\[
\begin{aligned}
V_h(h-)+V_x(h-)&=V_h(r),\\
V_r(h-)&=V_r(r)+V_x(r),\\
V_\mu(h-)&=V_\mu(r),\\
V_\sigma(h-)&=V_\sigma(r).
\end{aligned}
\]
这里 \(V_r(r)\) 是先取 reset 参数偏导再在空间点 \(x=r\) 取值；它不等于复合函数 \(r\mapsto V(r;h,r,\ldots)\) 的全导数。上节闭式逐项满足这些式子；\(\kappa\) 参数则满足 \(V_\kappa(h-)=1+V_\kappa(r)\)。

空间梯度不服从常数 reset 的确定性 Jacobian 匹配：\(R(x)=r\) 给 \(DR=0\)，但当 \(\kappa\ne0\) 时
\[
V_x(h-)=\kappa k/D\ne0.
\]
一维固定边界只是一个点，价值匹配本身不产生法向导数等式。内部二阶生成元及其左端条件才共同决定该导数。作为另一核对，系数梯度在内部满足
\[
(\mathcal L-\rho)V_\mu=-V_x,\qquad
(\mathcal L-\rho)V_\sigma=-\sigma V_{xx},\quad
\mathcal L=\mu\partial_x+\tfrac12\sigma^2\partial_{xx},
\]
并配上上述非局部边界链。

## 6. 为什么不能使用确定性的 \(1/\gamma\) 路径盐跃

ODE 公式以可微轨迹和非零事件横截速度
\(\gamma=g_t+g_x f^-\) 为前提。这里 \(f=\mu\) 只是漂移，不是随机轨迹的瞬时速度。在每个有限 reset 后，先看下一周期的未 reset 自由延拓 \(\widehat X_t=r+\mu t+\sigma\widetilde W_t\)。强 Markov 性给
\[
\frac{\widehat X_t-r}{t}=\mu+\sigma\frac{\widetilde W_t}{t}
\sim N(\mu,\sigma^2/t).
\]
这组随机变量在 \(t\downarrow0\) 时不紧，故不能有有限的概率极限。实际过程与自由延拓在下一次到达前一致；该周期严格正，所以两者在每条路径上足够短的右邻域相同。实际 reset 后的路径也不能具有 ODE 所需的有限右速度。连续 first-passage 还包含噪声与边界的作用，不能用 \(1/\mu\) 替代事件时钟导数。

尤其 \(\mu=0\) 时，\(k=\sqrt{2\rho}/\sigma>0\)，前述价值与参数偏导仍完全有限，而所谓 \(1/\gamma=1/\mu\) 已无定义。这里取得的是期望价值的解析梯度；没有声称固定 Brownian 样本下的到达时间可按普通 ODE 隐函数微分，也没有把离散监测格的 crossing 当连续首次到达。存在其他随机梯度方法不在此否定范围；它们需要自己的适用性证明。

## 7. 已知 law 的目标值构造，及其可识别性范围

固定所有动力学、几何、折现与 running 成本，并允许设计事件成本 \(\kappa\)。给定在固定初始点 \(x\) 的目标值 \(v\)，因为 \(q/D>0\)，唯一所需成本为
\[
\boxed{\kappa=(v-\ell/\rho)\frac{D}{q}.}
\]
若必须 \(\kappa\ge0\)，可达值恰为 \(v\ge\ell/\rho\)。有成本上限时还要检查该公式落在允许区间。这是指定已知概率律下的成本设计；改变 \(\kappa\) 本身不改变路径分布，不能包装成对行为或未知权重的恢复。

若要设计一个真正影响触发行为的参数，可固定 \(\kappa>0,x,r,\mu,\sigma,\rho,\ell\)，令 \(d=v-\ell/\rho>0\)，则唯一候选阈值为
\[
h=\frac1k\log\left(e^{kr}+\frac{\kappa e^{kx}}d\right).
\]
只有该值严格大于 \(\max(x,r)\) 才属于本合同；否则目标在此受限设计族内不可达。该式来自
\(d=\kappa e^{kx}/(e^{kh}-e^{kr})\)，并与 \(V_h<0\) 的唯一性一致。没有自动调参、样本搜索或数值求解。

这些构造不识别一般 parameter field。甚至在本模型中，若 law 未知，只观察同一固定 \(\rho\) 下的价值，任取固定 \(k>0\) 及任意 \(\sigma>0\)，令
\[
\mu=\rho/k-\sigma^2k/2.
\]
所有这些不同 \((\mu,\sigma)\) 都有同一个正根 \(k\)，从而在相同 \(\ell,\kappa\) 下给所有合法 \(x,h,r\) 相同价值。这个例子只针对固定折现率的价值观测，不声称完整到达时间分布、多折现率观测或已知 \(\sigma\) 也无法区分它们。有限 token 答案更不是自动给定此处的已知 law、成本或非局部价值边界。

## 8. 与已有实现的边界、来源和执行状态

本稿的可执行对象若后续实施，应单独绑定一维常系数扩散、连续监测到达、固定 reset、常数 running/event 成本及无限期折现。有限 horizon、状态相关成本、状态相关 diffusion、带延迟 reset、随机 reset、多 guard/跳跃、优化控制或原 HCSN 金融首达表达式，都不能仅改符号便声称被本证明覆盖。该结论是标准扩散/renewal 理论在此合同下的自包含专门化，不主张新的基础随机分析发现。

**来源核验。**

- **[S1]** F. Lombard, *An elementary derivation of the hitting time distribution of Brownian motion with drift*, South African Statistical Journal 39(2), 163–170 (2005), DOI [10.37920/sasj.2005.39.2.4](https://doi.org/10.37920/sasj.2005.39.2.4)。[期刊原页](https://www.journals.ac.za/sasj/article/view/9078)，[期刊原 PDF](https://www.journals.ac.za/sasj/article/download/9078/5629/38117)。核读公式(1)、§2与§4的提取文本；另视觉核对印刷页164的公式(1)、页169的(15)/(16)。用于核首次到达变换和可能永不到达的分支；本稿另给直接有界停止证明。
- **[S2]** James W. Pitman，scribe Donghui Yan，*The Strong Markov Property*, Stat205B Lecture 16, Berkeley (2003)。[作者课程原 PDF](https://www.stat.berkeley.edu/users/pitman/s205s03/lecture16.pdf)。完整核读3页，尤其 Theorem16.1 及其停止时逼近证明。用于有限停止时之后增量独立及滤过合同；本稿明确保留 \(\tau=\infty\) 的分支。

没有重印外部论文全文。来源抓取为只读网页/PDF阅读；数学推导、源码工具执行和模型运行不能混计。本稿0随机模拟、0数值评价、0数组/模型/solver、0资格或实验、0现有 HCSN 源修改、0 commit/ref。新建的仅是本文和来源/状态元数据。
