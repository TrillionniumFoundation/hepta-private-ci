# 固定 eta 的 NDU 训练：指数矩目标与可验证更新

固定正 eta 且满足完整路径指数矩等价条件时，可以直接最小化指数矩来训练，保留与最大化全局 entropic CE 相同的最优参数，同时避开小批量自归一化比值的有限样本偏差。下面给出完整梯度、期望下降条件和独立评价办法；另预先保存一个两结果的精确有理数检查源码。真实联合概率律与参数导数仍须由模型提供。

# 1. 与递归 NDU 的对应范围

设每个完整合法生成程序保留所有输入获取、生成、费用、失败、停止与最终联合 assessment，且每层使用同一个正 eta。按已复核的同 eta tower 推导，根效用可化成完整轨迹上的指数矩。这里使用这一限定 profile；Riccati 服务复合与一般隐藏偏好 NDU 的求值按各自算子保留。来源：[完整路径与全梯度推导](https://chatgpt.com/space/page_296d9e3bb1e48191912b3d25cc3edb6d)。

```math
M(\theta)=\mathbb E_{P_\theta}e^{-\eta R_\theta}>0,\qquad
J(\theta)=-\frac1\eta\log M(\theta).

```

若已声明真实总 reward 的共同有限下界 a，固定归一化 L(theta)=exp(eta*a)M(theta)。参数更新期间把 a 和 eta 视为外部固定常数。

```math
X_\theta(\omega)=e^{-\eta(R_\theta(\omega)-a)},\qquad
L(\theta)=\mathbb E_{P_\theta}X_\theta,\qquad
J(\theta)=a-\eta^{-1}\log L(\theta).

```

负对数严格递减，所以最小化 L 与最大化 J 有相同的参数排序和最优集合。对可微参数，grad J=−grad L/(eta L)，故驻点也相同。这个等价不自动使神经参数问题凸，也不取消风险和硬资源约束。

# 2. 不用随机分母的完整梯度

先取共同有限支持的可微程序，相关概率正；连续模型需要相应的合法重参数化或密度及极限交换条件。令 s_theta 为完整轨迹的 log probability score，dR_theta 是固定轨迹坐标下的 reward 总导数。

```math
\nabla L(\theta)=
\mathbb E_{P_\theta}\left[
X_\theta\{\nabla\log P_\theta-\eta\nabla R_\theta\}\right].

```

证明：对有限和 sum P_theta*X_theta 逐项求导，分别使用 grad P=P*s 与 grad X=−eta*X*grad R，合并即可。给定当前冻结参数，从正确完整轨迹分布取得独立样本时，上式括号内量的样本均值对 grad L 无偏；不需要在同一批样本中再估计一个随机分母。

若同一随机变化已经用固定基础噪声重参数化并进入状态/输出导数，就不能再为该变化完整重复加一遍 score。离散动作、停止和不可重参数化转移使用其真实 score 或合法边界处理；encoder、forward、decoder、费用及观测模型的依赖须按实际程序进入。

相反，把同一批数据的指数加权梯度和除以其指数权重总和，一般是有偏的比值估计。这并不妨碍其在额外条件下具有一致性；本节提供的是一个直接无偏的指数矩梯度，而不是把有偏比值默认为精确梯度。

# 3. Moment critic 的训练目标

只改变 actor 概率、固定给定历史和动作后的环境与 reward 时，设某个真实抽样位置为 h，动作 score 为 s_h(a)，并定义 T_h(a)=E[X_total|h,a]。这里的 X_total 指同一完整根 reward 的指数变量。

```math
\nabla L=\sum_h d_h\sum_a\alpha_\theta(a|h)s_h(a)T_h(a),
\qquad d_h=P_\theta(h\text{被访问}).

```

证明：完整轨迹 score 是实际抽样位置的 score 之和；先交换有限求和，再对到达 h 和其动作条件化即可。若过去 reward 已公开，可把对应指数因子提出，并使用剩余 moment critic；若过去 reward 仍与隐藏状态相关，就保留完整条件目标或相应风险加权 belief。起点只抽一次静态共享表的策略只产生那一次真实抽样的 score。

因此 critic 可以监督拟合公开历史条件下的正指数 moment。若使用 privileged 标签，它们用于构造同一公开条件目标，部署 actor 仍只读公开状态。近似 critic 的误差会造成 actor 梯度偏差；用独立批次拟合不会自动令 critic 精确。学习 encoder 或生成动力学时，还需要上一节的其他 law 与 reward 导数，仅这个 actor 公式不够。

# 4. 有方差时的期望改善条件

给定当前 theta，设新批次估计 ghat 条件无偏，且 E||ghat−grad L||²≤sigma²/n。假设 L 在所有可能更新所经过的可行线段上有 Hessian 范数上界 H，更新 theta_new=theta−alpha*ghat，且所有这些更新仍在已声明的可行参数域内。积分 Taylor 给出：

```math
\mathbb E[L(\theta_{\rm new})\mid\theta]
\le L(\theta)
-\alpha\|\nabla L\|^2
+\frac{H\alpha^2}{2}\left(\|\nabla L\|^2+\frac{\sigma^2}{n}\right)
=L(\theta)-d.

```

证明：逐次更新使用二阶余项上界，再取条件期望。线性项变成 −alpha||grad L||²；平方项的条件期望由无偏性分解为梯度平方加方差。所需 H 是真实指数矩目标在完整线段上的曲率，不能取另一个代理 loss 的 Hessian。

若 d>0 且 L−d>0，则由负对数的凸性和单调性进一步得到期望 CE 的下界：

```math
\mathbb E[J(\theta_{\rm new})\mid\theta]
\ge a-\eta^{-1}\log\mathbb E[L(\theta_{\rm new})\mid\theta]
\ge J(\theta)-\eta^{-1}\log(1-d/L(\theta)).

```

这是对训练随机性的期望结论，个别冻结候选可以变差。投影、截断、拒绝更新或自适应复用同一批数据会改变更新律，须重新分析，不能把上式原封套上。每输出风险仍按原物理概率律验收；它不由指数矩下降自动保证。

若真正的整个 reward 位于 [a,b]、score 范数≤S、reward 参数导数范数≤B，则单轨迹矩梯度范数≤S+eta B，提供一个有限二阶矩上界。高风险系数、低概率事件、参数边界和实际硬读出都可能使这些前件难以验证；未知量应保留未知。

# 5. 独立评价时可以直接比较矩

冻结候选与评估方案后，设完整 reward 的已知共同范围为 [a,b]，ell=exp[−eta(b−a)]。对 n 个独立完整 episode，X 位于 [ell,1]。令 Xbar 为样本均值。Hoeffding 界给出置信度至少 1−delta 的区间：

```math
r_n=(1-\ell)\sqrt{\frac{\log(2/\delta)}{2n}},\qquad
L_-=\max\{\ell,\bar X-r_n\},\quad
L_+=\min\{1,\bar X+r_n\},

```

```math
a-\eta^{-1}\log L_+\ \le J\le\
a-\eta^{-1}\log L_-.

```

这要求共同范围来自任务与完整失败合同，不能把已观察到的最小值和最大值当作总体支持。若数据用于选择候选或调整方法，以上固定候选区间需改为相应的同时控制或换用独立评价。

若每个独立评估单位内能合法地运行旧、新程序，保持各自正确边缘 law，且使用同一 a、eta，则可比较 D=X_old−X_new。D 的范围为 [−(1−ell),1−ell]，其均值下置信界为：

```math
\mathbb E D\ge
\bar D-(1-\ell)\sqrt{\frac{2\log(2/\delta)}n}.

```

右端为正就充分推出新程序的根 CE 更高。配对必须来自实际允许的共同输入或随机耦合，不制造未观察到的互斥动作输出。两个程序各自包含完整费用，评估开销也单独记录。各输出风险的置信判断及多候选选择另行控制。

# 6. 一个完整的精确反例与更新算例

取 eta=1，坏输出概率 p_theta=1/2+theta，theta∈[−1/8,1/8]，reward 为坏输出时 −log4、好输出时 0，a=−log4。于是 L=(1+3p)/4，theta=0 时 L=5/8、grad L=3/4、grad J=−6/5。

在 theta=0，一次坏样本给出 X*s=2，一次好样本给出 X*s=−1/2，两者各半，均值恰为 3/4。单样本自归一化 CE 梯度中的 X 会被约掉，变成 −s，其均值为 0，和真实 −6/5 不同。

固定 alpha=1/32 做一次矩梯度更新，两个可能结果分别为 theta=−1/16 与 theta=1/64，均在声明参数区间内。对应坏输出概率为 7/16、33/64，完整矩分别为 37/16、163/64。

```math
\mathbb E L_{\rm new}=\frac{311}{512},\qquad
L_0-\mathbb E L_{\rm new}=\frac9{512}
=\alpha(3/4)^2,
\qquad
\mathbb E M_{\rm new}=\frac{311}{128}<\frac52.

```

因此期望矩下降；两个新矩的乘积 6031/1024 小于原矩平方 25/4，也直接证明平均 conditional CE 提高。但第二种冻结更新的矩 163/64 大于原来的 5/2，CE 反而下降，且其错误概率 33/64 超过 1/2。

若验收要求是每个最终冻结候选在给定输入 law 下风险≤1/2，这个候选必须被单独处理。若任务把训练随机性也注册成部署根随机选择的一部分，则对应的是另一套完整程序与根风险口径，必须明确包含选择成本；不能在两种口径之间切换。

# 7. 预先固定的计算检查

检查源码只枚举上节两个可能结果，不抽随机样本、不拟合模型、不读数据、不调用 H。它将核对 32 项有理数恒等式和不等式，使用 BigInt 分数；不计算近似 log，CE 比较通过其严格单调关系及正矩乘积完成。

预定最多单次入口调用，64 位数学整数中间值，2,048 次受计数的二元整数运算、1,024 次 gcd 余数、40 项断言硬帽。源码在每次乘法、加减前预检位数，所有分母先查非零。异常保留已形成的值、分支、检查与实际工作计数。计数是源码 helper 的逻辑工作量，不是硬件指令或模型训练 FLOPs。

# 8. 实现所需的真实输入

训练器需要当前模型版本的合法完整轨迹、实际 propensity 或可重参数化噪声、固定外部 assessment、encoder/生成器/decoder 的正确参数路径，以及全部费用和失败。main 的冻结经验整数 counts 不会因自动微分而产生真实 grad p_theta。原 joint_entropic 的 tilted_weights 仍只提供固定 counts、reward、eta 下的 continuation 灵敏度。来源：[已读原生算子](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/66837aac10f5fd6a76637a49de41470673195461/codex-rs/hepta-bellman-operator/src/joint_entropic.rs)。

归一化下界 a 固定，数值实现还需防止指数下溢和梯度尺度问题。这里的统计和下降结论使用真实数学量；有限精度的误差要另外加入。本文不给未知自然模型填写梯度误差、曲率或风险置信界，也没有宣称新的全模型训练结果。
