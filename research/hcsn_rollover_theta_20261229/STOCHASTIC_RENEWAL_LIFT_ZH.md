# 连续 renewal 方程的二态随机重复发放解释

本稿把现有原极性／相反极性模型的线性均值量解释为一个真实点过程的期望，不修改原模型。结论是：**对固定外生输入，现有 \(a,b,n\) 方程精确等于 \(E[R],E[B],E[N]\)，不需要用大样本近似来定义这些期望。** 这不是任意非线性效用、有限随机反馈网络或采样事件梯度的闭合结论。

## 1. 概率空间、发放与恢复

以现有模型的神经时间为 \(t\)。设 \(c(t),p(t),h(t)\in[0,1]\) 是确定的可测外生函数，\(\rho=1/2\)。令 \(R_t=1\) 表示 ready，\(R_t=0\) 表示 inactive；每次 ready→inactive 计一个 spike，inactive→ready 以率 \(\rho\) 恢复。

初始化为 \(R_0\sim\operatorname{Bernoulli}(a_0)\)、\(N_0=0\)、\(0\le B_0\le1\)、\(E[B_0]=b_0\)。\(B_0\) 与 \(R_0\) 可以相关，但初态对 \((R_0,B_0)\) 与下述整对未来驱动噪声 \((\Pi,Q)\) 独立。

取强度为 \(dt\,du\) 的 Poisson 随机测度 \(\Pi(dt,du)\)，其中 \(0<u\le1\)，以及独立的率 \(\rho\) Poisson 过程 \(Q_t\)。按时间顺序处理提案，定义

\[
dN_t=\int_{(0,1]}R_{t-}\mathbf1_{\{u\le h(t)\}}\Pi(dt,du),
\qquad dR_t=(1-R_{t-})dQ_t-dN_t.
\]

因此发放的条件强度恰好为 \(h(t)R_{t-}\)，恢复的条件强度为 \(\rho(1-R_{t-})\)。每个候选时刻的更新唯一，两类候选几乎必然不同时发生。

令 \(P_t=\Pi((0,t]\times(0,1])\)，则逐路径

\[
N_t\le P_t,\qquad
\#\{R\text{ 在 }[0,t]\text{ 的跳跃}\}\le P_t+Q_t.
\]

有限时间内右侧几乎必然有限，故过程非爆炸。这里得到的是 **Poisson 提案计数的路径界**，不是 \(N_t\le t\)。例如 \(h=1,a_0=1,t=0.2\) 时

\[
\Pr(N_t>t)=\Pr(N_t\ge1)=1-e^{-0.2}\approx0.181269>0.
\]

正确的均值界为 \(E[N_t]\le E[P_t]=t\)。Poisson 支配还保证任意固定有限时间的计数矩存在。若改用外生时钟 \(\theta(t)\)，这些率和提案计数必须一起按神经时间变换，不能把神经时长直接当成物理时长。

## 2. 连续随机读出与精确均值闭合

定义两种已存在的极性输入

\[
d_{\rm orig}(t)=\frac3{16}c(t)+\frac9{16}p(t),\qquad
d_{\rm opp}(t)=\frac3{16}(1-c(t))+\frac9{16}p(t).
\]

任选其一，令 \(\kappa=3/4\)、\(\beta=1/4\)，并定义连续随机过程

\[
\dot B_t=\kappa[d(t)+\beta h(t)R_t-B_t].
\]

逐路径显式解为

\[
B_t=e^{-\kappa t}B_0+
\kappa\int_0^t e^{-\kappa(t-s)}[d(s)+\beta h(s)R_s]ds.
\]

因为 \(0\le d\le3/4\)、\(0\le\beta hR\le1/4\)，括号内始终属于 \([0,1]\)，故每条路径的 \(B_t\) 始终属于 \([0,1]\)。它是绝对连续过程；R 跳跃时 B 不跳跃，改变的是 B 的驱动力。上述积分也给出可测输入下的唯一解。

对补偿后的 Poisson 积分取期望，利用有界性和 Fubini，得到几乎处处成立的方程

\[
\boxed{
\begin{aligned}
\dot a&=\rho(1-a)-ha,\\
\dot b&=\kappa[d+\beta ha-b],\\
\dot n&=ha,
\end{aligned}
\qquad a=E[R],\quad b=E[B],\quad n=E[N].}
\]

这正是两个已存在 `frozen_step` 的连续方程及其事件计数含义。对任意外生可测 h，

\[
a(t)=e^{-\int_0^t(\rho+h(u))du}a_0+
\rho\int_0^t e^{-\int_s^t(\rho+h(u))du}ds,
\qquad n(t)=\int_0^t h(s)a(s)ds.
\]

