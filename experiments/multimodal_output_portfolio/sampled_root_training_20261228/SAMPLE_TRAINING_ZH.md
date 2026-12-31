# R3：有限长轨迹上的 root CE 抽样训练

本目录推进“21 条停止路径精确枚举如何扩展到抽样训练”这一具体缺口。
交付包括条件明确的梯度原语、有限批次偏差与误差界，以及随机工作量的无偏替代。
它独立于实际 HCSN 计算图的接线资格；没有修改 E2、C2a/b/c 冻结源，没有声称自然全模态模型已完成长序列训练。

## 1. 目标与不可省略的条件

E2 的 `initial_state_hcsn_20261228/model.py` 最多两次细化后终止，完整路径为 `1+4+16=21`。
一般有限 H 时，该停止结构有 `sum_{k=0}^H 4^k` 条路径。
抽样可以避开路径求和的指数增长；风险权重、score 与路径导数的方差不会因此自动受控。

每次参数更新内部冻结 theta、正 eta、外部评分目标与输入 law mu。
xi 包括从固定、与 theta 无关的参考 law 抽取的输入及重参数化噪声；a 表示离散动作路径。
STOP 是采样离散动作时，可以用吸收态 PAD 补齐至固定有限 H；终止后不重复计入 actor 概率。
对几乎所有 xi，在 theta 的邻域内要求：

1. 合法离散路径集合固定，q_theta(a|xi) 在该集合上为正且归一化。
2. q_theta 与 C_theta 可微，且可以交换微分与积分/求和。一个足够的强条件是：逐路径映射在邻域内连续可微，下述成本、score 与路径导数界在整个邻域统一成立。也可另证局部绝对连续与可积差商支配，不能只检查一个 theta 点。
3. 成本在预先给定、与 theta 无关的 `[l,u]` 内；对每个坐标 j，`|D_j|<=B_D`、`|S_j|<=B_S`，其中

\[
D=\nabla_\theta C_\theta(a,\xi),\qquad S=\nabla_\theta\log q_\theta(a\mid\xi).
\]

D 与 S 都是在固定已采样离散动作和参考噪声后，对全部连续依赖取总导数。
S 包括 actor 经 theta-dependent state 的依赖；未重参数化而又随 theta 改变的世界转移密度也要计入相应 score。
已经重参数化的随机量通过路径导数处理，不能重复加同一密度的 score。本原语不自动验证这些外部条件。
本节写出的 q 是离散路径的条件概率。若世界转移含未重参数化的连续变量，
须改成相对于共同参考测度的完整联合路径密度，另验 Radon–Nikodym/支配及微分交换条件；
不能仅在离散 q 的公式旁附加一项 score 就宣称已经覆盖连续世界 law。

**保留反例。** xi 在 `(0,1)` 均匀分布，q=1，C_theta(xi)=1{xi<theta}。
成本有界，D=0 几乎处处，S=0，但

\[
\partial_\theta\frac{\log\mathbb E e^{\eta C_\theta}}\eta
=\frac{e^\eta-1}{\eta[1+\theta(e^\eta-1)]}>0.
\]

移动边界贡献不能由零的点态导数代替。theta-dependent hard mask、确定性阈值 STOP、碰撞/重置时刻或非光滑评分，
需要另外的事件导数、转移 score 或适用性证明。状态始终留在有界盒中不能替代这些条件。

## 2. 全 root 目标的梯度

以下是固定 eta 的 entropic 子 profile，不是任意 NDU/BSDE 自动退化成的通用目标。
使用固定 anchor l，定义

\[
W=e^{\eta(C-l)}\in[1,R],\quad R=e^{\eta(u-l)},\qquad
Z=\mathbb E_{\xi,a}W,\quad L=l+\eta^{-1}\log Z.
\]

L 是需最小化的风险成本；若 root utility 为 −L，梯度也取负。
输入、噪声和路径使用同一个外层指数矩，而不是先对每个输入取 log 再平均。
由微分交换条件及乘积法则，

