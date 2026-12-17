# 全局多模态 NDU 控制：充分状态、嵌套梯度与局部投资组合近似

日期：2026-12-16。范围：研究与工程接口补遗，附有限模型的精确有理数验证。

## 0. 主要结果与验证范围

“多模态 encoder 形成初值，受控 forward process 生成联合输出，再动态优化全局 NDU”在数学上可以定义成一个有限预算的随机控制问题。关键对象是完整联合状态、已经声明的递归效用和可行控制；四种输出只是受控过程的不同读出，不会自动成为满足 Merton 假设的四项金融资产。

仓库已经有条件矩完整导数、单调 CE 递归、fixed-gap reset law、预算/停止控制和多轮神经实验。一般嵌套 Monte Carlo 的偏差、收敛和分层采样问题属于已有研究，参见 [Rainforth et al., ICML 2018](https://proceedings.mlr.press/v80/rainforth18a.html)；distinct-index 无偏构造属于经典 U-statistics，参见 [Hoeffding, 1948](https://doi.org/10.1214/aoms/1177730196)。本轮工作把这些工具接到本仓 Hepta/NDU 的联合 law 与训练接口，并增加可复现验证：

1. encoder 的控制充分性与信息丢失的明确反例；
2. fixed-gap law score 如何进入整个递归目标的梯度；
3. 内层估值、外层非线性和样本复用造成的梯度偏差，交叉拟合的确切能力边界；
4. 有限阶多项式的精确去偏例，以及一般嵌套目标可实现的一致估计与误差递推；
5. 共享多头重复计入同一个 law score、单纯形错误归一化和局部 QP 大步失败的可复现反例。

附带脚本 **verify_finite_witnesses.py** 已真实执行：Python 3.12.16，8 组全部通过，首次耗时 0.009616130992071703 秒。计算使用 Python Fraction 精确有理数，没有随机抽样、训练更新或模态数据。**finite_witnesses.json** 是这次实际执行的结果，不是预测结果。

源码 SHA256：29446a9dd793668f246876e2498794a67c54bfcccc16f026dfc927b7c9713713。首次结果 SHA256：ce368f505813b8679bda27e4c5a5f06207d46b2826e52c4733a69495da5f89d8。

## 1. 模型训练与请求控制

用 \(\theta\) 表示训练期参数：encoder、Hepta core、输出 decoder 和可能的策略参数。用 \(a_k\) 表示推理时动作：选择输出模态、分配计算、继续多少步、选择一个可行 neuron control、精化已有输出或停止。优化模型参数和优化单次请求的动作序列是不同问题：

\[
J(\theta,\pi)=
\mathbb E_{x\sim\mathcal D}
[V_0^{\theta,\pi}(S_0^\theta(x))],
\qquad
V_k^{\theta,*}(s)=
\sup_{\pi\in\mathcal A_k(s)}V_k^{\theta,\pi}(s).
\]

外层学习使 conditional dynamics、表示、decoder 和策略更好；内层在固定权重与当前请求下选择可行动作。把未来模型权重更新视为本次推理的免费动作，会改变成本和控制问题。

初始输入 \(x\) 可以包含文字、声音、图片、视频。一个可用状态应至少能表达

\[
S_k=(k,z_k,u_k,Y_k,\mathcal C_k,m_k,b_k,\rho_k).
\]

这里 \(z_k,u_k\) 是共享 latent / neuron 状态，\(Y_k\) 是当前四模态输出或其生成状态，\(\mathcal C_k\) 包含 prefix、decoder cache 和未完成任务，\(m_k\) 是请求及完成模态 mask，\(b_k\) 是剩余资源，\(\rho_k\) 表示当前确有必要的条件信念或不确定性。实现不必把每个量都放进一个稠密张量，但状态必须保留其控制意义。

输出质量、跨模态一致性、时间与计算费用应在一个固定的 cardinal utility 标度上比较。例如

\[
G(Y;x,m)
=\sum_j w_j q_j(Y_j;x,m)
-\sum_{i<j}\lambda_{ij}c_{ij}(Y_i,Y_j;x,m)
-\lambda_{\mathrm{miss}}\,\operatorname{missing}(Y,m).
\]

这只是可注册的目标模板，\(q,c,w,\lambda\) 需要任务定义与标定。不能允许优化器仅通过改写效用尺度、风险厌恶或成本价格“提高自己的 NDU”。学习偏好需要独立的外部偏好识别目标。

对路径预算，应更新 \(b_{k+1}=b_k-\kappa(S_k,a_k,\xi_k)\)。动作必须按路径可行，或由 runtime 配额/抢占保证上界；只有期望成本可行不能保证一次请求不超支。完整输出可停止；若预算不足以完成合同，还需明示失败终止的效用，不能用免费、虚构的完整输出保持可行性。预算、STOP/abort 和随机化的已有结果继续适用。

## 2. Encoder 的控制充分性

### 控制充分性的条件

令 \(E(h)\) 把可观测历史 \(h\) 映射到控制状态。若两段历史映射为同一状态，以下对象必须相同：

- 可行动作和资源约束；
- 条件即时效用、费用以及终端评价；
- 每个可行动作之后的下一编码状态条件分布。

在这些条件下，可以在编码状态上闭合 Bellman 递归。缺少这些条件时，encoder 只是一个近似信息压缩；它产生的最优策略未必等于原问题最优策略。部分可观测任务一般需要可更新的充分统计量或 belief state，不能仅用一份不再更新的初始向量宣称充分。

### 精确别名反例

输入 \(x\in\{0,1\}\) 等概率，动作 \(a\in\{0,1\}\)，终端效用 \(1_{\{a=x\}}\)。完整输入的最优动作分别是 0、1，最优值为 1。若 encoder 把两种输入都映成 0，则任意仅看该状态的随机策略、令 \(p=P(a=1)\)，都有

\[
V=\tfrac12[(1-p)+p]=\tfrac12.
\]

因此最优值丢失 \(1/2\)，且后续只依赖这个 latent 和独立新噪声的生成过程无法恢复被抹掉的输入位。脚本枚举了 11 个策略概率作为具体 witness；对所有 \(p\in[0,1]\) 的结论来自上面的解析恒等式。

若只能验证近似充分性，可以显式保留误差项。对明确的期望型算子 `E[Psi(V(S'))]`，假设同一可行动作集合下，确定的 aggregator 差至多 \(\epsilon_\Psi\)，下一状态核的 Wasserstein 距离至多 \(\epsilon_P\)，后续值为 \(L\)-Lipschitz，且 \(\Psi\) 对 continuation 的 Lipschitz 常数为 \(q\)，则相应一步误差至多

\[
\epsilon_\Psi+qL\epsilon_P.
\]

这是给定耦合和正则条件下的误差项，不是一般 encoder 自动拥有的保证。预算状态或动作可行性被混淆时，这个值误差公式不能修复非法动作。

上述 `q*L*epsilon_P` 不能仅由 CE 的 sup 范数非扩张性推出。CE 对分布扰动的敏感性另含风险/奖励幅宽因子；例如 `[0,1]`、eta=ln4、P=delta_1、Q=.75*delta_1+.25*delta_0，W1=.25，而 CE 差为 `log(7/4)/log4 > .25`。近似状态压缩和模型核误差需要为所选风险算子单独建立 law 误差界；[完整修正与部署定理](CE_KERNEL_STATE_ABSTRACTION_ZH.md) 给出 TV/W1 模量、可实施动作映射和有限时域 regret。

## 3. 离散 NDU 目标与一致性

连续 NDU 的对象是条件递归效用与受控状态，例如

\[
V_t=\mathbb E_t\!\left[
G(S_T)+\int_t^T g_\theta(s,S_s,a_s,V_s)\,ds
\right].
\]

原始 RU、显式/隐式 BSDE 离散和条件 CE profile 可以有不同的有限步算子。NDU 当前 ECTA 源码的 eq:bellman_discrete 给出下面一种显式离散：

\[
(\mathcal T_k^a v)(s)
=\mathbb E_{K_\theta(\cdot|s,a)}
[\Psi_{k,\theta}(s,a,v(S'))],
\quad
\Psi_{k,\theta}(s,a,y)=y+\Delta_k g_\theta(s,a,y).
\tag{1}
\]

本文以下主要选定 (1)，并不宣称它是唯一 canonical NDU。另一种显式形式可以是

\[
\widetilde{\mathcal T}_k^a v(s)
=\Psi_{k,\theta}(s,a,\mathbb E[v(S')]).
\tag{2}
\]

以及仓内已经注册的

\[
\mathcal C_k^a v(s)
=c_k^a+d_k^a\,\mathrm{CE}_{\eta_k^a}[v(S')].
\tag{3}
\]

它们应分别绑定目标与协议；不能在同一个已冻结有限步目标中随意互换。若 \(g_{yy}\) 有界，

\[
|\mathcal T_k^a v-\widetilde{\mathcal T}_k^a v|
\le \tfrac{\Delta_k}{2}\|g_{yy}\|_\infty
\operatorname{Var}(v(S')|s,a).
\]

当条件方差为 \(O(\Delta_k)\) 时，这是 \(O(\Delta_k^2)\) 的局部差；在另有稳定性、一致性和边界条件时，两种离散可能收敛到同一个连续模型。reset 边界、离散跳跃或退化预算坐标不自动满足原 smooth uniformly elliptic theorem 的假设。

对于 (1)，标量 continuation 的充分单调条件是

\[
0\le\partial_y\Psi=1+\Delta_k g_y\le q_k.
\]

对 (3)，固定条件核与偏好时的单调性和 sup 范数稳定性已经在 MONOTONE_NDU_RECURSION_ZH.md 证明；这里不重证。一般依赖 \(Z,\Sigma\) 的 driver 还要使用 GENERAL_NDU_SENSITIVITY_ZH.md 中完整条件矩导数，不能仅靠上述标量条件宣布整个 FBSDE 离散单调。

脚本提供一个有限步排序反例。取 \(\Psi(y)=y/2+y^2/5\)，其导数在 \([0,1]\) 上为 \([0.5,0.9]\)。动作 A 的下一值是均值 \(1/4\) 的 Bernoulli，B 是常数 \(7/25\)：

| 算法所算的对象 | A | B | 最优动作 |
| --- | ---: | ---: | --- |
| \(E[\Psi(Y)]\) | 0.175 | 0.15568 | A |
| \(\Psi(E[Y])\) | 0.1375 | 0.15568 | B |

这证明有限步目标不相同，不是否定其中一种作为合法递归效用的可能性。

## 4. 联合 reset law 的递归梯度

### 固定历史坐标，避免重复或遗漏 pathwise 项

令 \(h_k=(x,a_0,\xi_0,\ldots,a_{k-1},\xi_{k-1})\) 是固定支持的可观测前缀。实际状态 \(s_\theta(h_k)\) 可以依赖 encoder 和 neuron 参数。对 frozen reset transition，用 \(\xi_k=(N_k,U_k)\)，\(U_k=b_k^{\rm neuron}-V_k>0\)，保持样本坐标 \(N,U\) 固定；重构 \(V=b^{\rm neuron}-U\)，因此 \(dV/db^{\rm neuron}=1\)。

此处 neuron barrier 与资源 budget 是不同变量，代码命名应避免都叫 b。每一冻结时间段要求初始 voltage 低于该段 barrier。改变 barrier 后如果旧 voltage 已越过新阈值，需另行定义即时 reset；不能把不满足域条件的输入悄悄截断后继续使用该 law。

令联合条件抽样密度为

\[
p_\theta(a,\xi|h)=\pi_\theta(a|h)\,q_\theta(\xi|h,a),
\quad
S_k=\partial_\theta\log p_\theta(A_k,\Xi_k|h_k).
\]

这里所有 \(\theta\) 导数均固定历史坐标，而实际状态计算图中的显式依赖保留。定义

\[
Y_k^\theta(h)=E_\theta[
\Psi_{k,\theta}(h,A_k,Y_{k+1}^\theta(h,A_k,\Xi_k))|h].
\]

若支持在局部参数区域固定、允许交换微分和积分、各项可积，且策略/约束没有跨越未处理的离散切换边界，则

\[
\boxed{
D_k=E_\theta[
\partial_\theta\Psi_k+\Psi_{k,y}D_{k+1}
+\Psi_k S_k\mid h_k],
\qquad D_K=\partial_\theta G_\theta.
}
\tag{4}
\]

\(\partial_\theta\Psi_k\) 保持 continuation 数值固定，但包含状态、即时费用、时间步和 driver 的明确参数依赖。若改用“固定 Markov 状态”的偏导约定，下一值导数须写为

\[
D_{k+1}(F_\theta(s,a,\xi))
+\nabla_sY_{k+1}(F_\theta(s,a,\xi))\,\partial_\theta F_\theta.
\]

两种坐标记账方式等价；不能把第二项在两种写法各加一次，也不能都丢掉。随机动作可用固定支持的 score，也可在适用时用明确的 reparameterization，但不能无依据地两条路径重复计数。argmax token decoding 等非光滑步骤需要自己的离散概率模型或另行声明的 estimator。

对于 (2)，固定当前动作，\(m=E[Y_{k+1}]\) 时的对应导数为

\[
D_k=\Psi_\theta(m)+\Psi_y(m)
E[D_{k+1}+Y_{k+1}S_k].
\]

这与 (4) 有不同的非线性位置，必须按实际选定目标实现。

### 整条轨迹的 score/pathwise 表达

令 \(W_0=1\)，\(W_{k+1}=W_k\Psi_{k,y}\)。递推展开 (4) 得

\[
D_0=
E\left[
W_K\partial_\theta G_\theta+
\sum_{k=0}^{K-1}W_k
(\Psi_{k,\theta}+\Psi_k S_k)
\right].
\tag{5}
\]

在满足条件均值零的 score 下，可从 \(\Psi_k\) 的 score 系数中减去当前信息可测的 baseline。式 (5) 使用真实条件 continuation 值；它没有假设把一条采样路径的终点当成该条件值就仍然无偏。

实现有两条清楚的路线：

- 显式展开有限递归图，用 law VJP 传播每个 child 的完整 \(D_{k+1}\)。
- 冻结条件 value critic，在完整轨迹上使用 (5) 的 score/pathwise surrogate；权重和 score 乘子 stop-gradient，显式 payoff/state 路径仍求导，未来梯度由轨迹后续项负责。

第二条路线无需把 critic 的普通参数梯度当作真实 continuation sensitivity；但 critic 值误差仍会污染 \(\Psi_y\) 和 score 权重。只保留当前一步、冻结后续 critic、又遗漏轨迹后续项的 semi-gradient，没有自动获得 (4) 或 (5) 的保证。

STOP 可以写成保存终端 payoff 的 absorbing state，后续无费用、无随机 score、identity backup；这样 (4)–(5) 仍适用。对最优值取 max 的导数，唯一且局部不变的最优动作可用 envelope；动作并列时一般只有方向导数/次梯度。本文梯度定理不跨越策略 argmax、rank 或可行 mask 的切换点。

## 5. 共享 latent 的多头联合 score

正确计算图可以是

\[
x\to E_\theta(x)\to (N,U,V=b^{\rm neuron}-U)
\to (Y_{\rm text},Y_{\rm audio},Y_{\rm image},Y_{\rm video})
\to R_{\rm joint}.
\]

四个 head 共享同一个 stochastic core 时，\(R_{\rm joint}\) 的 law-gradient 使用这个 core 的联合 log density 一次。条件独立的不同 core 因子可以把 log density 相加；相关噪声需要真实联合核。按输出 head 数量重复一个共同 latent 的 score 是错误的。

精确反例：\(X\sim{\rm Bernoulli}(\theta)\)，四个输出全等于 X，取同一全局目标

\[
R=(Y_1+Y_2+Y_3+Y_4)/4=X.
\]

真实 \(E[R]=\theta\)，梯度为 1。正确 \(E[RS]=1\)；若对这个同一 R 把共同 score 重复四次，则 \(E[R(4S)]=4\)。这不是四项独立奖励本来应相加的情形。脚本还枚举了四个真正独立 Bernoulli 的 16 个联合结果：同一平均奖励配正确 \(\sum_jS_j\)，梯度仍为 1。

## 6. 嵌套 NDU 梯度的偏差与去偏

### 偏差分解

设真实 child value 为 y、真实导数为 g，\(\widehat y,\widehat g\) 是估计，且 \(E\widehat g=g\)。直接反传一个外层 \(\Psi\) 产生 \(\Psi'(\widehat y)\widehat g\)。其偏差可分成

\[
E[\Psi'(\widehat y)\widehat g]-\Psi'(y)g
=
\operatorname{Cov}(\Psi'(\widehat y),\widehat g)
+\{E[\Psi'(\widehat y)]-\Psi'(y)\}g.
\tag{6}
\]

独立交叉拟合消除第一项；一般不消除第二项。这里独立是指在给定当前状态、冻结参数和 critic 数据后，value 与 gradient 使用独立抽样。复用同一批内层噪声，或共享一个有随机误差的训练目标，不自动满足这个条件。

同时，即使 \(E\widehat y=y\)，若 \(|\Psi''|\le L_2\)，仍可能有

\[
|E[\Psi(\widehat y)]-\Psi(y)|
\le \tfrac12L_2\,\operatorname{Var}(\widehat y).
\]

增加最外层样本数只能更准确地估计一个有内层偏差的量；不能把固定内层样本数的偏差平均掉。

### 可精确枚举的两层例子

终端 \(X_i\overset{\rm iid}{\sim}{\rm Bernoulli}(\theta)\)，\(0<\theta<1\)。内层条件值 \(y=EX=\theta\)，用 \(m\) 个样本的 \(\bar X\) 估计。固定样本坐标下，\(S(X)=(X-\theta)/[\theta(1-\theta)]\)。零 baseline 的正确内层 law-gradient estimator 为

\[
\widehat g=m^{-1}\sum_i X_iS(X_i)=\bar X/\theta,
\qquad E\widehat g=1.
\]

外层确定性递归令 \(V_0=\Psi(y)\)。这可嵌入 (1)：内层为 identity expectation，外层为确定转移后的 \(\Psi\)。

取 \(\theta=1/4\)、\(m=4\)：

| 外层函数 | 真实值 | plug-in 值的期望 | 真实梯度 | 同批嵌套梯度期望 | 独立 cross-fit 梯度期望 |
| --- | ---: | ---: | ---: | ---: | ---: |
| \(y/2+y^2/5\) | 0.1375 | 0.146875 | 0.6 | 0.675 | 0.6 |
| \(2y/5+y^3/10\) | 0.1015625 | 0.1056640625 | 0.41875 | 0.46796875 | 0.4328125 |

两种外层都在 \([0,1]\) 单调且 contractive。偏差不需要非单调算子或不稳定控制才能发生。

更一般地，对 \(\Psi(y)=ay+by^2\)，

\[
E[\Psi'(\bar X)\widehat g]-\Psi'(\theta)
=2b(1-\theta)/m.
\]

独立 cross-fit 在这个特例正好无偏，因为 \(\Psi'\) 是仿射函数。对 \(\Psi(y)=ay+by^3\)，独立 cross-fit 仍有

\[
3b\theta(1-\theta)/m
\]

的偏差；同批偏差为

\[
3b\left[3\theta(1-\theta)/m
+(1-\theta)(1-2\theta)/m^2\right].
\]

这些 law-gradient surrogate 也不应被描述为“有限样本 plug-in 数值的普通导数”。例如二次例中，\(\partial_\theta E[\Psi(\bar X)]\) 的偏差为 \(b(1-2\theta)/m\)，又与上面的同批 surrogate 偏差不同。必须写明在估计哪个 population target。

### 可以精确去偏的有限阶特例

令 \(K=\sum_iX_i\)，\((K)_d\) 为下降阶乘，\(m\ge d\)。独立不同样本下

\[
U_d=(K)_d/(m)_d,\qquad EU_d=\theta^d.
\]

因此对 \(\Psi(y)=ay+by^d\)，下面两项分别是无偏 value 与 law-gradient estimator：

\[
\widehat V_U=a\bar X+bU_d,\qquad
\widehat D_U=a\bar X/\theta+dbU_d/\theta.
\tag{7}
\]

梯度式来自不同索引 kernel 的 score（可对无关样本积分作 Rao–Blackwell 化），不是固定 K 时对 \(\widehat V_U\) 进行普通导数。脚本对二次、三次以及多个 \(m\) 精确验证 (7)。这不自动扩展到任意 learned \(\tanh\) driver、log partition 或复杂 stopping；一般非多项式必须继续控制近似/截断偏差及方差。


### 一般 IID pair 的实现与 conditional branch 接法

令 \((Y_i,G_i)\) 在当前 child 状态和固定参数下是 IID pairs，且

\[
E[Y_i]=\mu,\qquad E[G_i]=g=\partial_\theta\mu.
\]

\(G_i\) 可以是向量；同一个 pair 内 \(Y_i,G_i\) 可相关，跨不同索引必须条件独立。定义 elementary symmetric sums

\[
E_k=\sum_{|I|=k}\prod_{i\in I}Y_i,\qquad
D_k=\sum_{|I|=k}\sum_{j\in I}
G_j\prod_{i\in I\setminus\{j\}}Y_i.
\]

每个乘积中，被 \(G_j\) 替换的索引不再出现 \(Y_j\)，故

\[
U_k=E_k/{M\choose k},\quad
\Gamma_k=D_k/{M\choose k},\qquad
EU_k=\mu^k,\quad E\Gamma_k=k\mu^{k-1}g.
\tag{7a}
\]

处理第 \(n\) 对时按 \(k\) 降序更新
\(E_k\leftarrow E_k+Y_nE_{k-1}\)，
\(D_k\leftarrow D_k+G_nE_{k-1}+Y_nD_{k-1}\)，
可以在 \(O(MdP)\) 时间、\(O(dP)\) 内存中获得到 degree d、参数维度 P 的 moments / gradients。应使用旧的低阶项，降序不可改为升序。为了避免巨大二项式系数的中间溢出，可等价地在线归一：

\[
U_k^{(n)}=(1-k/n)U_k^{(n-1)}
+(k/n)Y_nU_{k-1}^{(n-1)},
\]

\[
\Gamma_k^{(n)}=(1-k/n)\Gamma_k^{(n-1)}
+(k/n)\{G_nU_{k-1}^{(n-1)}+Y_n\Gamma_{k-1}^{(n-1)}\}.
\tag{7b}
\]

初值 \(U_0=1,\Gamma_0=0\)，其余为零。对应新工程 kernel 的位置为 [polynomial_moments](polynomial_moments/README.md)；执行证据单独记录，不并入本目录已有的八组有限 witness。

对固定系数多项式 \(\psi(y)=\sum_{k=0}^d c_k y^k\)，
\(\widehat v=\sum c_kU_k\)，
\(\widehat d=\sum c_k\Gamma_k\) 分别无偏估计
\(\psi(\mu)\)、\(\psi'(\mu)g\)。
如果系数也依赖参数，必须另加
\(\sum_k(\partial_\theta c_k)U_k\)；
固定系数 API 不会替调用者补出这项。

这可以用于已选目标 \(E[\Psi(V_{\rm child}(S'))]\) 的 **每个 outer branch 内部**：

1. 先按原始条件核抽样当前分支 \(S'\)，保持该分支历史坐标固定。
2. 在这个同一 child 条件下产生 IID \((Y_i,G_i)\)，使其条件均值分别是 \(V_{\rm child}(S')\) 和完整 \(D_{\rm child}(S')\)。
3. 对局部多项式 \(\Psi\) 用 (7a) 构造条件无偏的分支值 \(\widehat A\) 与直接导数 \(\widehat B\)。
4. 回到外层平均 \(\widehat A\) 和 \(\widehat B+\widehat A S_{\rm outer}\)，保留该分支的 outer law score。

由条件期望的塔性质，这恢复 (1) 与 (4) 对应的多项式目标。**不可先把不同 \(S'\) 的 child 样本混成一池再做多项式**；后者会变成 \(\Psi(E[V_{\rm child}(S')])\)，正是第 3 节已验证的另一个目标。

上述机制要求 child pair 自身条件无偏。若 \(G_i\) 已是有偏 CE ratio 或欠拟合 critic sensitivity，elementary-symmetric DP 不会自动修复它。一般非多项式 driver 的 polynomial approximation 也有单独的函数与导数误差。高 degree 会放大高阶产品的数值范围和方差；递归生成独立 child branches 有实际采样成本，不能仅按 DP 的 \(O(MdP)\) 算术量记总训练成本。任意事后 clipping / projection 都可能破坏无偏性。固定 degree 下，各自有限的一阶矩保证 (7a) 可积；有限二阶矩给有限方差，但不保证方差足够小。

## 7. 一致估计与误差预算

### 固定策略、固定支持下的误差命题

固定有限 horizon、一个可微策略和局部不变的可行集合。使用 (1) 与 (4)，假设在所讨论状态域上：

\[
|\Psi_y|\le q_k,\quad
\|\Psi_{\theta y}\|\le L_{\theta y,k},\quad
|\Psi_{yy}|\le L_{yy,k},
\]

真实 child derivative 的范数至多 \(M_{D,k}\)，且 \(E[\|S_k\|\mid h]\le M_{S,k}\)。取独立训练后冻结的 child value/derivative 近似，设一致误差为 \(e_{k+1},d_{k+1}\)。记对当前这些冻结近似作外层条件平均的误差为 \(r_k^V,r_k^D\)。则在这些一致误差界成立的事件上，

\[
e_k\le q_k e_{k+1}+r_k^V,
\]

\[
\boxed{
d_k\le q_kd_{k+1}
+C_ke_{k+1}+r_k^D,\quad
C_k=L_{\theta y,k}+L_{yy,k}M_{D,k}+q_kM_{S,k}.
}
\tag{8}
\]

证明只需比较
\(A(y,D)=\Psi_\theta(y)+\Psi_y(y)D+\Psi(y)S\)：
第二项差写成
\(\Psi_y(\widehat y)(\widehat D-D)+[\Psi_y(\widehat y)-\Psi_y(y)]D\)，再对其余两项取 Lipschitz 界并条件平均。它说明 value 误差通过额外的一项污染 gradient，而不仅是使 forward score 偏一点。

若 \(q_k\le q<1\)，\(C_k\le C\)，终端没有误差，且所有当前平均误差分别至多 \(\epsilon_V,\epsilon_D\)，则

\[
e_0\le\epsilon_V\sum_{j=0}^{K-1}q^j,
\]

\[
d_0\le
\epsilon_D\sum_{j=0}^{K-1}q^j+
C\epsilon_V\sum_{j=0}^{K-2}(j+1)q^j
\le \frac{\epsilon_D}{1-q}
+\frac{C\epsilon_V}{(1-q)^2}.
\tag{9}
\]

若 \(q=1\)，对应有限 horizon 上界为
\(K\epsilon_D+C\epsilon_V K(K-1)/2\)。
脚本只精确核验一个已指定上界递推与几何级数的代数相等，不据此证明某个 learned network 满足这些常数。

这些条件不是仅凭训练 MSE 就能验证的。特别地，函数值误差趋于零不保证普通函数导数误差趋零：\(\epsilon\sin(x/\epsilon^2)\) 的 sup 值误差至多 \(\epsilon\)，导数幅度却为 \(1/\epsilon\)。需要控制所用梯度、使用结构性 trajectory estimator，或独立验证敏感度。

### 两条可执行的一致估计路线

第一条是有限深度完整 nested Monte Carlo：每一层的条件样本数都随精度目标增加，满足条件大数律、可微交换及统一可积性，逐层 value 和 law-gradient 可一致。但朴素整树成本是各层分支数的乘积，不能把“持续很久计算”当成可扩展方法。

第二条是更实际的 backward conditional learning：

1. 固定当前 \(\theta,\pi\)、预算合同和递归 profile，分开 critic 训练、选择和验证数据。
2. 后向拟合条件 value，下一层 critic 在构造本层 targets 时冻结；验证其 conditional backup 误差。
3. 选择传播完整 derivative 目标 (4)，或使用冻结 critic 的完整轨迹公式 (5)。不能把拟合值误差和其自动微分误差当成同一件事。
4. 用新的条件噪声评估梯度，逐层增加 inner accuracy；cross-fit 只减少已经识别的相关性项。
5. 更新外层参数后，重新校准或重拟合已变化 transition / policy 下的 conditional values。若复用旧 law 数据，须有正确 off-policy 权重与方差控制。
6. 推理时冻结权重，使用同一状态、成本和 profile 做有限预算控制。

在有限 horizon 下，若每层上述近似与抽样误差确实趋于零，(8) 递推给出 consistency。固定数据量、固定 critic 容量、未知优化误差或未覆盖状态不能仅凭这个命题获得一致性。

### 单个 CE ratio 的有限样本界

对 (3) 中一段固定条件 law，固定 \(\eta>0\) 与 baseline，令
\(h=e^{-\eta(R-c_0)}\)，
\(A=hD-(h-1)S/\eta\)，
\(H=Eh\)，
\(g=EA/H\)。
若 \(R\in[L,U]\)，则 \(h\ge h_{\min}>0\)。对真正 IID 样本，

\[
\widehat g-g=\overline{(A-gh)}/\bar h,\qquad
E\|\widehat g-g\|^2
\le \frac{E\|A-gh\|^2}{n h_{\min}^2}.
\tag{10}
\]

这里用独立样本的零均值和 \(\bar h\ge h_{\min}\) 即可证明；它不宣称 ratio 无偏。进一步可用 Markov/Chebyshev 得到概率界，但其中的 population 二阶矩不能用一个样本方差代入后冒充严格有限样本保证。Hepta fixed-gap score 的可积性结论只在其已声明参数域和 payoff 条件下适用。

有界 payoff 也给出

\[
|\widehat{\mathrm{CE}}-\mathrm{CE}|
\le \frac{|\bar h-H|}{\eta h_{\min}}.
\]

风险强度和 payoff range 增大时，权重比 \(h_{\max}/h_{\min}=e^{\eta(U-L)}\) 可以使成本和方差非常大。value 算子单调、甚至 contractive，不等于 stochastic gradient 样本效率良好。当前 Torch adapter 的 \(\eta\) 是固定常数；学习 \(\eta\) 需要已有 CE 敏感度公式对应的额外实现，不能当作现接口已经支持。

## 8. Merton 类比的准确位置：局部 Hamiltonian QP

在受控连续状态模型中，某个光滑区间的 Hamiltonian 可以包含

\[
\mathcal H(s,a)
=r(s,a)+b(s,a)\cdot\nabla V
+\tfrac12\operatorname{tr}[\Sigma(s,a)\Sigma(s,a)^T D^2V]
-\kappa(s,a)\partial_{\mathrm{budget}}V
+\mathcal J^aV,
\]

以及所选 NDU/BSDE driver 的对应项。\(\mathcal J^a\) 表示已经正确建模的 jump/reset 贡献；hitting-boundary reset 不能未经证明就改写为独立 Poisson 强度。

Merton 的经典闭式权重需要财富动力学、齐次效用和特定二次风险结构等条件。多模态生成一般不满足这些条件。可采用的近似是当前状态附近的二阶模型：

\[
\max_{\delta a:\,a_0+\delta a\in\mathcal A(s)}
g^T\delta a-\tfrac12\delta a^TQ\delta a,
\quad Q=-D_a^2\mathcal H(s,a_0).
\tag{11}
\]

只有 \(Q\succeq0\) 且约束合适时，(11) 才是凹目标的 QP；不定曲率不是靠称它为 portfolio 就消失。用 \(LL^T+\epsilon I\) 替代曲率可以得到一个稳定 surrogate，但改变了局部模型，需重新验证实际目标变化。

对 \(\max_{\alpha\ge0,1^T\alpha=1} g^T\alpha-\alpha^TQ\alpha/2\)，在正权重 active set \(F\) 上，

\[
\alpha_F=Q_{FF}^{-1}(g_F-\lambda 1),\quad
\lambda=
\frac{1^TQ_{FF}^{-1}g_F-1}{1^TQ_{FF}^{-1}1},
\]

并检查 inactive KKT 不等式。代码应 solve 而非形成逆矩阵。若有不等式预算、idle 选项、模态最低配额或整数 batch 大小，需要相应约束，不是简单 clip 后 normalize。

上述 simplex 是已声明的等式预算 profile，并非要求实际生成必须花完预算。实际动作应允许 STOP / idle 和成本不等式；若用完整 simplex 表示，可增加 idle 维度。脚本令 \(Q=\operatorname{diag}(1,4)\)、\(g=(0.2,2)\)。在该等式 profile 下，正确解为 \((0.44,0.56)\)，目标 0.484；把无约束解 clip/normalize 得 \((2/7,5/7)\)，目标只有 0.42448979591836733。严格凹性和 KKT 给连续问题证明；分母 175 的枚举提供独立有限 witness。若改成 \(1^T\alpha\le1\)，本例无约束解 \((0.2,0.5)\) 已经可行，应保留 \(0.3\) 余量，其目标为 \(0.52\)；不能沿用等式解 \((0.44,0.56)\)。

### 即使局部 QP 正确，也不保证大步真实改进

取真实凹目标

\[
H(a)=a-a^2/2-2a^3,\qquad a\in[0,1].
\]

在 \(a=0\) 的梯度为 1、负 Hessian 为 1，正确局部 QP 选择 \(a=1\)，预测增益 \(1/2\)；真实增益却为 \(-3/2\)。真实最优点是 \(a=1/3\)。这不是因为真实目标非凹：\(H''(a)=-1-12a<0\)。

若只走 \(a=1/4\)，真实增益为 \(3/16>0\)，三阶 Taylor 误差界为
\(\|H'''\|a^3/6=1/32\)，且在本例取到等号。一般需要 trust region、充分下降/上升判定或已验证的余项界；局部 first-order safety、当前 Hessian 和 AdamW 候选方向的半空间投影都不能单独保证有限训练步效果。

### 一个能精确求解的条件高斯终端子问题

若固定条件状态下的质量增量为 `R_alpha=mu^T alpha+alpha^T epsilon-c(alpha)`，且动作选择先于噪声、`epsilon~N(0,Sigma)` 的 law 不随动作改变，则 entropic CE 精确等于 `mu^T alpha-c(alpha)-eta*alpha^T Sigma alpha/2`。凸成本与凸可行域给凹优化；二次成本才进一步给精确 QP。适当紧性/强制性保证最优存在，严格曲率条件可保证唯一性。奇异 PSD 协方差不妨碍公式成立。

在相同仿射模型中，非高斯固定 law 的 Hessian 为 `-Hessian(c)-eta*Cov_tilt(epsilon)`，仍可凹；一般风险项由整个 log-Laplace 函数决定。固定 `mu=.6, eta=1, alpha∈[0,1]` 的两种均值 0、方差 1 噪声给出不同真最优：`±1` 等概率的最优为 `log 2≈.69314718`，`{-sqrt3,0,+sqrt3}` 概率 `{1/6,2/3,1/6}` 的最优约 `.60351564`。仅按均值方差选择 `.6`，真实 CE 损失分别约 `.00288004` 与 `.00000601037`。

[完整推导、闭式解与实际高精度验证](merton_gaussian_ce/README.md) 已保留。2026-12-17 05:19 UTC 的 ROG Python 3.14.4 标准库工程执行只耗 oracle 0.0617 秒、单 CPU、无训练；完整 JSON 与源码哈希绑定。这个精确特例没有把一般 NDU 改为 CE，也不把无界高斯 profile 套入上文的有界奖励截断定理。

## 9. 训练与推理的工程架构

训练阶段可以先用各模态合适的监督、重建、语言建模或 flow/diffusion 目标获得有用的 encoder / decoder，再在已经定义的联合任务效用下做 NDU 控制学习。这不要求四模态 decoder 使用相同输出空间；要求它们共享可追踪状态、联合随机性、预算和评价接口。

| 层 | 必须提供的对象 | 本补遗处理的接口 |
| --- | --- | --- |
| 输入/状态 | encoder 初值及可更新充分状态 | 别名反例、近似充分性的误差项 |
| Hepta transition | 联合 \(N,U,V\)、合法参数域、条件 law | frozen reset law 的一阶 score/pathwise 接线 |
| 四模态 decoder | 原始生成输出、prefix/latent、各自 stochastic law | 共享 latent score 只计一次 |
| 全局 utility | 已标定联合质量、一致性、资源和失败终止 | 明确 (1)、(2) 或 (3) 的递归目标 |
| 学习器 | critic、控制策略及外层 optimizer | nested 偏差、cross-fit、U-statistic 特例、一致性条件 |
| 推理控制 | 实际成本、可行动作、STOP 与 continuation | 固定权重有限预算选择；局部 QP 是候选器 |
| HIA/runtime | 类型、shape、预算、原生 kernel 和追踪 | 执行语义与数值契约；不替代统计证据 |

HIA 有用的位置是把状态和控制变成可执行、可审计的程序：区分 neuron barrier 与资源 budget、声明 joint law 的条件独立结构、检查 dtype/shape、维护 STOP/成本 ledger、实现已验证的 native kernel / VJP。HIA 不能使不充分 encoder 变充分，不能通过编译消除嵌套估计偏差，也不能把 synthetic mechanism witness 变成真实全模态泛化结果。

本次实际发现的 HIA runtime 配置以 [HIA_RUNTIME_ZH.md](HIA_RUNTIME_ZH.md) 和 [hia_runtime_profile.json](hia_runtime_profile.json) 为准：当前 backend 为 hepta.hia.program.direct-linux-x86_64.v1，暴露 integer / bool scalar ABI，当前 opcode 集不含 float、exp、log、erfc，self_hosted=false；独立 native refinement 路径限单个 unsigned acyclic、最多 64 op 的程序。这些是当前配置的能力边界，不是 HIA 语言整体的不可能性结论。完整 reset / CE 训练核目前需要其他已验证执行后端，不能直接把公式映射到这个 integer-only profile。

当前一阶 Torch bridge 在独立目录 torch_adapter_20261216 中实现；它把已有 NumPy law 绑定到 Git blob 1025ab7e0a86d3debfec16744fbcaca5a9070d0f，不改 frozen law。提交 1ed812742e61363f03dc168cf9d58ddfad7f167e 的首次 [GitHub CPU run 49971568312](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49971568312) 已实际 success：Python 3.12.16、NumPy 2.4.6、Torch 2.14.1+cpu，8 组全部通过，0.32109255000000303 秒；广播有限差分最大误差 7.183111883080073e-10，CE gradient 对照误差 8.881784197001252e-16，2 项二阶拒绝与 18 项 domain 拒绝通过。这关闭本 CPU/F64 一阶桥的已声明工程验收，完整神经训练接入仍是下一阶段。

## 10. 已验证的结构性质与下一阶段验收

本轮精确证据可以关闭“这些错误是否可能发生”的结构争议：encoder aliasing 确实可改变最优动作；相同 joint objective 的重复共享 score 确实给错梯度；无偏内层导数经非线性嵌套后确实可能有偏；cross-fit 的去相关能力不等于通用去偏；simplex normalize 不等于 QP；局部 QP 的最优步不保证真实有限步改进。

目前证据等级为数学接口与工程验证。下一阶段验收包括：将这些接口接到真实 encoder / neuron / decoder 的训练图；在固定目标和预算下比较完整更新与匹配基线；以独立数据检查四模态联合质量及 OOD；验证 native GPU/HIA gradient、真实资源账和停止行为。general learned NDU 的全局最优性以及 reset hybrid PDE 的一般正则/收敛仍需要各自适用条件下的证明。

## 11. 原始来源与已有结果

以下链接用于锁定对象与前提；本文的精确反例、嵌套偏差分解和误差接口推导见上述公式与附带脚本。

- [Rainforth et al., On Nesting Monte Carlo Estimators, ICML 2018](https://proceedings.mlr.press/v80/rainforth18a.html)：嵌套估计的偏差、收敛条件和分层成本问题的经典来源。
- [Hoeffding, A Class of Statistics with Asymptotically Normal Distribution, 1948](https://doi.org/10.1214/aoms/1177730196)：U-statistics 的经典来源；本次使用的是其 distinct-index 机制的具体接口实现。
- [NDU ECTA 源码，固定提交 8f3b8b1f…](https://github.com/TrillionniumFoundation/NDU/blob/8f3b8b1fd9ae49f5b083f59d0fbb53519d8f4d81/papers/Neural_foundations__ECTA_/source/ECTA.tex)：连续 NDU、原始 RU 与 eq:bellman_discrete，各自有明确的时序和条件假设。
- [GENERAL_NDU_SENSITIVITY_ZH.md，固定提交 6f5b452f…](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f5b452f70d6f20cecd12348161e61e59272f42d/experiments/multimodal_output_portfolio/control_20261214/GENERAL_NDU_SENSITIVITY_ZH.md)：中心化矩、\(Z\Sigma=B\) 的完整导数与有限 profile 核验。
- [MONOTONE_NDU_RECURSION_ZH.md，同一固定提交](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f5b452f70d6f20cecd12348161e61e59272f42d/experiments/multimodal_output_portfolio/control_20261214/MONOTONE_NDU_RECURSION_ZH.md)：条件 CE 单调性、联合分布、时间一致性和小步极限的限定。
- [RESET_GAP_TRAINING_ZH.md](../renewal/RESET_GAP_TRAINING_ZH.md) 与 [CORE_LAW_BRIDGE_ZH.md](../renewal/CORE_LAW_BRIDGE_ZH.md)：固定支持的 reset 联合 law、可积性、原始 Core 与随机 kernel 的语义差异。
- [新一阶 Torch 工程桥](../renewal/torch_adapter_20261216/README_ZH.md)：CPU/F64、固定 eta、first-order VJP、极小 eta 下溢拒绝与工程验收，不是新科学训练结果。

复现本目录有限验证：

~~~bash
python experiments/multimodal_output_portfolio/control/global_ndu_20261216/verify_finite_witnesses.py --output artifacts/global_ndu_finite_witnesses.json
~~~

## 12. 后续实现：有控制误差的 CE 多项式与一阶 cotangent

上述独立乘积机制已实现为 [polynomial_moments](polynomial_moments/README.md)，并由固定的有限优化问题验证。对 `J(theta)=.4 theta+.1 theta^3-theta^2`，3 个估计法、2 个初值、每条 200 更新的完整轨迹保存在 [CONTROL_MECHANISM.md](polynomial_moments/CONTROL_MECHANISM.md)。新核每次对 16 个可能世界实际求有限期望，得到真最优 `theta≈.206389493451047`；same-batch 和 cross-fit 的固定点及非零真实损失均保留。这个结果说明估计偏差可以改变最终控制，不是自然媒体质量实验。

### 不显式形成样本数乘参数数的梯度矩阵

对关于每个 `R_i` 都线性的 distinct-index 统计量，可写 `Uhat=A_i(R_-i)+w_i(R_-i) R_i`，其中 `w_i` 不依赖自身样本。于是固定共同观测坐标的一阶梯度可以通过 reward cotangent `w_i` 和 joint log-density cotangent `w_i*(R_i-baseline)` 接入神经图。baseline 必须满足声明的条件；一个随机因子的 score 只能由一个 owner 负责，不能同时在子节点和父节点重复计入。

[polynomial_cotangent](polynomial_cotangent/README.md) 用动态规划形成这些权重，额外工作和 tape 为 `O(Md)`，避免显式保存 `M×P` 梯度矩阵；网络本身的 activation memory 并未消失。当前 Torch primitive 固定系数并只承诺一阶 law/pathwise VJP；它的 log-density 导数定义不是把任意数组值视为独立数值输入做有限差分的普通导数。任意同批次的非线性外层 cotangent 仍可能重新引入嵌套偏差。

实际 NumPy 预检与独立有限例子已通过。完整 9 组 Torch 工程验证绑定精确源码的 [run 49978591303](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49978591303) 随后于 2026-12-17 05:19 UTC 实际 success，2.1734 秒；fixed-gap 五坐标 VJP 对照最大差 `4.4408920985e-16`。完整两份结果 JSON 已从实际下载并核验的 Actions ZIP 归档，见 [工程结果](polynomial_cotangent/ENGINEERING_RESULT_20261217.md)。这是新接口独立的 9 组验收，非复用旧 reset bridge 的 8 组结论。

### 有界 CE 的总体近似、样本估计和递归稳定性

固定 `eta>0`、`R∈[L,U]`，令 `m=(L+U)/2`、`t=eta*(U-L)/2`、`c=cosh(t)`、`r=tanh(t)<1`，并令 `Z=exp(-eta*(R-m))/c-1`。则 `Z∈[-r,r]`，CE 等于 `m-log(c)/eta-log(1+E Z)/eta`。截到 d 阶得固定系数多项式 `P_d(E Z)`，可用 distinct-index 核无偏估计其值及梯度。它对原 CE 的值偏差满足

\[
|P_d-\mathrm{CE}|\le\frac{r^{d+1}}{\eta(d+1)(1-r)},
\qquad
\|\nabla P_d-\nabla\mathrm{CE}\|
\le\frac{r^d}{\eta(1-r)}\|\nabla E Z\|.
\]

该界针对固定总体目标。即使总体算子可证明单调或非扩张，单次随机估计也可能不满足；已保存的平移例子导数约为 1.0382874。偶数 d 的总体 payoff 导数总质量不超过 1，奇数 d 的上界是 `1+r^d`；折扣递归采用奇数 d 时，需要另查 `beta*(1+r^d)<1`。完整证明、30 个枚举期望案例和反例见 [controlled_ce_approximation](controlled_ce_approximation/README.md)。

例如固定 `eta=.7、R∈[0,1]、d=6` 时，统一值误差界约 `1.4984851e-4`。枚举例子可以验证该条件下的代数与数值实现，不证明实际神经 trajectory 满足同一奖励域、独立性或正确 score，也没有把旧 ratio 对照写成匹配计算成本的训练优势。

### 有限二阶矩给出的梯度方差与一致性

若正确的独立样本对满足 `E G=∇E Z`、`E||G||²≤K2²`，样本内 `Z,G` 可以相关。以 `C_d=sum_{j=0}^{d-1}(j+1)r^j`，逐样本替换配合向量 Efron–Stein 不等式给

\[
\operatorname{Var}(\widehat g_d)
\le\frac{2C_d^2K_2^2}{\eta^2M},
\qquad
E\|\widehat g_d-\nabla\mathrm{CE}\|^2
\le\frac{K_2^2}{\eta^2}
\left[\frac{2}{M(1-r)^4}+\frac{r^{2d}}{(1-r)^2}\right].
\]

固定 law、统一 `r<1` 与有限 `K2` 时，`d≤M` 且适当增长可以得到 L2 一致性；取 `d` 按 `log M` 增长，可令该界为 `O(1/M)`，cotangent 工作为 `O(M log M)`。这不是总训练成本界，亦不证明 K2 与网络参数数目无关。36 个实际 oracle 案例包含 18 个高斯梯度噪声、梯度无界的情形，其矩被解析积分，没有随机采样或训练。见 [controlled_ce_variance](controlled_ce_variance/README.md)。

[Fisher 到 K2 的接合](controlled_ce_variance/FISHER_TO_K2_ZH.md) 进一步利用仓内已有 compact 物理 Fisher 上界，但保留完整神经参数 Jacobian 与 payoff 偏导矩。固定有限 trajectory 下，正确条件 score 是鞅差，其二阶矩交叉项消失；active 状态的原参数域、policy/STOP score 和支持边界仍须分别验证。这些条件不能由 bounded 控制或有界 payoff 自动推出。

以上新增结果为后续真实训练提供明确定义的估计器与误差接口。新的 step-projection Colab 科学阶段已经运行完，数据回收和认证状态以 [当前状态页](../CURRENT_STATUS_20261214_ZH.md) 为准；在读回并独立审计原数据前，不给出新的语义质量或 OOD 改善结论。

## 13. 从紧电压域推广到原 reset law 的负尾

[reset_fisher_moments](reset_fisher_moments/README.md) 保留真实未截断 reset law。在每个 active 区间冻结控制、sigma/time/barrier 有统一正下界、drift 与其他物理量有界且初始 gap 有正 margin 的条件下，将旧包络中的 `V_*` 逐状态取为 `|v|`，得到 `tr I <= B(|v|)`，其中 B 为非负系数四次多项式。

对原过程 `v_next=X_t-b*N`，逐路径有 `v_next >= -v^- -2*M_*T-2*A*B`、`v_next < b_max`。反射原理给 `E B^4 <=6`，Minkowski 因而给有限轨迹状态 L4 范数的线性增长界，无需让所有电压一直留在旧紧区间。随后可以控制 `sum E[active*||J_k||op^2*B(|v_k|)]`；完整 Jacobian 统一于时域有界时，该 reset 信息界为 `O(H^5)`。允许多项式 Jacobian 增长的条件推论需相应更高状态矩；不能隐藏 recurrent Jacobian 或 payoff 偏导本身的增长。

完整证明、明确的下一步 gap 不自动合法反例、六组 Fraction 原始结果和资源回执均已保存。oracle 回代 `|v|=.3` 精确重现旧 trace 常数，核对 1,200 个确定性路径代表与八个时域；没有生成 Brownian 样本、调用随机 law 或执行训练。新结果补齐一项域覆盖条件，未把 hard STOP 边界、完整 joint law、浮点执行误差或多模态质量归入已解决。

## 14. 从阶段误差到执行策略的有限时域价值界

新的 [递归策略误差推导](recursive_policy_regret/README.md) 区分 action-value Q 和
Bellman backup T=sup Q。对已声明且单调的递归目标，精确 Q 的 continuation
稳定性常数为 L_k；W 是同一条件 critic，b_k 是对 Q(W) 的统一 value 估计误差，
zeta_k 是 chosen-action target 的 critic 残差，epsilon_k 是原可行 action 集上的
求解 gap。令 w_k 为此前 L 的乘积，则在共同误差事件上：

`0 <= V*_0 - V^pi_0 <= 2 w_H delta_H + sum_k w_k (2 b_k + 2 zeta_k + epsilon_k)`。

证明分别将 W 与最优 value、实际执行策略 value 比较，避免重复传播同一个
critic 误差。它不要求单次随机多项式算子自身收缩，也不把参数梯度 MSE 当作
全局 action 求解 gap。有限 action 网格版本另计一次已证明的网格遗漏误差。

固定 bounded CE 的样本 value 半径为
`(r A_d(r)/eta) sqrt(2 log(2N/delta)/M)`，其中
`A_d=sum_{j=0}^{d-1}r^j`；它加上原截断界后再乘 aggregator Lipschitz 常数。
采样前须固定相应 critic、模型、degree、reward 域和查询集合，或提供适用的
全候选类统一界。eta=0 单独使用 Hoeffding；连续状态训练点不等于全状态覆盖。

7 组标准库工程验收已实际通过，包含 17 个有限控制配置、256 次 U-statistic
坐标替换和反例：无偏 action estimates 的 empirical greedy 仍有期望 regret 1/4；
零真梯度、零梯度估计误差仍可有全局 regret 1；degree 1 的 CE 近似甚至可能离开
原 payoff 区间。完整证明、数据和执行收据各自保存，这些例子没有神经训练更新。

## 15. 把采样误差界接到整数计算预算

对上节固定 stage/查询集合，预先固定 degree、放大权重和失败概率分配。
采样项可写为 `sum_i a_i/sqrt(M_i)`；例如 CE 项的系数为
`a_k=2*w_k*alpha_k*(r*A_d/eta)*sqrt(2*log(2*N_k/delta_k))`。
在成本 `c_i>0`、整数最低样本数 `m_i>=d_i>=1`、
`sum c_i*M_i<=B` 下，连续解满足

`M_i=max(m_i,(a_i/(2*lambda*c_i))^(2/3))`。

预算不足时拒绝；全零系数时返回最低样本数并保留余额；其余有预算余量且
存在正系数时，唯一正乘子使预算取等号。精确连续解向下取整可行，且
`F_cont<=F_integer<=F_floor<=sqrt(2)*F_cont`。不等成本下逐单位 gain/cost
贪心不保证整数最优，即使最终花完预算也会失败。

[预算 oracle](ce_sampling_budget/README.md) 实际在 80/120 位 Decimal 各运行
7 个固定案例，每精度核对 9,858 个可行向量；完整有限 DP 与独立枚举一致。
整数可行性和成本用 Fraction 核对，Decimal 目标排序没有被当作区间证明。
独立的两例解析反例及全部 10 个可行点另存；没有新增神经训练或科学 trial。

每副本成本必须覆盖全部收费查询、完整 trajectory/forward 与固定 degree 的
统计量工作；先预留独立初始化费用。可变嵌套采样树的乘积成本不属于此加法
预算合同。这里优化既定误差上界中的采样部分，critic、模型、截断和动作求解
误差仍独立保留，不能把分配最优直接写成生成质量或整个 NDU 的全局最优。

## 16. 先利用固定 gap 结构，再处理物理 Fisher 奇异性

[gap_structure](gap_structure/README.md) 在相同冻结 reset law 下证明：
初始 gap g=b-v 趋近零时，物理 Fisher 的真实极点为 rank-one 的
`(C0/g)*a*a^T`，`a=(-1,0,0,1,0)`。零 count 分支 score 虽为 1/g，
该分支概率本身只有 O(g)，不能把逐点平方直接当成积分 Fisher 阶数。

分解 `S=R+1_{N=0}(f/g)*a` 后，对完整 Jacobian J 和 `Jg=J^T*a`，
有 `E||J^T S||^2 <= 2*B_R(|v|)||J||op^2
+ (4/q_min)*(1+K/g)*||Jg||^2`。
当 `Jg=0` 时先精确消项，可直接用 `B_R(|v|)||J||op^2`，无需倍数 2。

瞬时 reset 且同一 barrier 函数跨步共享时，固定共同历史的后续
`g_k=U_k`，所以 `Jg_k=0`。首步取
`g_0=s_g*softplus(h_theta)` 则
`||Jg_0||^2/g_0 <= s_g*||Jh||^2`。
这给出保留原 continuation 策略的一条路径；它要求实际状态更新与共享身份一致，
不能套到任意电压写入或其他 Core reset 规则。

可选的三次继续概率 `g^3/(delta0^3+g^3)` 则改变 STOP 策略。它有有限
内部 Fisher，并在 g=0 的一定 STOP 扩展下满足零 score DQM；
p=2 对自由一阶 g 参数失败，但更平坦 theta 拉回仍可能成立。
payoff 的 `V=b-U` 路径导数、完整 Jacobian 矩、固定预算 mask 及条件 score
记账仍分别保留。

7 组 Fraction/浮点代数验收已实际通过，完整结果与运行收据保存；
[独立数学复核](gap_structure/independent_math_review.md) 逐项核对坐标、常数、
边界和策略影响。该 oracle 未调用 reset law 或训练。[直接初始 gap 的 reference](../renewal/initial_gap_20261217/README.md) 随后完成
40 项独立验收。对已计算的 F64 delta/q/E/g/b，用 Fraction 比较 crossing 阈值，
避免 rounded bridge maximum；终 gap 的有理和只舍入一次。独立反射 Gaussian
密度在 120/180 位 Decimal 下做有限差分，12 密度/60 score 的最大 scaled 差
约 1.018e-15。首轮 15 秒超时仍按未完成保留；同 40 cases 和容差的完整执行
耗时 0.7204 秒。它解决声明输入下的具体消减问题，不给全域 F64 误差保证。


## 17. 加性 entropic 子类的完整轨迹训练

[完整证明与有限树原件](trajectory_ce_flattening/README.md) 明确采用
`V_k=CE_eta_k(R_k+beta_k*V_(k+1)|F_k)`，`V_H=G`，固定正 beta。
令 gamma 为此前 beta 的乘积，并令 `eta_k=eta_0*gamma_k`，则精确有
`V_0=CE_eta_0(sum gamma_k*R_k+gamma_H*G|F_0)`。
这是条件指数矩的 tower 结构；同一步奖励与后续状态可以相关，不能拆成独立期望。
任意一般 NDU、错配风险日程或非线性 aggregator 不自动继承该恒等式。

在充分状态、可拼接可行策略和可测选择条件下，最优控制满足乘法 Bellman：
`Z_k^*=inf_a E[exp(-eta_k*R_k)*Z_(k+1)^*|s,a]`。
中途 STOP 奖励应按实际时点折扣，路径预算纳入状态；期望耦合约束需要另行处理。

对固定同一个根目标与全局固定中心 c，可训练
`J_eta=E[-expm1(-eta*(T-c))/eta]`。
它与真根 CE 的总体 argmax 相同，且
`grad J=E[h*D-(h-1)*S/eta]=Z_c*grad CE`。
这里 S 是完整联合轨迹 score，各随机因子计一次，D 固定共同随机坐标；
共享输出头不增加同一噪声的 score 次数。eta=0 单列均值及其合法梯度。
新 [直接 gap/Torch 三步图协议](trajectory_partition/ENGINEERING_PROTOCOL.md)
使用 23 个参数和四个输出头。run49996098646 已实际 success，五组0.6142秒；
23坐标在eta=0/.7/3均非零，完整joint-score/path重组最大差4.164e-17。
[结果原件](trajectory_partition/ENGINEERING_RESULT_20261217.md) 包含独立核验的完整ZIP，
固定bases工程结果不作为population或质量结论；后续动作/STOP候选另行验收。

固定共同 reward bounds 时，已有根多项式还满足
`grad P_d=[1-(-mu)^d]*grad CE`，`|mu|<1`，故任何 d>=1 的总体根目标
均保留同一完整排序。高阶用于 value/梯度尺度近似，不保证单次随机排序或优化效率。
平均逐 prompt CE 与联合根 CE 是不同目标：共享策略类的两 prompt 反例表明
平均 J 可以反转平均条件 CE 的最优策略。平均条件目标可逐 prompt 展平后用
受控 P_d 近似，统一 value 偏差 B_d 导出类内 regret<=2B_d+epsilon。

对固定候选策略类，若 J 的统一评价误差为 b、估计 J 上求解 gap 为 epsilon、
每策略 `Z_c>=z_min>0`，则根 CE regret 不超过
`log(1+eta*(2b+epsilon)/z_min)/eta`。有限范围、全域误差与全局 solver
条件须真实成立；单点无偏梯度不证明它们。M 条完整 H 步轨迹需 O(MH) 次转移，
消去的是嵌套分叉树，风险权重的方差和求解/反传成本仍保留。

6 组标准库工程实际一次通过：24 个有限策略/日程配置、partition Bellman、
风险错配/终端缩放/双 prompt 反例、12 个完整 joint-gradient 配置、
9 组各 64 个 distinct-index 样本世界。Fraction 恒等式精确，Decimal80/120
最大值等式差 2e-79、有限差分差约 2.224e-36，外层 0.7123 秒。
这些结果验证声明的有限代数与接口，没有运行自然媒体、reset law 或模型训练。

## 18. 极小风险参数使用明确误差预算

[near-neutral 数学合同](tiny_eta_profile/NEAR_NEUTRAL_BOUNDS_ZH.md) 对固定
`R in [L,U]`、`W=U-L` 给出单侧 `0<=E R-CE_eta<=eta*W^2/8`。
参数梯度还要求共同坐标、可交换导数/积分、完整零均值 score S 和 payoff 导数 D。
以 `D2=sqrt(E||D||^2)`、`S2=sqrt(E||S||^2)`，有
`||grad mean-grad CE|| <= .5*expm1(eta*W)*(D2+W*S2)`。
当 `t=eta*W<1`，可用精确有理上包络 `t*(D2+W*S2)/(2*(1-t))`。
eta=0 单列目标相同的精确分支，不能经下溢或0/0推断它。

[预算 API](tiny_eta_profile/README.md) 保留原 eta，使用 Fraction 比较近似偏差、
调用者提供的 sampling/machine 误差与 tolerance；不自行证明这些外部界。
value 和 gradient 分别判断，有限 value 偏差不自动保证梯度。
eta=1e-200、范围[-1,1] 给严格正偏差界5e-201；1e-12允许、1e-210不允许。
若采样/机器误差已花完1e-12，再小的正风险项也不能静默丢弃。

同一个固定策略类上 uniform 风险偏差 b、均值评价误差 e 及求解 gap epsilon
给真 CE regret<=b+2e+epsilon，单侧风险项出现一次。平均 conditional CE 用
各输入偏差的均值，联合根 CE 必须使用覆盖输入之间差异的总幅宽。
[40项实际验收](tiny_eta_profile/RESULTS.md) 已完成：20个合法合同、16个拒绝案例、
4组解析例。1 CPU/256MiB，实际外层0.1669秒、源码前后身份一致；无训练。
固定高频 payoff 例在 value 偏差5e-201时仍有约.25梯度差，保留完整有理上下界。

## 19. 将 encoder 与模型核误差接到部署价值

[CE_KERNEL_STATE_ABSTRACTION_ZH.md](CE_KERNEL_STATE_ABSTRACTION_ZH.md) 修正第2节
原概括公式的适用范围。固定law的sup范数非扩张不能替代law的W1稳定性。
若 `delta=TV(P,Q)=sup_A|P(A)-Q(A)|`，则固定payoff范围W下准确模量为
`log(1+delta*expm1(eta*W))/eta`，端点二原子例达到该界。
同一状态度量下payoff为L_V-Lip时，W1可用
`min(W,log(1+eta*exp(eta*W)*L_V*W1)/eta)`。
eta=0分别使用delta*W和min(W,L_V*W1)；随机即时奖励须比较joint reward/state核。

假设可测encoder和实际可行动作映射、全部相关状态上的统一backup误差b_k，
未覆盖动作的单侧损失alpha_k、抽象Q上策略求解gap epsilon_k、终端误差delta_H，
真实backup对continuation的sup-Lip为beta_k，则部署regret不超过
`2*gamma_H*delta_H+sum gamma_k*(2*b_k+alpha_k+epsilon_k)`。
近似critic另加`2*sum gamma_k*zeta_k`。gamma是此前beta乘积。
若部署编码误差delta_E且Q对状态统一L_Q-Lip、可行动作集合对齐，
可再计`epsilon_net+2*L_Q*delta_E`；L_Q需保留风险放大因子。
小重建MSE、少量已见状态或单点梯度不能充当这些uniform合同；此补遗为证明，
未额外执行或声称真实encoder的质量验收。


## 20. 将可学习模态动作和 STOP 接到同一轨迹梯度

[147 参数参考图](budgeted_action_reference/README.md) 将 encoder、四通道 barrier/gap、
五动作策略和四个终端读出接在一起。canonical动作顺序为
TEXT/AUDIO/IMAGE/VIDEO/STOP。各名称在当前fixture中对应标量neuron机制；
真实媒体decoder需另外连接和验证。

默认资源总额14，初始化2、decoder reserve2，每次策略调用1，
四种refinement分别消耗2/3/3/4。始终保持
`spent+reserved+remaining=budget`。先检查horizon与可负担动作，
强制终止时不调用策略、也不收策略费用；实际learned STOP收当次策略费并计入其score。
选中动作只推进一个通道，其余保持原state张量；同通道再次访问使用观测U作为gap，
保留初次g0的完整Jacobian和跨步同一个barrier身份。

对固定完整action/N/U历史，联合log law为每次实际策略因子与选中reset因子的和。
四输出读出不产生四份相同noise law。根回报为
`T=-f_init+sum_k gamma^k*(-f_policy-1_refine*f_action)+gamma^tau*(G-f_decoder)`，
`G=.55*mean(sigmoid(heads))+.45*product(sigmoid(heads))`。
policy的bounded logits属于明确随机策略类；例如五个合法动作时，
最大单动作概率不超过`e^3/(e^3+4)`，不能将其类内最优写成全部确定策略最优。

新[工程合同](budgeted_action_reference/GATE_PROTOCOL.md)及独立静审已冻结：
8条replay分4种profile，3种eta给12个完整147坐标VJP，
3密方向×2步长×3eta×4profile给72对LR中央差分；
另有两个supplied-base profile、static/learned STOP费用及46项拒绝。
这些数字目前是待执行cohort，不是通过结果。旧23参数三步图的实际回执不能替代它。

static STOP是跳过策略网络与其费用的另一个算法。它与learned immediate STOP
共享raw payoff Jacobian，但指数权重差`exp(eta*f_policy)`，
而learned STOP还有真实categorical score；不能把两者的完整梯度直接等同。
147参数分片42:127是策略，其他参数改变生成环境；下一节的固定环境改进只直接适用前者。

## 21. 固定生成环境的风险策略改进与可核验最优性界

[完整推导](risk_sensitive_policy_improvement/README.md) 固定encoder、transition、
decoder、reward、预算和风险日程，仅更新可行随机策略。
令`Z_pi=exp(-eta*V_pi)`，
`K_pi(s,a)=E[exp(-eta_k*R_k)*Z_pi_next|s,a]`，
`A_k=(q-pi)K_pi`。有限时域精确有

`Z_q(0)-Z_pi(0)=E_q[sum_k W_k*A_k]`，
`W_k=exp(-sum_(j<k) eta_j*R_j)>0`。

这里是新策略下未归一化的正权重occupancy。逐状态A<=0给根CE改善；
普通occupancy、旧策略occupancy或只看平均训练loss不能替代它。
随机动作已位于CE之内，定义K时也不能先平均各动作CE。

同支持Gibbs更新`q(a) proportional pi(a)*exp(-lambda*K_pi(a))`满足
`lambda*(pi-q)K_pi=KL(q||pi)+KL(pi||q)`。
若实际网络投影p在每个相关状态满足
`KL(p||q)<=KL(pi||q)`，则由三点恒等式保留改善；
共享网络的平均forward/reverse KL下降都不自动提供这项逐状态条件。

估计K误差e、理想更新裕度m与投影误差可显式给
`(p-pi)K <= -m+2e*TV(q,pi)+osc(K)*TV(p,q)`。
全动作同时区间[L,U]下，更紧的可实施判据是
`sum d_positive*U+sum d_negative*L<=0`，d=p-pi。
固定样本量界依赖固定critic或适用的统一事件；逐步看数据停采样需另用时间一致控制。

最优性残差`rho_pi=Z_pi-min_a K_pi>=0`，全域rho=0才给固定环境的全局策略最优。
统一正残差和即时reward下界产生正权重传播界B，再经
`log(1+B/z_min)/eta`转为CE regret。单点梯度零或训练loss下降都不是这项条件。
eta=0时partition常数不提供策略方向，应独立使用期望reward的正向tilt。

[单次七组实际oracle](risk_sensitive_policy_improvement/RUN_01_ZH.md)
枚举五条完整树路径、八个确定策略与所有区间顶点，保留80/120位独立数值。
旧Z=19/16，新Z=134/135，最优Z=3/4；正确差−421/2160，
误用普通occupancy得−23/135。共享投影反例让rootZ从2变为94/45，
即平均loss下降仍损害CE。外层实际0.1176秒，1CPU/256MiB/10秒合同，
无RNG或训练。经典风险敏感DP与信息态理论按原论文归属；
这里的贡献是本仓预算、STOP、生成law与可执行误差接口的接合及明确反例。

## 22. 部分可观测生成中的风险信息状态

[风险信息状态补遗](risk_sensitive_belief/README.md)把完整轨迹CE目标接到联合的奖励、转移和观察核。
过去已观察奖励的指数因子对当前动作是共同正倍数；普通Bayes后验加充分的可观测状态可以适用。
隐藏终端偏好本身不构成普通后验失效的证据。隐藏且与未来相关的中间奖励则可能需要

`nu_k(dx)=E[W_k 1_{X_k in dx}|H_k], m_k=nu_k(1), u_k=nu_k/m_k`。

真实观察更新是`nu'=T_(a,y)nu/p_a(y|b)`，参考测度的`sigma'=T_(a,y)sigma`另有定义。
归一化u能用于充分信息态的最优动作选择，但风险观察核的质量不能从动作值中删除。
直接完整物理轨迹的指数回报已包含风险权重，再乘w/p会重复计权。
normalized-u selector针对完整、可按信息状态拼接的观察可行策略类；任意共享神经子类不自动覆盖。

新旧策略的根partition差是新策略物理law下`E sum m_k A_k`；
普通未加权occupancy不能替代。该接口可复用前节Gibbs/KL和critic误差的固定环境条件。

四组[唯一实际有限验收](risk_sensitive_belief/RUN_01_ZH.md)均已通过：
同普通后验和质量的压缩策略给25/4，风险信息策略最优4；
正确滤波动作值2，漏质量变20/17；完整轨迹值5，错误重复加权变77/8；
一次Gibbs改进25/4→457/114，质量加权差−511/228，并保留非零最优距。
外层0.116143秒，源码不变，1CPU/256MiB/10秒，零随机抽样和训练。

## 23. 训练质量目标必须独立于被优化的读出

[默认参考的精确退化分析](budgeted_action_reference/OBJECTIVE_DEGENERACY_ZH.md)
展开147参数图的20个decoder系数。sigmoid的1/4-Lipschitz和输入tanh范围给出全状态G上下界。
在原gamma=.9和费用下，任意先做refinement的后续完整轨迹都比立即learned STOP至少差

`delta=202336550470271/6400000000000000 ≈ .0316150860`。

这不是一次训练测量，而是固定decoder下的逐路径界。
static STOP又节省policy费用，bounded logits不能表示确定STOP，因而原默认profile不适合作为非平凡分配学习的收益环境。
与此同时，decoder四个bias不会改变动作/reset law；提高它们即可增加内部G并使其趋近1。
实数数学模型严格单调，实际F64可先饱和、导数变0。两者都说明当前G不是独立的自然质量证据。

原参考仍可验收完整trajectory score、路径导数、预算与STOP账本。
新的训练研究须冻结外部targets/评分、偏好及费用；joint encoder/core/decoder学习不能通过改写自己的分数获得结论。
实际多模态输入还须核对预训练encoder的真实坐标空间；相同维度不代表可以互换。
默认STOP及bias-only方向保留为负对照；已验收工程和真实自然媒体泛化分别报告。

## 24. 学习后验误差怎样变成真实控制损失

[完整近似filter定理](risk_sensitive_belief/LEARNED_FILTER_REGRET_ZH.md)使用共同可行的未来观察策略树族。
每棵固定树的suffix partition对起始隐藏测度线性，完整最优值是这些线性式的inf。
若suffix指数回报幅宽为L_k，则最优值及每个最优动作值的后验TV模量不超过L_k。

对实际history-dependent部署策略q，后验误差eps_u、最优动作critic误差e和实际动作残差eps_control给出

`A*_k <= min(L_k, 2 L_k eps_u + 2 e + eps_control)`。

真实物理历史下的m_k Z*_k条件期望逐步telescoping，得到
`Zq_0-Z*_0 = E_q sum m_k A*_k`。
同一个真实终端支付不额外添加终端误差；固定环境之外的encoder/decoder改动要另计。
若右侧上界为B，则根CE regret不超过`log(1+B/lower_Z0)/eta0`。
折扣已在eta_k和风险前缀中，不能再重复乘gamma_k；均值目标和极小eta分支另处理。

该结论需要实际新策略历史上的误差，而非旧训练分布平均loss。
有限粒子与无原子后验的TV恒为1；可改用完整未来树函数类的IPM，只有额外统一Lipschitz时才有W1替换。
近似posterior的稀有支持也不自动由实际物理观察覆盖。六个解析边界保留这些限制，
本补遗经过两名审阅者全文核对，没有新增oracle、抽样或训练。