对分段常输入，原精确 frozen map 的逐段复合也就是这些随机过程的均值传播。证明没有假设 B 与 R 相互独立；闭合来自漂移对二者的仿射结构以及外生 h。

这个随机模型的 reset 是发放后进入 inactive，再随机恢复 ready。\(h\) 是独立神经时间中的 rate，虽可由 HX 的有界特征赋值，**它不是移动金融阈值的首次穿越过程**；\(B\) 也是连续读出，不是已经证明成立的金融自由边界。

## 3. 恒定 h 的计数 PGF 与零事件概率

定义按状态分组的概率生成函数

\[
g(z,t)=
\begin{bmatrix}E[z^{N_t}\mathbf1_{\{R_t=1\}}]\\
E[z^{N_t}\mathbf1_{\{R_t=0\}}]\end{bmatrix},\qquad
v_0=\begin{bmatrix}a_0\\1-a_0\end{bmatrix}.
\]

发放转移乘 z，恢复转移不乘，得到列向量约定下的 tilted generator

\[
A(z)=\begin{bmatrix}-h&\rho\\zh&-\rho\end{bmatrix},
\qquad g(z,T)=e^{TA(z)}v_0,
\qquad\boxed{G(z,T)=\mathbf1^Te^{TA(z)}v_0.}
\]

Poisson 支配使有限时间 PGF 和各阶矩存在。令 \(s=h+\rho\)、\(D=\sqrt{(h-\rho)^2+4zh\rho}\)。由二阶矩阵的特征方程，

\[
G(z,T)=e^{-sT/2}
\left[\cosh(DT/2)+
\frac{s+2h(z-1)a_0}{D}\sinh(DT/2)\right].
\]

当 D=0 时，\(\sinh(DT/2)/D\) 取极限 T/2。数值实现不直接计算可能溢出的 cosh：资格脚本在 \(z\in[0,1]\) 使用两个非正指数的组合，小 DT 时使用 expm1 的连续极限，并与矩阵指数独立比较。

零事件概率也可从首次等待时间直接得到。初始 ready 时，只需发放等待时间超过 T；初始 inactive 时，先恢复再等待发放，故

\[
\Pr(N_T=0)=a_0e^{-hT}+(1-a_0)
\left[e^{-\rho T}+\int_0^T\rho e^{-\rho u}e^{-h(T-u)}du\right].
\]

当 \(h\ne\rho\) 时，它等于

\[
a_0e^{-hT}+(1-a_0)
\frac{h e^{-\rho T}-\rho e^{-hT}}{h-\rho};
\]

当 \(h=\rho\) 时，它为 \(e^{-hT}[1+(1-a_0)hT]\)。这也是 \(G(0,T)\)。分段常输入使用按时间顺序的矩阵指数乘积；不能在一般时变 h 下直接把平均 h 代入恒定率公式。

## 4. 阶乘矩、长期发放率与 Fano 因子

令 \(L=A(1)\)、\(J=\partial_zA=\begin{bmatrix}0&0\\h&0\end{bmatrix}\)。以 \(m_k=\partial_z^kg|_{z=1}\)、\(k=0,1,2\) 排列，得到一个精确的 6×6 系统：

\[
\frac d{dt}\begin{bmatrix}m_0\\m_1\\m_2\end{bmatrix}
=\begin{bmatrix}L&0&0\\J&L&0\\0&2J&L\end{bmatrix}
\begin{bmatrix}m_0\\m_1\\m_2\end{bmatrix},
\qquad(m_0,m_1,m_2)(0)=(v_0,0,0).
\]

其中 \(E[N]=\mathbf1^Tm_1\)，\(E[N(N-1)]=\mathbf1^Tm_2\)，
\(\operatorname{Var}N=\mathbf1^Tm_2+E[N]-E[N]^2\)。这是保留状态与计数关联的矩系统，不能用计数均值的平方替代二阶矩。

设 \(a_*=\rho/s\)、\(j_*=h\rho/s\)。直接积分补偿强度得

\[
E[N_T]=j_*T+\frac{h(a_0-a_*)}{s}(1-e^{-sT}).
\]

若初始状态平稳，即 \(a_0=a_*\)，有限时间方差为

\[
\operatorname{Var}N_T=j_*T-\frac{2j_*^2T}{s}
+\frac{2j_*^2}{s^2}(1-e^{-sT}).
\]

一种独立推导是：在一个 spike 之后 R=0，间隔 u 后的条件发放强度为 \(j_*(1-e^{-su})\)。平稳率为 \(j_*\)，于是二阶阶乘矩是
\(2\int_0^T(T-u)j_*^2(1-e^{-su})du\)，展开即得上式。

