# 固定相关扩散：标记首达的凸似然与完整观测的一次联立解

本目录把已有一维连续吸收时钟的条件推广到固定正定相关噪声。结论分成两层：**已知协方差、仿射初态与分段漂移时，指定触发神经元的首达标签及全体右删失标签保留凸负对数似然；若进一步记录每次活动集合变化时全部活动神经元的状态，则所有线性漂移连接可用一个相关加权正规方程联立拟合。**

相关 Brownian 的 whitening、cone heat kernel、drift gauge 和凸域热核的 log-concavity 都已有经典来源，不是本研究首次发现。[1–4] 2026 年 Guillaume 的原始论文也研究了相关漂移 Brownian 的 simplicial-cone 生存概率与谱计算，式 (90) 明确给出 drift gauge。[5] 本文的作用是把这些性质连接到本仓的观测合同、训练目标和失败反例。既有 clocks/random-wall 研究未知相关系数的识别；这里假设相关矩阵已经给定，研究不同问题。

## 1. 模型与必须固定的量

令 $D=(0,\infty)^n$，并令

$$
X_t=x+\mu t+\Sigma^{1/2}W_t,\qquad
\tau=\inf\{t>0:X_t\notin D\},
$$

其中 $\Sigma$ 是已知且严格正定的常数矩阵，$x\in D$。后面也允许在预先固定的时刻把漂移切换为 $\mu_1,\ldots,\mu_m$。初始状态与这些漂移可以是待拟合参数 $\theta$ 的仿射函数，且要求全部可行初态保持在 $D$。

观察时间、分段时刻、$\Sigma$、阈值坐标定义、固定价格编码器、reset 与 refractory 规则在相应定理中都是已知量。对数似然中每条记录的事件时间是观测标签，求导时固定；这里没有宣称似然对时间本身联合凸。

记连续监测的 killed transition density 为

$$
K_\mu(t;x,y)\,dy
=\Pr_x^\mu(X_t\in dy,\tau>t),\qquad y\in D,
$$

第 $j$ 个开面为

$$
\Gamma_j=\{y:y_j=0,\ y_i>0\ (i\ne j)\}.
$$

标记标签 $(t,j)$ 的含义是“首个退出发生在时刻 $t$，触发的是第 $j$ 个面”。它是联合观测密度，**不预先筛选仅发生事件的试验，也不条件化为给定触发面后的归一化密度**。其余试验保留右删失记录。

## 2. 连续吸收核的联合 log-concavity

### 定理 1

对每个固定 $t>0$，$K_\mu(t;x,y)$ 对 $(x,y,\mu)$ 联合 log-concave。对固定分段时刻和仿射漂移，联合变量扩为 $(x,y,\mu_1,\ldots,\mu_m)$，结论仍成立。

### 证明

取包含全部漂移切换时刻的有限分割 $0=t_0<\cdots<t_N=t$，令 $z_0=x,z_N=y$。只在这个网格上检查存活的密度为

$$
K_N=\int_{D^{N-1}}
\prod_{\ell=1}^N
g_{\Delta_\ell\Sigma}
\bigl(z_\ell-z_{\ell-1}-\Delta_\ell\mu_{\ell}\bigr)
\,dz_1\cdots dz_{N-1},
$$

其中 $\Delta_\ell=t_\ell-t_{\ell-1}>0$，$\mu_\ell$ 是所在固定阶段的漂移。将端点和积分变量扩展到全空间，并乘凸域的 indicator。每个 Gaussian 的指数都是仿射表达式的负半正定二次型；协方差和时长是常数。因此被积函数对所有状态与漂移联合 log-concave。Prékopa 的边际化定理保留此性质。[1]

取嵌套加密且 mesh 趋零的分割。条件于固定内部端点 $x,y$，相应 Gaussian bridge 连续；网格存活事件递减到整条路径留在闭正象限的事件。非退化 Brownian 在触及某个平面后会立即访问其另一侧，故“接触边界但随后始终不出界”的额外路径集合概率为零。固定终点在 $D$ 内，终点恰好触壁也不产生差异。因此 $K_N$ 点态收敛到真正连续监测的 $K_\mu$，不是把有限网格检测当作精确吸收。

对每个分割写出 log-concavity 不等式后取极限，得到定理。严格正定噪声与凸域内部端点保证核为正。此论证对任意固定开凸域的 killed kernel 同样适用；后面的面密度结论还会使用面的平坦、凸性。证毕。

该证明与经典凸域 Dirichlet heat-flow log-concavity 一致。[2] 这里没有把 gauge 因子单独认作联合 log-concave；其 $\mu^\top\Sigma^{-1}(y-x)$ 含混合项，直接凭该因子不能完成上述联合结论。

