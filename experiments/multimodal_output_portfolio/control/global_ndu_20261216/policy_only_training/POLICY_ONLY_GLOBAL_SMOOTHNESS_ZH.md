# 固定物理与解码参数时，策略目标的全局光滑性及一步条件改进界

状态：固定源码的数学推导。只计算了下表中解析常数的示意小数；没有 RNG、rollout、梯度测量、优化或新工程门。本轮 learning rate=1、cohort、采样程序和接受规则均不变。

## 1. 对象与适用条件

采用原 actor `39a098712a83959c9484a92588299a60b7d1aa37`，
只学习 \(\phi=\theta[42:127]\in\mathbb R^{85}\)，固定其余 62 个参数 \(\psi\)。
encoder、物理状态转移、decoder、外部 target/scorer、整数成本、费用和 horizon 全部固定。
目标为一个**固定 root prompt 分布**上的

\[
J(\phi)=E_\phi[u_\eta(R)],\qquad
u_\eta(R)=-(e^{-\eta(R-c)}-1)/\eta
\]

（\(\eta=0\) 时取 \(R-c\)）。本文的实际 profile 是 \(\eta=7/10,c=0\)。

\(R\) 必须含终端质量和全部累计费用：

\[
R=\gamma^\tau Q-f_{\rm init}
-\sum_{\text{actual paid decisions }k}\gamma^k
 (f_{\rm policy}+1_{\rm refine}f_{a_k})
-\gamma^\tau f_{\rm decoder}.
\]

显式 STOP 是一个收费、带 selected-policy score 的动作。
预算/horizon 强制终止没有该调用；decoder reserve 仍按原算法支付。
不能只用不含费用的 quality 来替代 \(R\)。

在一个固定的完整观测历史下，合法 mask、forced termination、预算状态和特征均不依赖 \(\phi\)。
所有随机状态转移的条件 law 只依赖已固定的 \(\psi\) 及该历史/action。
完整路径的 \(\phi\)-score 因而仅为实际 policy scores 之和；
不需要再次加入物理 reset score，也没有漏掉随机 STOP 的概率。

以下结论针对该理想条件 law。它不证明 F64 RNG/count sampler 或被拒绝样本条件化后的程序无偏；
数值/采样误差必须进入后面的误差项。它也不能直接推广到共同训练 \(\psi\) 的 147 维问题。

## 2. 常数和结论

设每次 paid decision 的特征为 \(h_k\in\mathbb R^{16}\)，并记
\(x_k=(h_k,1)\in\mathbb R^{17}\)。
原策略具有五个动作、logit

\[
\ell_j=A\tanh r_j,\qquad r=hW+b,\qquad A=3/2.
\]

定义 utility 幅宽

\[
\Delta=u_\eta(R_{\max})-u_\eta(R_{\min}),
\]

其中共同区间必须覆盖全部合法轨迹。
设存在与 \(\phi\) 无关的确定上界

\[
\sum_{\text{actual paid decisions }k}\|x_k\|_2^2\le Q_* .
\tag{1}
\]

那么 \(J\) 在整个 \(\mathbb R^{85}\) 上二阶可微，且有

\[
\boxed{\|\nabla J(\phi)\|_2
 \le {\Delta A\sqrt{Q_*}\over2\sqrt2}}
\tag{2}
\]

和

\[
\boxed{\|\nabla^2J(\phi)\|_{\rm op}
 \le L_*:=\Delta Q_*
 \left({A^2\over2}+{A\over3\sqrt3}\right).}
\tag{3}
\]

没有额外乘一个 85 维因子，也没有使用朴素的 horizon 平方界。
这些是可复核的统一充分上界，不声称是最小可能常数。

若只使用 \(|h_{k,i}|\le1\) 和 \(H\le4\)，可以取 \(Q_*=17H\le68\)。
原 B14/H4 profile 以及固定 teacher 的状态结构还可显著缩小这一常数，见第 5 节。

## 3. 一次 action 的 score、Fisher 与 log Hessian

将 \(\phi\) 的任意单位方向写成 \(v=(V_W,V_b)\)，
记 \(z=V_W^{\mathsf T}h+V_b\)。于是 \(\|z\|_2\le\|x\|_2\)。
只对合法动作定义 \(p=\operatorname{softmax}(\ell_{\mathcal L})\)，非法分量设为零。