对 \(h>0,\rho>0\)，每次 spike 后的下一次间隔为两个独立等待时间之和

\[
S\overset d=\operatorname{Exp}(\rho)+\operatorname{Exp}(h),
\quad E[S]=\rho^{-1}+h^{-1},
\quad\operatorname{Var}S=\rho^{-2}+h^{-2}.
\]

这些间隔独立同分布；初始状态只改变首次延迟。等待时间之和的大数律给出 \(N_T/T\to1/E[S]\) 几乎必然，前面的均值公式给出同一均值极限。对方差，可使用 PGF 的主特征值

\[
\lambda_+(z)=\frac{-s+\sqrt{(h-\rho)^2+4zh\rho}}2.
\]

在 z=1 附近谱隙为 s>0，主项系数在 z=1 为 1，故 \(\log G(e^\vartheta,T)=T\lambda_+(e^\vartheta)+O(1)\)，且邻域内前两阶余项导数也有界。对 \(\lambda_+(e^\vartheta)\) 求一、二阶导数，得到任意 \(a_0\in[0,1]\) 下

\[
\lim_{T\to\infty}\frac{E[N_T]}T=\frac{h\rho}{h+\rho},\qquad
\lim_{T\to\infty}\frac{\operatorname{Var}N_T}T
=\frac{h\rho(h^2+\rho^2)}{(h+\rho)^3},
\]

\[
\boxed{\quad\lim_{T\to\infty}
\frac{\operatorname{Var}N_T}{E[N_T]}
=\frac{h^2+\rho^2}{(h+\rho)^2}.\quad}
\]

恒定正 h 下发放可以无限重复，但有限时间不爆炸。Fano 因子在 h=ρ 时为 1/2；h=0 时 \(N_T\equiv0\)，方差／均值之比未定义，不能把 h↓0 的极限 1 当成 h=0 的取值。

## 5. 随机输入、互联与训练：闭合到哪里为止

如果输入路径本身随机，令 \(\mathcal G\) 是完整外生输入路径生成的 sigma 代数。条件均值闭合需要：**在加入 \(\mathcal G\) 和初态信息的滤过下，发放 \(\Pi\) 与恢复 \(Q\) 仍具有原补偿强度，且被积过程可预测。** 一个明确、足够的构造是 \(\Pi\) 与 \(Q\) 相互独立，并且

\[
(R_0,B_0,\text{完整外生输入路径})
\ \perp\!\!\!\perp\ (\Pi,Q).
\]

初态和输入路径之间仍允许相关。此时条件于 \(\mathcal G\)，驱动噪声的联合律不变，前述补偿积分推导成立；条件均值使用 \(a_0(\mathcal G)=E[R_0\mid\mathcal G]\)、\(b_0(\mathcal G)=E[B_0\mid\mathcal G]\)。更一般地，可直接要求上述条件补偿性质，而不要求这一个较强的联合独立构造。这里对完整路径的条件化是数学分解，不向控制策略授予未来输入的可见性。

仅分别要求初态与噪声独立、输入路径与噪声独立，不能推出这一联合条件。取单位率发放提案计数 \(P\)，令 \(T=\log2\)、\(Z=\mathbf1_{\{P_T=0\}}\)，另取独立公平bit \(U\)，设 \(h(t)=U\)、\(R_0=\mathbf1_{\{U\ne Z\}}\)、\(B_0=0\)，且 \(Q\) 独立。输入路径和初态各自都与整条驱动噪声边际独立，\(R_0\) 为公平Bernoulli；但 \((U,R_0)\) 一起揭示未来事件 \(Z\)。给定 \(U=1\)，对 \(0<t\le T\) 有 \(\Pr(N_t\ge1\mid U=1)=1-e^{-t}\)，短时斜率为1，而把条件初均值1/2直接代入独立噪声模型会给出斜率1/2。这个非预见性不成立的构造说明，必须在包含全部初始信息的正确滤过中规定补偿强度。

即使满足上述联合外生条件，h 的过去也可能影响当前 R；因此无条件地一般仍有

\[
E[h_tR_t]\ne E[h_t]E[R_t].
\]

若有限互联网络令 \(h_i(t)\) 依赖其他随机神经元、计数或 B，精确均值方程应写成

\[
\frac d{dt}E[R_i]=\rho(1-E[R_i])-E[h_iR_i].
\]

不能直接把相关项替换成均值乘积。随机反馈下的闭合、平均场极限或状态压缩需要另行证明；有界强度下的 Poisson 支配仍成立，但它不提供均值因子分解。