## 3. 全体存活与指定触发面的首达密度

### 全体存活

$$
S(t;x,\mu)=\int_D K_\mu(t;x,y)\,dy
$$

通过凸域积分保留对 $(x,\mu)$ 的 log-concavity。因此右删失损失 $-\log S$ 为凸函数；分段仿射漂移仍适用。

### 正则开面上的概率通量

在 $\Gamma_j$ 的内部点，常系数严格抛物型 Dirichlet 问题具有局部边界正则性，$K=0$，所有沿面的切向一阶导数为零。前向方程的概率流为

$$
J=\mu K-\frac12\Sigma\nabla_yK.
$$

该面的外法向量是 $-e_j$，所以退出通量为

$$
q_j(t;x,z,\mu)
=\frac12e_j^\top\Sigma\nabla_yK
=\frac{\Sigma_{jj}}2\,\partial_{y_j}K(t;x,(z,0),\mu),
$$

其中 $z\in(0,\infty)^{n-1}$ 表示其他坐标。交叉协方差项没有被忽略：它们因对应切向导数在 Dirichlet 面上等于零而消失。相关性仍完整存在于 $K$ 内。

把法向导数写成

$$
q_j(t;x,z,\mu)
=\frac{\Sigma_{jj}}2
\lim_{\varepsilon\downarrow0}
\frac{K_\mu(t;x,(z,\varepsilon))}{\varepsilon}.
\tag{1}
$$

每个 $\varepsilon>0$ 的右侧近似是 log-concave 函数在仿射坐标切片上的限制，再乘正的参数无关常数。局部正则性使极限存在；逐点极限保留 log-concavity。所以 $q_j$ 对 $(x,z,\mu)$ 联合 log-concave。

### 为什么棱角和积分没有遗漏

本证明只在开面的正则点求导，没有假定整个 polyhedral boundary 都光滑。不同面同时触发的集合包含某对坐标同时为零。严格正定的二坐标扩散经过线性白化后，命中这个点的概率为零；有界时间上的固定漂移通过绝对连续换测度保留零概率。平面 Brownian 的点极性也可由环域命中概率

$$
\Pr_r(\tau_\varepsilon<\tau_R)
=\frac{\log(R/r)}{\log(R/\varepsilon)}
\longrightarrow0
$$

看出。有限个坐标对取并集仍为零，因此不会漏掉交棱上的退出原子。

局部 Green/概率流恒等式给出开面的时间和位置联合密度；这与经典 Brownian exit-density 的法向导数公式一致。[3] 该文对 cone 截面的光滑条件不能直接替代这里的高维棱角论证。将开面局部化后耗尽，使用上述零棱角质量，得到整个正象限的退出分解。

积分有限性还可独立控制：$D$ 包含在第 $j$ 个 halfspace 中，故其 killed kernel 不大于该 halfspace 的核；在共享平面上取正向法向差商，$q_j$ 也被 halfspace 的退出密度支配。把所有切向坐标积分后，上界就是第 $j$ 个一维边际的首达密度。因此固定 $t>0$ 的面密度有限。

### 定理 2

指定面的精确首达时间密度

$$
f_j(t;x,\mu)=
\int_{(0,\infty)^{n-1}}q_j(t;x,z,\mu)\,dz
$$

对 $(x,\mu)$ 联合 log-concave，故 $-\log f_j$ 为凸函数。证明先对面上法向导数取点态极限，再积分这个已定义的通量；**没有未经证明地把极限与整个无界面积分交换，也没有把 $S(t)-S(t+\varepsilon)$ 的差误认为 log-concave**。

固定分段漂移的 killed 核由第 2 节同一证明得到；最后时段的通量同样适用。于是每条记录的标记首达或全体右删失损失均凸，固定仿射参数化、非负样本加权和凸正则项保持凸性。严格凸性、可识别性和最小点存在还需额外条件，不能由“凸”一词自动得到。

## 4. 丢失面标签会破坏结论

无标记的精确首次退出密度是 $\sum_jf_j$。log-concave 函数的和一般不再 log-concave；“至少有一个神经元在窗内触发”的 bit 概率 $1-S$ 也没有上述保证。

一个完全解析的反例已经出现在独立二维这个特殊情形。取 $\Sigma=I_2$、$\mu=0$、$t=1$，记

$$
s(u)=2\Phi(u)-1,\qquad
f(u)=u\phi(u).
$$

则

$$
f_1=f(x_1)s(x_2),\quad
f_2=s(x_1)f(x_2),\quad
S=s(x_1)s(x_2).
$$

取两个仿射参数点 $(1,9)$、$(9,1)$，中点为 $(5,5)$：