令
\[
d_j=\ell'_j=A(1-\tanh^2r_j),\qquad
b_j=\ell''_j=-2A\tanh r_j(1-\tanh^2r_j).
\]
有
\[
|d_j|\le A,\qquad |b_j|\le M:={4A\over3\sqrt3}={2\over\sqrt3}.
\]

对实际动作 \(a\)，令 \(q=e_a-p\)。
沿 \(v\) 的单次 score 为 \(\sum_j q_jd_jz_j\)。
条件均值为零；其条件二阶矩为

\[
F(v)=z^{\mathsf T}D(\operatorname{diag}p-pp^{\mathsf T})Dz
\le {A^2\over2}\|x\|_2^2.
\tag{4}
\]

这里 categorical covariance 的 operator norm 至多 \(1/2\)：
每行 Gershgorin 半径加对角元为 \(2p_j(1-p_j)\le1/2\)。
这一界不要求五个动作全合法。

单次 log probability 的方向二阶导为
\[
v^{\mathsf T}H_{\log\pi}v=B(v)-F(v),\qquad
B(v)=\sum_j b_jq_jz_j^2.
\]
又因为 \(E(|q_j|\mid\text{history})=2p_j(1-p_j)\)，
\[
E(|B(v)|\mid\text{history})
\le {M\over2}\|x\|_2^2.
\tag{5}
\]

这些式子均在固定观测坐标/固定 mask 下求导。不能对随机 action 的离散选择路径直接作 pathwise derivative。

## 4. 完整路径与证明

将提前停止后的 score/Hessian 补零到 \(H\)。
是否进入下一次 paid decision 是其前置历史可测事件。
各次条件 score 均值为零，因此不同时间的交叉二阶矩消失。
若 \(S=\sum_k S_k\)，则对任意单位 \(v\)

\[
E[(v^{\mathsf T}S)^2]=\sum_k E[F_k(v)]
\le {A^2Q_*\over2}.
\tag{6}
\]

由 \(ES=0\)、Cauchy–Schwarz 及
\(\operatorname{Var}(u_\eta(R))\le\Delta^2/4\)，立即得到式 (2)。

固定 payoff 的路径 likelihood 恒等式给出
\[
\nabla^2J
=E\!\left[u_\eta(R)\left(SS^{\mathsf T}+\sum_k H_k\right)\right].
\]
括号的期望为零，故可以减去固定 utility 区间中点 \(m_u\)。
对单位 \(v\)，利用 (4)–(6)：

\[
\begin{aligned}
|v^{\mathsf T}\nabla^2Jv|
&\le {\Delta\over2}
 \left(E[(v^{\mathsf T}S)^2]+\sum_k E|B_k(v)-F_k(v)|\right)\\
&\le {\Delta\over2}
 \left(2\sum_k EF_k(v)+{M\over2}Q_*\right)\\
&\le \Delta Q_*\left({A^2\over2}+{M\over4}\right).
\end{aligned}
\]

这就是 (3)。有限时域、有限动作、bounded logits 与 bounded features 还给出统一可积的两阶 likelihood 导数。
例如以相同物理 law 和合法均匀策略作参考，路径 likelihood ratio 至多 \(5^H\)；
故上述微分与积分交换有支配函数依据，不能只凭形式 score 恒等式省略此条件。

## 5. 原 B14 teacher 的更紧常数

原循环只有在 remaining 足够支付 \(c_{\rm policy}+\min_jc_j=3\) 时才调用 policy。
扣 init2 和 decoder reserve2 后余额为 10；每次非 STOP 决策至少消耗 3。
因此本 profile 最多有 **3 个 paid decisions**，即使 horizon=4。
仅据此已经可取 \(Q_*\le51\)。