\[
\nabla Z=\mathbb E[W(\eta D+S)],\qquad
g:=\nabla L=\frac{\mathbb E[Wh]}{\mathbb E W},\qquad h=D+S/\eta.
\]

一般 score/pathwise 分解参见 [Schulman 等，NeurIPS 2015，一手论文](https://proceedings.neurips.cc/paper/2015/file/de03beffeed9da5f3639a621bcab5dd4-Paper.pdf)。
这里的 root 比值和后续界直接推导，引用不证明当前模型已满足条件。

在当前 theta 下抽取 n 个新鲜 iid 完整样本 `(xi_i,a_i)`：

\[
\widehat Z=\frac1n\sum_i W_i,\quad
\widehat{\nabla Z}=\frac1n\sum_i W_i(\eta D_i+S_i),\quad
\widehat g=\frac{\sum_i W_i h_i}{\sum_i W_i}.
\]

前两项分别对 Z 和其梯度无偏；第三项通常有有限 n 偏差。
n=1 时 `E g_hat=E D`，因为 `E S=0`，这一般不等于 g。
`log(Z_hat)/eta` 本身由 Jensen 给出向下偏差；后文 RR 只给无偏梯度替代，没有构造无偏 loss。

只对采样后的 `logmeanexp(eta*C)` 自动微分会遗漏 S。
一个仅用于取得所述一阶梯度的 surrogate 是

\[
\mathcal S_{\rm root}=\sum_i\operatorname{stopgrad}\!\left(\frac{W_i}{\sum_j W_j}\right)
\left(C_i+\frac{\log q_\theta(a_i\mid\xi_i)}\eta\right).
\]

归一化权重须 detach，actor 的连续状态输入不能为省事 detach。
surrogate 数值不是风险成本；日志应单独报告 root logmeanexp。
对分区梯度可用 `mean(W + stopgrad(W)*logq)`。
这些一阶构造不能直接重复 detach 后声称高阶导数也无偏。

## 3. 固定批次的条件性误差与偏差

参数维度为 d，`B=B_D+B_S/eta`，故每个 `h_j` 在 `[-B,B]` 内。记 `N_j=E[W h_j]`。
给定更新前历史，theta、n、界与 delta 已确定，本批 n 条轨迹条件 iid 且 on-policy。定义

\[
\epsilon_N=RB\sqrt{2\log(4d/\delta)/n},\qquad
\epsilon_Z=(R-1)\sqrt{\log(4/\delta)/(2n)}.
\]

**定理 1。** 条件概率至少 `1-delta` 时，同时对全部坐标有

\[
\|\widehat g-g\|_\infty\le
\min\left\{2B,\frac{\epsilon_N+B\epsilon_Z}{\widehat Z}\right\}.
\]

**证明。** `W h_j` 的范围宽至多 `2RB`，W 的范围宽为 `R-1`。
Hoeffding 双尾界给各坐标失败概率至多 `delta/(2d)`，分母至多 `delta/2`；union bound 给同一事件。
利用恒等式

\[
\widehat g_j-g_j=\frac{\widehat N_j-N_j+g_j(Z-\widehat Z)}{\widehat Z}
\]

以及 `|g_j|<=B`、`Z_hat>=1` 得第二项；两者同属 `[-B,B]` 给第一项。
不要求本批的分子和分母相互独立。

**定理 2。** 每个坐标满足保守偏差界

\[
|\mathbb E\widehat g_j-g_j|\le
\min\left\{2B,\frac{RB(R-1)}{nZ}\right\}.
\]

**证明。** 设 `A_hat=N_hat_j-g_j*Z_hat`，则 `E A_hat=0`，且

\[
\mathbb E\widehat g_j-g_j=-\mathbb E\frac{\widehat A(\widehat Z-Z)}{Z\widehat Z}.
\]

由 `Z_hat>=1` 和 Cauchy–Schwarz，绝对值至多
`sqrt(Var[W(h_j-g_j)] Var[W])/(nZ)`。
再用 `|W(h_j-g_j)|<=2RB` 与 `Var W<=(R-1)^2/4` 即得保守常数。
R=1 时分母恒定、偏差为零；B=0 时整个估计精确为零。

这些界可能极松，不能把巨大但正确的界写成有效训练精度保证。
新鲜更新可预先分配可预测的 delta_t，令 `sum delta_t<=delta_total`，以 union bound 控制全部声明更新。
同批选出的 theta、看完本批后决定 n、旧 policy replay 或非独立数据不能直接套本定理。
输入 law 必须是声明的 mu；固定分层输入数、加权抽样或 off-policy 数据须改写估计与范围界。

### 固定 score baseline 的范围推论

令 b 在本批采样前固定，梯度构造中将它 detach，使用分子
`mean(W*D+(W-b)*S/eta)`。因为 `E S=0`，其总体期望仍为 N。
定义 `h_b=D+(1-b/W)*S/eta`，该分子就是 `mean(W*h_b)`。
因此定理 1、2 可原样使用，只需把 B 换成

\[
B_b=B_D+\max\{|1-b|,|1-b/R|\}\,B_S/\eta.
\]

证明只需注意 `|1-b/W|` 在 `[1,R]` 上的最大值位于端点。
特别地，b=1 时

\[
B_1=B_D+(1-1/R)B_S/\eta\le B_D+(u-l)B_S.
\]

这消除了原始范围界中 score/eta 在小 eta 时的发散，但不消除有限 n 比值偏差。
此时 h_1 在 eta 趋零时趋于 `D+(C-l)*S`，对应正确的风险中性 score/pathwise 公式。
上文 n=1 的 `E g_hat=E D` 只针对没有 baseline 的原始比值。
本次冻结的通用数值实验未启用该 baseline；它的实际 HCSN 接线效果须由相应独立资格验证。

## 4. 无偏替代及代价

### 4.1 直接优化指数矩

eta、anchor、目标和输入 law 固定时，在同一可行参数集上，log 严格单调，最小化 Z 与最小化 L 的极小点集合相同。
二者梯度相差正标量 `eta*Z`。可以直接用无偏的 `grad Z` 批次均值优化 Z，
避免为了优化而强行要求每一步 root 比值无偏。梯度尺度随 Z 变化，步长与数值范围仍须管理；
固定正 eta 下，也可使用 `grad Z/eta` 这一确定的正尺度，无需随机分母。
这不自动给非凸模型的收敛、泛化或部署增益保证。
若训练 eta、改变目标或将 anchor 当成随 theta 改变的目标组成部分，须重新推导。
分别外加相同正则项一般不保持等价，例如 `Z+lambda*Omega(theta)` 与 `L+lambda*Omega(theta)` 是不同目标。
相同 weight decay 超参数也不保证优化动态等价。需要正则时，应先明确完整目标并重新转换，而不能直接沿用裸 Z/L 的结论。

### 4.2 随机截断 reciprocal-series

若需要 g 本身的无偏估计，令采样前固定的有限 `c>=R`，取独立权重流 W_1,W_2,...，
记 `U_i=1-W_i/c`、`r=1-1/c`、`alpha=E U_i`、`beta=E U_i^2`。
则 `0<=U_i<=r<1`。独立取随机深度 J，使 `P(J>=k)=rho^k`，其中 `beta<rho<1`。
定义空乘积为 1，

\[
T=\frac1c\sum_{k=0}^{J}\frac{\prod_{i=1}^kU_i}{\rho^k}.
\]

**定理 3。**

\[
\mathbb ET=\frac1Z,\qquad
\mathbb ET^2=\frac{1+\alpha}{c^2(1-\alpha)(1-\beta/\rho)}.
\]

**证明。** 非负项允许 Tonelli 交换求和与期望，一级矩为
`c^-1 sum alpha^k=1/[c(1-alpha)]=1/Z`。
二级矩中，对 `k<=l`，交叉项期望为 `(beta/rho)^k * alpha^(l-k)`。
对角项加两倍严格上三角项为
`c^-2 [1+2 alpha/(1-alpha)]/[1-beta/rho]`，即所列公式。

再取与 J 和全部 U 流独立的 m 条轨迹，令 `A_bar=(1/m) sum W_i h_i`，
则 `G=A_bar*T` 对 g 无偏。每个坐标的精确二阶矩为

\[
\mathbb E G_j^2=\left[(\mathbb E Wh_j)^2+
\frac{\operatorname{Var}(Wh_j)}m\right]\mathbb ET^2.
\]

实现不提前结束零乘积时，期望轨迹数恰为 `m+rho/(1-rho)`。
本实现默认 `rho=(1+r^2)/2`，只依赖预先声明的界，保证 `rho>r^2>=beta`，且

\[
\mathbb ET^2\le1+r^2<2,\qquad
1+\frac\rho{1-\rho}=\frac{2c^2}{2c-1}.
\]

右式针对 m=1。该二阶矩上界由定理 3 中 `alpha<=r`、`beta<=r^2` 直接代入得出。
工作量是几何尾、无限支持、几乎必然有限；固定硬时限下不能承诺仍执行同一无偏估计。
R 很大时，期望工作量可很大，梯度二阶矩还含 Wh 的大小。这没有解决长序列风险方差问题。
随机截断去偏已有一般文献，可参见
[Rhee 与 Glynn 2015，作者公开的一手论文](https://web.stanford.edu/~glynn/papers/2015/RheeG15.pdf)。
本节正权重 reciprocal 公式及二阶矩已独立证明。

### 4.3 硬截止须保留偏差

将同一个 J 改成 `min(J,K)` 后，

\[
\mathbb ET_K=\frac{1-\alpha^{K+1}}Z,\qquad
\mathbb E G_K=g(1-\alpha^{K+1}),\qquad
\operatorname{Bias}(G_K)=-g\alpha^{K+1}.
\]

期望轨迹数为 `m+sum_{k=1}^K rho^k`。
这只描述明确的 min 截断，不能用于超时后丢弃、重抽或只汇总已完成任务的样本选择。
数值拒绝也不能删掉后重抽，再沿用实数无偏结论。

## 5. 接入 Hepta/HCSN 的要求

每条样本先从固定输入 law 抽取上下文，再得到 encoder 初态，沿实际 sampled actor 路径执行。
保留所选动作的 log probability、STOP 前连续状态链和评分所需末端输出。
在统一批次上做 root 聚合，不能先在各输入内归一化风险权重再平均。
NumPy 参考接口接收 `[n,d]` 的导数数组，仅用于小维资格验证。
实际 autograd 可对加权标量 surrogate 一次反传，不必显式存储 n 份完整参数梯度；
轨迹 activation、checkpoint/recomputation 及实际 nH 计算成本仍须单独计量。

HCSN 一个 sample-and-hold 区间可用精确 affine 更新；但 rates/时长由 joint prestate 产生时，
不能忽略反馈导数。`s_next=A_theta(s)*s+b_theta(s)` 的总导数包括

\[
D s_{\rm next}=A D s+
\left(\partial_\theta A+\partial_s A\,D s\right)s+
\partial_\theta b+\partial_s b\,D s.
\]

encoder、cell dynamics、actor、decoder 参数依赖均要保留。
只训练 actor 与同时更新 world-generator 是不同范围。
后者若改变条件 kernel，既有 C2 row 计数不能自动沿用，须新 epoch 或另证参数族统一 law。
若仅在已完整覆盖、语义不变的有限状态中重选初态，mu 已知、条件 kernel 和目标不变，则可重算 root 聚合复用行数据。
抽样梯度结论不替代这种部署覆盖条件。

有界 state 不推出参数 Jacobian 乘积有界，也不自动给统一 B_D/B_S。
score 通常随 H 累加；未归一化成本的范围随 H 增长时，R 可能随 H 指数增长。
仍须测量或约束 Jacobian、评分范围与 score，并设计有效的 credit assignment。
预先固定、独立 pilot 或适当 prefix-measurable 的 score baseline 可利用条件 score 均值为零来降方差。
直接代入同批任意拟合的 baseline 不自动保持无偏；固定 baseline 也不消除 SN 比值的有限 n 偏差。
eta=0 另用风险中性公式 `E[D+C*S]`，不属于本数值 API。

本目录提供通用统计层。`initial_state_hcsn_sampling_20261228` 的实际计算图采样、
H=2 精确图对照与更长 H 的因果资格属于另一个独立交付，必须按该目录的实际资格结果判断，不能用这里的 toy 代替。

## 6. 独立小实验与反证能力

`BernoulliSequence` 是两个固定输入 context、条件独立二分支动作的资格模型，不是自然媒体 decoder。
输入概率固定为 `.3,.7`；H 取 4、64、256，theta=.4、eta=1.5。
成本是 H 步动作成本的平均，全局 C 在 `[0,1]`，`B_D=.125`、`B_S=H`。
用二项计数产生精确充分统计量，没有调用 `2^H` 条路径或 H 次自然 decoder。
单步闭式分区函数给独立 root oracle；n=2 偏差只在 `2(H+1)` 个计数原子上求和。

本地实际结果如下，完整数据见 `results_local.json`：

| H | 真 root 梯度 | n=1 估计的精确期望 | n=2 估计的精确期望 | 遗漏 score 的总体梯度 |
|---:|---:|---:|---:|---:|
| 4 | .037591715 | -.027496675 | .005576968 | -.035204134 |
| 64 | .043446464 | -.027496675 | .008145854 | -.030582969 |
| 256 | .043740981 | -.027496675 | .008275745 | -.030347657 |

有限批次比值偏差和遗漏 score 都可能改变训练方向。
H=64 的全 root loss 为 .497870216，平均 conditional root loss 为 .495019878，两者不同。
三步反馈枚举测试另外把 theta-dependent 初态和 actor 状态链全部回传；
总导数与有限差分一致，detach actor 的 state derivative 则不一致。

每个 H/批次条件保留 512 次重复，批次为 1、8、64、512、4096，共 15 个条件。
批次 4096 时，梯度标准差从 H=4 的 .00831 增至 H=64 的 .03602、H=256 的 .07766。
对应平均理论误差界为 .378、5.837、23.303，明显保守。
全部条件观察到零次所列界的违例；每批 delta=.05 不是全部模拟共同的 .05 保证，有限模拟也不代替证明。
原始均值、误差、Monte Carlo 标准误及全部条件均保留。

RR 每个条件运行 8192 次，不筛选种子或删掉估计：

| 分子样本 m | 硬截止 K | 梯度精确期望 | 实际均值 | Monte Carlo 标准误 | 实际平均轨迹数 |
|---:|---:|---:|---:|---:|---:|
| 1 | 无 | .043446464 | .025965804 | .028205870 | 5.1089 |
| 8 | 无 | .043446464 | .050467312 | .009960997 | 12.0165 |
| 8 | 2 | .037009716 | .045600798 | .008410257 | 9.4386 |

无截止 m=1 的精确标准差为 2.54999，实际 2.55290；m=8 精确 .90166，实际 .90157。
方差代价真实保留。硬截止的精确偏差约为 −.00643675；一次模拟均值在真值之上，
不推翻该期望偏差，也不能据此声称去偏。独立的两原子有限深度全枚举另验 reciprocal 的一级、二级矩。

保留 4 个固定种子的 60 步 toy 优化，每步新鲜 2048 样本，步长 .5、theta 投影到 `[-3,3]`。
完整 score+pathwise 的末端真实 root loss 在 .08764 至 .09911；各运行仍有 2、0、1、4 次真实 loss 上升。
遗漏 score 的消融末端约 .51481，高于初值 .49787，每次运行有 59 次上升。
没有择优 checkpoint，全部更新轨迹写入结果。这是资格模型的机制证据，不是自然大模型训练成效。

### 实际 Colab 复核与跨环境差异

相同 v2 冻结源码及 runner 已在 Colab 实际执行，8 项测试及完整实验均 exit 0，资格耗时 10.9726 秒。
原始云端结果另存 results_colab.json，local 与云端没有互相覆盖。
本地 Python 3.12.16 / NumPy 2.3.5，Colab Python 3.13.18 / NumPy 2.4.6。

固定 theta 的 SN/RR 条件有 224 个浮点字段不同，全部通过 rtol=atol=2e-12 的 math.isclose 检查：
abs(a-b)<=max(2e-12*max(abs(a),abs(b)),2e-12)。
最大绝对差为 9.094947e-12，不是每项绝对差都小于 2e-12。
自适应训练有 488 个不同字段，其中 355 个未通过该检查；gradient trace 最大绝对差约 .1756873。
这不是逐比特一致的复现。初始微差随迭代放大的现象与参数依赖采样机制相容，
但本轮未隔离具体软件/硬件成因，不把推测当成唯一的已验证原因。

完整梯度 seed 281311 的末端真实 loss：local .08883934，Colab .08900763；
seed 281314：local .09911438，Colab .09012087。
另外两个完整梯度运行都到同一投影边界，末端 .08763633；
遗漏 score 消融仍约 .514809，单步上升次数两端均为 59。
定性机制结论在这两次运行中一致，不代表任意环境、种子或自然任务都如此。
完整字段差异、末端值和版本列于 cloud_comparison.json，图读取实际 Colab 结果。


## 7. 数值范围、复现与未闭合范围

统计定理是实数结论；F64 入口接受 `eta>=1e-6`、`eta*(u-l)<=30`，
检查样本范围、score/路径导数界，以及不可表示的指数增量、随机级数和全部返回值。
这些检查不验证全局 bounds，也没有有向舍入保证。
理论无偏不等于有限精度逐比特无偏；数值异常须暴露，不能静默换目标或筛选成功样本。
独立审阅发现过未检查返回的 `eta*numerator` 溢出；最终版本增加统一返回值检查和回归反例。
随后根复核发现 reciprocal 矩 helper 在极大 c 下会因 `c*c` 溢出返回零。
新版本拒绝不能表示 `r=1-1/c<1` 或 `c*c` 的范围，并检查矩满足 `alpha<=r`、`alpha^2<=beta<=r*alpha`。
该可行性检查以输入浮点数代表的精确有理数进行；边界附近舍入后的不一致矩可能被明确拒绝。
输出公式仍为 F64，所有返回矩须有限且保持应有的正性；这不是整体有向舍入保证。
修复后重新冻结、重跑完整测试与实验，旧版本结果保留，不重标旧 hash。

复现命令：

    python -m unittest -v test_sampled_root.py
    python experiment.py

测试包括小路径独立枚举、有限差分、反馈 state-chain score、单样本反向偏差、完整 root 聚合、
reciprocal 小支持一级/二级矩、明确硬截止、不可交换微分的反例和数值域拒绝。
实验写 `results.json`；冻结副本为 `results_local.json`，不会被复现覆盖。

仍需完成的范围包括真实 HCSN autograd 接线资格、全局范围和导数控制、固定自然数据评分、
长序列方差及计算预算控制、随机工作量运行协议，以及模型 law 更新后的部署覆盖。
本目录闭合“无法枚举全路径就没有明确定义的 root 训练原语”这一缺口；不将这些后续范围宣布完成。