| 标签 | 两端相同的概率/密度 | 中点概率/密度 | NLL 中点减两端均值 |
|---|---:|---:|---:|
| 无标记精确 exit time | 0.24197072451914337 | 0.00001486718662393326 | **+9.697415480309262** |
| 窗内任一触发 bit | 0.3173105078629141 | 0.000001146605958840281 | **+12.53082985507113** |
| 全体右删失 | 0.6826894921370859 | 0.9999988533940412 | −0.381713999695510 |

正的中点差直接违反凸性不等式。指定 face 1 或 face 2 的对应中点差均为 −8.701682623613746，与定理一致。完整 60 位精度重算见 [label_counterexample.py](label_counterexample.py) 及 [结果](label_counterexample_results.json)。

协方差固定也不可省略。一维、$x=t=1,\mu=0$，把方差 $v=\sigma^2$ 作为参数，首达 NLL 是

$$
\ell(v)=\tfrac12\log(2\pi v)+\frac1{2v},
\qquad \ell''(4)=-\frac1{64}<0.
$$

同一代码保存 $v=3.8,4.2$ 的明确中点违反值。非线性价格特征依赖未观测隐态时，也不符合仿射漂移假设；本仓 hidden_em 已有真实原价的负曲率反例。

## 5. 完整观测下的 drift gauge 和相关正规方程

此节比前面要求更强：每一段初态 $x$、存活末态 $y$，或首达面的编号、时间及其他全部末态坐标，都已观测；固定价格特征由这些过去记录构造。待优化的只有在段内保持常数、对权重仿射的漂移。

令 $Q=\Sigma^{-1}$。固定漂移的 Brownian 换测度给出

$$
K_\mu(t;x,y)
=\exp\!\left[
\mu^\top Q(y-x)-\tfrac12t\mu^\top Q\mu
\right]K_0(t;x,y).
\tag{2}
$$

在指定面上求法向导数时，微分指数产生的项乘 $K_0=0$ 消失。因此同一 gauge 精确适用于完整首达时间和退出位置密度：

$$
q_{\mu,j}(t;x,y)
=\exp\!\left[
\mu^\top Q(y-x)-\tfrac12t\mu^\top Q\mu
\right]q_{0,j}(t;x,y).
\tag{3}
$$

于是无论该段以已观测末态的存活结束，还是以已观测退出位置的首达结束，所有漂移相关损失都相同：

$$
\ell_{\rm drift}
=\tfrac12t\mu^\top Q\mu-\mu^\top Q\Delta,\qquad
\Delta=y-x.
\tag{4}
$$

右删失同时观测末态时，使用的是 $K$，不能再乘一次 $S$。如果没有观测末态，只能使用 $S$ 或 $f_j$，其参数相关积分不能被删去。

令全部网络漂移参数组成 $\theta$，第 $\ell$ 段

$$
\mu_\ell=M_\ell\theta+c_\ell.
$$

矩阵 $M_\ell$ 可以包含所有跨神经元连接的已知、保持不变的输入；例如在段开始观测全部状态后，由固定的原价 $A,L$ 计算输入。因这些状态已作为数据给定，求条件转移似然时它们不随新权重重新模拟，不需要 BPTT。加 $\lambda\|\theta\|^2/2$ 后的精确正规方程是

$$
\boxed{
\left(\sum_\ell t_\ell M_\ell^\top Q_\ell M_\ell+\lambda I\right)\hat\theta
=\sum_\ell M_\ell^\top Q_\ell
(\Delta_\ell-t_\ell c_\ell).
}
\tag{5}
$$

$\lambda>0$ 时矩阵正定，解唯一；无 ridge 时需相应 Gram 矩阵满秩。相关噪声使 $Q_\ell$ 有非对角项，因此一般必须联立求解所有参数，不能分别给每个神经元做独立回归。

这不是在隐层目标上偷偷提供监督后宣称消除了原问题：**完整状态遥测本来就是此定理的额外观测条件**。只有终端分类标签、未观测隐态、未知 covariance、可训练价格编码器或未知 reset 均不符合一次解条件。把当前网络自行生成的隐状态固定成伪观测，再求式 (5)，也不会自动最小化原来的终端分类损失；需要有来源明确的状态观测或另行证明的隐变量目标。第 2–3 节允许仿射初态共同优化的凸性，也不意味着式 (5) 对未知初态仍为一次二次解，因为 $K_0,q_0$ 还依赖初态。

## 6. Refractory 与活动集合变化

若只在活动集合 $A$ 上有随机电压演化，其噪声协方差是已知主子矩阵 $\Sigma_A$，仍严格正定；式 (5) 使用 $Q_A=(\Sigma_A)^{-1}$，而非把全矩阵的逆直接取相同子块。这两个操作一般不同。