还可以使用未访问通道保持原初值这一事实。设
\[
g_0=\log(1+e^{-7/10}),\quad b_0=39/40,\quad
c_0=\tanh^2g_0+\tanh^2(b_0-g_0),\quad t=\tanh(7/8).
\]
第 \(k=0,1,2\) 次 paid decision 前恰有 \(k\) 次 refinement，至多访问过 \(k\) 个不同通道。
每个已访问通道的 gap/voltage/count 三个 tanh 特征平方和至多 3；
每个未访问通道的平方和仍为 \(c_0\)。
当前 policy 已付费后的余额至多 \(9-3k\)，step/horizon 为 \(k/4\)，encoder 平方和至多 \(2t^2\)。
所以可取

\[
\begin{aligned}
Q_*&=\sum_{k=0}^{2}\left[
1+2t^2+3k+(4-k)c_0+{(9-3k)^2\over14^2}+{k^2\over16}\right]\\
&={1451\over112}+6t^2+9c_0
\approx19.64891378 .
\tag{7}
\end{aligned}
\]

这同时覆盖两组固定 prompts；没有假设完整状态在一个人为紧盒内。

保持原接受规则的保守 return 区间 \([-0.24,1]\)，其 utility 幅宽为
\[
\Delta_{\rm plan}={10\over7}(e^{21/125}-e^{-7/10})
\approx0.98050187.
\]

仅作数学收紧时，还可用 frozen decoder 的
\(a=\operatorname{sigmoid}(-2)\le o_j\le1-a\)。
外部 one-hot 平方评分满足
\(2a-a^2\le Q\le1-a^2\)。
在声明的实数费用模型中总费用最多 \(14/100\)，至少 \(4/100\)，故

\[
2a-a^2-7/50\le R\le24/25-a^2.
\tag{8}
\]

这一更紧幅宽约为 \(0.60996364\)，但本轮 heldout 半径仍使用预声明区间，不在观察数据后替换门槛。

| 分析中采用的范围 | \(Q_*\) | 梯度范数上界示意 | Hessian 范数上界示意 |
| --- | ---: | ---: | ---: |
| 仅 H≤4、各特征≤1、原区间 | 68 | 4.28794 | 94.25556 |
| 再使用 B14 paid-call 上限 | 51 | 3.71347 | 70.69167 |
| 再使用实际未访问通道结构 | 19.64891 | 2.30496 | 27.23558 |
| 上一行再使用数学区间 (8) | 19.64891 | 1.43390 | 16.94307 |

表中小数只是解析表达式的示意值，不是向外舍入的数值证明，也不替代 F64 sampler/fees 的统一误差分析。

## 6. 一步估计梯度的条件改进

对同一个固定 root 目标，设真实梯度 \(g=\nabla J(\phi)\)，拟采用的 ascent 估计为 \(\widehat g\)，并且已经另外证明

\[
\|\widehat g-g\|_2\le\varepsilon.
\]

由 (3)，对任何 \(\alpha>0\) 有
\[
\boxed{
J(\phi+\alpha\widehat g)-J(\phi)
\ge\alpha(1-L_*\alpha/2)\|\widehat g\|_2^2
-\alpha\varepsilon\|\widehat g\|_2 .}
\tag{9}
\]

因此，当 \(0<\alpha<2/L_*\) 且
\(\|\widehat g\|_2>\varepsilon/(1-L_*\alpha/2)\) 时，右侧严格为正。
\(\alpha\le1/L_*\) 是更简单但更保守的充分条件。
这是条件推导，不是一次 SGD 必然改进的结论。

本轮固定 \(\alpha=1\)。即使使用这里最紧的一组**统一上界**，仍无法从该上界得到 \(\alpha<2/L_*\)；
这不证明 LR1 会失败，只说明该全局充分条件不能替代实际结果。
当前 \(\varepsilon\) 也未被测定或证明，不能填零，更不能据此自动接受 candidate。

\(\varepsilon\) 必须覆盖训练 Monte Carlo 误差、数值/采样/score 误差与采用的数值 VJP 口径。
如果 \(g\) 指向 heldout prompt 目标，而 \(\widehat g\) 来自另一组固定 train prompts，
还必须包括两种 root 分布的梯度差；同一个光滑性上界不能消除这一分布差异。

joint-root utility 的正增益与相同 root law 的 entropic CE 排序相同。
但本证明既不是平均 conditional CE 的一步保证，也不是一般递归 NDU 的光滑性定理；
仍须沿已声明目标、实际完整费用和 fresh 外部评价判断结果。