本稿精确覆盖的是线性均值量。一般非线性读出或 NDU 并不满足

\[
E[\psi(B,N)]=\psi(E[B],E[N]).
\]

例如 \(E[R^2]=a\)，通常不等于 \(a^2\)；\(E[N^2]=(E[N])^2+\operatorname{Var}N\)。仅保留均值不能得到这些非线性目标。计数 PGF 和阶乘矩可提供更丰富的可微统计输出，但它们也没有自动给出任意 \((B,N)\) 联合效用，任务与所需联合统计必须另定义。

原 ODE 的参数导数是**均值统计量的导数**。在固定 Poisson 提案和标记的耦合下，采样计数 N 随 h 通常是分段常数，几乎处处的路径导数可能为 0，而 \(\partial_hE[N]\) 非零。故均值 ODE 的普通微分不能直接当成采样损失的路径梯度；若训练的是采样事件或非线性随机效用，需要与该目标匹配的概率梯度处理。

由此能回答“连续传播是否仍有反复脉冲意义”：现有连续输出有明确的重复发放点过程对应，统计平均并没有把重复发放变成单次 Bernoulli 事件。但这不把所有随机网络的训练问题自动化为同一低维均值方程。

## 6. 小规模独立数值核对与来源绑定

新增 [qualify.py](../../tools/hcsn/stochastic_renewal_20261229/qualify.py) 为 **154 行**，没有 Monte Carlo、拟合、候选搜索或训练。它以 6×6 阶乘矩矩阵比较补偿强度积分，以独立等待时间积分比较零事件概率，以标量闭式比较 2×2 PGF 矩阵，并调用两个已绑定 `frozen_step` 比较 B／R／N 的均值。

从仓库根运行时提供一个尚不存在的输出文件；脚本拒绝覆盖已有记录，例如：

```bash
python tools/hcsn/stochastic_renewal_20261229/qualify.py /tmp/stochastic-renewal-fresh.json
```

一次实际 CPU 执行通过 **1195/1195 项比较**，来自 90 组常输入配置、4 组平稳长时间矩配置和 4 段外生输入。90 组常输入使用 h=`0,.1,.25,.5,1`、a0=`0,.4,1`、T=`0,1e-8,.2,2,20,200`；平稳矩的 T=1000 是神经时间，不是执行墙钟。核验主体计时约 0.343 秒。结果保存在 [RESULTS.local.v1.json](../../tools/hcsn/stochastic_renewal_20261229/RESULTS.local.v1.json)，失败列表为空。

| 比较 | 最大绝对差 |
|---|---:|
| 常输入计数均值：6×6 矩阵与强度积分 | \(3.41061\times10^{-13}\) |
| 零事件概率：矩阵与等待时间积分 | \(2.22045\times10^{-16}\) |
| PGF：缩放闭式与 2×2 矩阵 | \(1.02141\times10^{-14}\) |
| 原／相反极性 B 均值与积分 | \(1.16573\times10^{-15}\) |
| 平稳方差：6×6 矩阵与独立公式 | \(1.81001\times10^{-9}\) |
| 分段输入计数：矩阵与原模型累计值 | \(1.73472\times10^{-18}\) |

这些是 F64 矩阵／积分核对，属于非区间算术验证，不以有限采样替代前述证明。平稳 h=ρ=0.5、T=1000 的有限时间 Fano 约为 0.5005；极限才是 0.5。

核验器先后检查原模型源码 SHA256 不变；既有模型与旧实验结果未覆盖：

| 文件 | SHA256 |
|---|---|
| `tools/hcsn/hx_renewal_20261229/model.py` | `8401fcc3379d07ad098cc1c9d8ee3964285e0df01e9546024c9b262287c7ce49` |
| `tools/hcsn/hx_opposed_20261229/model.py` | `85124fc421ab388e5e14336a5a4be2d81eeb9759904915334debd692b40c8a99` |
| 新 `stochastic_renewal_20261229/qualify.py` | `2040854e9cd75e3c93810a7403f99c580abf446cc80d8919e5acade6981b6beb` |
| 新 `stochastic_renewal_20261229/RESULTS.local.v1.json` | `f9556131191b8ac0fda2595bd4113107ff98935c18ee5e926669bc2a85304845` |

原模型自身继续绑定 HX kernel Git blob `509a4811d9f6ac9b96ef8933e82bd8ad6045f040`。本稿与核验器提供新的概率解释及统计接口，没有把采样事件接入生产 owner，也没有将有限随机互联或非线性 NDU 标为已闭合。