必须在以下每个分段边界观察全部仍活动的状态：任一单元的首达、reset/进入 refractory、refractory 结束并重新加入、外源输入或保持特征改变。这样每段才有已知初末态、已知活动集合和保持常数的漂移输入。事件触发的段长作为已观测停止时间进入其完整 exit density，不是把它当作与参数独立生成的固定长度样本而丢掉退出条件。

reset 与 refractory 映射固定且已知，在相邻段之间按实际记录处理；$\Delta$ 使用该段 reset 前后的正确端点，不能把离散 reset 位移混入 Brownian 漂移。若多个 spike 被压成总计数、而跨单元状态在中间活动集合变化处未记录，一般不能用某个总 active time 和终端位移替代所有段的相关 block Gram。缺失中间状态时需要边际化或其他方法，本结论不覆盖。

此外，这里假设未活动单元没有另行观测相关的连续随机创新；若仍观测它们的噪声，则条件活动噪声应按实际联合观测模型处理，不能直接用上述主子矩阵。

## 7. 数值核验和计算范围

本目录的数值核验由 [协议](PROTOCOL.zh.md) 与 numerical.py 单独记录，采用真正连续吸收 wedge kernel、面 flux 与 drift gauge；有限网格 Monte Carlo 不作为精确首达密度。

一般相关矩阵的高维 orthant heat kernel 没有因此获得有限闭式。凸 NLL 不等于每次评估便宜。式 (5) 的完整观测估计不需要反复计算与漂移无关的 heat-kernel 因子，但获得完整遥测、精确生成数据、缺失状态边际化和高维 block solve 仍有成本。

数值方法也有独立限制：本轮一般相关 wedge 的初版普通径向 Gauss 积分在 $\rho=0.6$ 触发预定精度门失败，因为面 flux 在角点附近有非整数幂行为。旧结果保留；后续版本采用固定的径向变量变换处理角点。这类有限精度核验不替代上面的连续吸收证明，也不能从少量二维检查推出任意维度的数值稳定实现。

后续版本采用 $r=R u^4$ 及其 Jacobian，在相同节点预算和原门槛下完成 10/10 质量检查：核积分 coarse/refined 最大差为 $1.78\times10^{-15}$，独立零相关闭式差为 $7.22\times10^{-16}$，解析 score 与差分最大差为 $3.59\times10^{-11}$，Hessian 差为 $5.51\times10^{-11}$，被检查 Hessian 的最小特征值为 $0.1721$，时间导数与总 flux 误差为 $2.26\times10^{-10}$。首版失败源码和结果保留，不能把后续成功回写成首版通过。

显式径向尾界只控制相应概率/密度质量，尚未给出 score/Hessian 所需一阶、二阶端点矩的完整尾误差界。解析 moment 身份通过有限范围积分数值实现，有限 Bessel 级数也可能产生微小负项；它们有独立误差诊断，但不是全正数值核、全域数值鲁棒性或形式化证书。

## 原始来源

1. András Prékopa (1973), On logarithmic concave measures and functions, Acta Scientiarum Mathematicarum 34, 335–343. [作者保存的原文 PDF](https://rutcor.rutgers.edu/Prekopa/pdf/SCIENT2.pdf)。
2. Herm Jan Brascamp and Elliott H. Lieb (1976), On extensions of the Brunn–Minkowski and Prékopa–Leindler theorems, including inequalities for log concave functions, and with an application to the diffusion equation, Journal of Functional Analysis 22(4), 366–389. [原出版物](https://doi.org/10.1016/0022-1236(76)90004-5)。
3. Rodrigo Bañuelos and Dante DeBlassie (2006), The exit distribution for iterated Brownian motion in cones, Stochastic Processes and their Applications 116(1), 36–69. 本文仅引用其中关于普通 Brownian exit time/place 的 Theorem 1.3；不是采用 iterated Brownian 动力学。[作者原文 PDF](https://www.math.purdue.edu/~banuelos/Papers/ibm.pdf)。
4. Rodrigo Bañuelos and Robert G. Smits (1997), Brownian motion in cones, Probability Theory and Related Fields 108, 299–319. [DOI](https://doi.org/10.1007/s004400050111)。
5. Tristan Guillaume (2026), Survival Probabilities for Correlated Drifted Brownian Motions via Exit from Simplicial Cones, AppliedMath 6(3), 45. [官方全文](https://www.mdpi.com/2673-9909/6/3/45)，[DOI](https://doi.org/10.3390/appliedmath6030045)。不据此宣称本神经模型已获得其论文中的性能结果。
