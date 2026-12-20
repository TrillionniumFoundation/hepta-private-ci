# 原始仿射 NDU：精确最优输出组合与生成器 / encoder 训练的连接

日期：2026-12-20。本文只讨论明确定义的有限模型；没有修改生产 Rust、启动模型训练或改变已冻结的原生测试门。

## 0. 已有工作与本次增量

本仓库并非没有相关结论：

- [DYNAMIC_PORTFOLIO_ZH.md §7](../conditional_bridge_20261219/DYNAMIC_PORTFOLIO_ZH.md) 已指出，有限政策的唯一活跃分支可用于局部梯度，切换点需要方向导数。
- [AFFINE_NDU_FORMATION_ZH.md §4–5](../conditional_bridge_20261219/AFFINE_NDU_FORMATION_ZH.md) 已给出原仿射目标在固定随机政策下的联合核、费用、偏好状态与 encoder 梯度。
- [discrete_recursive_20261220/THEORY_ZH.md §7](../conditional_bridge_20261219/discrete_recursive_20261220/THEORY_ZH.md) 已给出局部严格活动分支上的一般递归伴随；[凸 readout 推导](../convex_readout/THEORY_ZH.md) 则对另一种内层问题使用了包络定理。

本次补齐的是：**固定有限状态、动作、时域和合法菜单时，原始仿射 NDU 的精确内层最优值怎样连接外层网络参数训练；特别是并列最优、零概率和近似内层求解时能说什么。** 这属于经典有限最大值 / Danskin 原理的项目特化，不是新数学首创。下面提供自含证明，不以“可对一个已选分支反传”代替最优值梯度的条件。

## 1. 固定什么，训练什么

### 1.1 原目标与有限坐标

按[原稿固定摘录](../continuation_theory/NDU_MAIN_REPAIRED_EXCERPT.tex)，记网络参数为 \(\theta\)，偏好形成动作另记为 \(\nu\)，时间折扣率为 \(\delta\)，避免同名：

\[
g=r-\delta y,\qquad r=f_{\rm flow}-\lambda\mathcal L,\qquad g_z=0.
\tag{A1}
\]

固定控制时，它对应含前向偏好状态的折扣期望。它没有指数矩风险倾斜、随机归一化分母或一般 \(Z\)-driver 的噪声基底条件。

本节作以下明确假设：

1. 参数 \(\theta\) 位于开集 \(U\subset\mathbb R^d\)。决策层数 \(H<\infty\)，每层状态集 \(S_k\)、非空动作菜单 \(A_k(s)\)、联合结果标签集 \(E_{ksa}\) 都有限且在 \(U\) 内固定。动作可以是生成、精修、形成偏好、选择已形成的输出组合或停止。
2. 每个结果标签 \(e\) 到下一状态的索引 \(T_{ksa}(e)\) 固定。标签可记录完整的联合输出事件、失败、费用和耗时；不要求多模态结果相互独立。连续 encoder / 偏好特征可以是这些固定历史标签上的可微函数，但不能悄悄把参数相关的分箱结果当作固定状态索引。
3. \(p_\theta(e\mid k,s,a)\ge0\)、\(\sum_e p_\theta(e\mid k,s,a)=1\)。概率、净运行收益 \(R_\theta(k,s,a,e)\) 和终值 \(G_\theta(s)\) 在 \(U\) 上有限且 \(C^1\)。允许标签在某个参数点概率为零；其后继值仍须有有限、定义完备的延拓。这里固定的是共同结果标签集，而不是要求每个标签始终严格正概率。
4. 时钟、折扣率、收费时点、硬预算转移和合法菜单在本次梯度邻域内固定。每个潜在结果都满足已声明的逐路径硬预算 / 期限合同；不是只满足平均预算。初始任务分布 \(\mu\) 固定，不允许通过改变任务权重避开困难输入。
5. 状态对声明的联合核充分；如果使用完整有限历史，可直接把历史作为状态。只有给定压缩 encoder 而没有状态充分性合同，不能把其状态表当作真实世界的精确 Markov 模型。
6. 内层策略类是这些固定菜单上的全部确定性、分层 Markov 策略。额外的跨轨迹期望约束、参数相关可行集、连续控制或受限神经 actor 类不自动包含在本定理中。

状态可以包含资源余额和已用时间，因而“菜单固定”不表示所有状态具有相同动作；它表示同一个状态标签的合法动作不随本次参数扰动跳变。若参数变化会使某个动作越过内存、期限或费用准入阈值，应缩小到菜单稳定的邻域，或另外处理移动可行集。

### 1.2 两种时间表示必须分清

一般有限仿射备份写为

\[
Q^\pi_{k,\theta}(s,a)
=\sum_{e\in E_{ksa}}p_\theta(e\mid k,s,a)
 \left[R_\theta(k,s,a,e)+\beta_{ksa,e}
 V^\pi_{k+1,\theta}(T_{ksa}(e))\right],
\tag{A2}
\]

其中固定的 \(0\le\beta_{ksa,e}\le1\)，\(R\) 以本步开始时的效用单位结算。若使用真实固定时长标签 \(\Delta_e\)，可取 \(\beta_e=e^{-\delta\Delta_e}\)，并让 \(R_e\) 是该区间内实际折扣运行收益。耗时分布可以随 \(\theta\) 变化，变化包含在联合概率 \(p_\theta\) 中；不能把随机耗时和输出拆开平均。

仓库已有的隐式 Euler 入口是它的一个**另行指定的离散 profile**。当前动作步长 \(h_{ksa}>0\)、\(\delta\ge0\) 固定时，

\[
y=\sum_e p_e v_e+h(r_\theta-\delta y)
 =\frac{\sum_e p_e v_e+h r_\theta}{1+h\delta},
\quad
\beta=\frac1{1+h\delta},\quad R_e=h\beta r_\theta.
\tag{A3}
\]

\((1+h\delta)^{-1}\) 不是 \(e^{-\delta h}\) 的精确等式。若还有开始即付的费用 \(c_\theta\)，应在 A3 外减去 \(c_\theta\)，等价于在 A2 中令 \(R_e=-c_\theta+h\beta r_\theta\)；不能把开始费用错误地也乘上本步 \(\beta\)。结束费用则按已声明的结束时点折扣。资源扣账与效用费用仍是不同量。

停止可通过吸收状态表示：实际停止 / 提交当步的 \(R\) 计入真实运行收益与费用，进入的吸收状态以 \(G\) 保存已锁定的终态价值；该终态价值不再同时加进 \(R\)。后续填充步只有一个空动作，收益为零、\(\beta=1\)，不再生成或收费。于是终值只乘截至实际停止的折扣，填充不会延后折扣时点，也不允许修改已锁定输出。

## 2. 固定策略可微，内层最优值是有限最大值

令 \(\Pi\) 为上述有限策略集。固定 \(\pi\in\Pi\) 时，

\[
V^\pi_{H,\theta}(s)=G_\theta(s),\qquad
V^\pi_{k,\theta}(s)=Q^\pi_{k,\theta}(s,\pi_k(s)),
\quad
J_\pi(\theta)=\sum_{s\in S_0}\mu(s)V^\pi_{0,\theta}(s).
\tag{A4}
\]

**命题 A。** 每个 \(J_\pi\) 为 \(C^1\)。有限 Bellman 递推

\[
V^*_{H,\theta}=G_\theta,\qquad
V^*_{k,\theta}(s)
=\max_{a\in A_k(s)}
 \sum_e p_\theta(e\mid k,s,a)
 [R_\theta(k,s,a,e)+\beta_{ksa,e}V^*_{k+1,\theta}(T_{ksa}(e))]
\tag{A5}
\]

实现

\[
J(\theta):=\sum_s\mu(s)V^*_{0,\theta}(s)
           =\max_{\pi\in\Pi}J_\pi(\theta).
\tag{A6}
\]

**证明。** 终值 \(C^1\)。固定策略的每层只做有限次可微函数的加法和乘法，逆序归纳得 A4 可微。对最优性，从 \(H\) 层开始：任意首动作后的策略价值不超过该后继的最优值，因为边权 \(p_e\beta_e\ge0\)。有限菜单取最大给出上界，再为每个状态选一个达到最大值的动作，接上后续的最优选择即可同时达到各状态的上界。初始固定分布加权即得 A6。

固定模型下对动作随机化不会改善 A5，因为随机首动作只是各动作价值的凸组合。这个结论不涵盖额外的外部质量期望约束；已有[仿射形成章](../conditional_bridge_20261219/AFFINE_NDU_FORMATION_ZH.md)说明了这种约束可能需要随机化。

因此本节的“精确最优输出组合”是给定有限联合核及固定策略类上的最优控制。它没有将连续配分权重、真实媒体空间或未知模型转移自动离散化，也没有证明任意神经 actor 都能实现这个策略表。

## 3. 包络结论：唯一分支、并列分支与训练方向

固定参数点 \(\theta_0\)，记

\[
I(\theta_0)=\{\pi\in\Pi:J_\pi(\theta_0)=J(\theta_0)\},
\qquad g_\pi=\nabla J_\pi(\theta_0).
\tag{A7}
\]

这里是完整策略对初始任务目标的活跃集合。一个不可达状态上的动作不同，也可能形成不同但等值的策略，所以“完整最优策略唯一”不是必要条件。

### 3.1 唯一最优策略的包络梯度

**命题 B。** 若 \(I(\theta_0)=\{\pi^*\}\)，则在 \(\theta_0\) 的某个邻域内仍由 \(\pi^*\) 唯一最优，且

\[
\nabla J(\theta_0)=\nabla J_{\pi^*}(\theta_0).
\tag{A8}
\]

**证明。** 策略集有限，唯一最优策略与每个其他分支之间有严格正值差。有限个连续差函数同时在足够小邻域保持正值，因此该邻域中 \(J=J_{\pi^*}\)。直接微分即可。

公式没有 \(\nabla_\theta\pi^*(\theta)\) 项。反传时固定的是已选动作索引；概率、encoder 特征、偏好动力学和实际收益仍然按其真实参数路径求导。

### 3.2 并列点的精确方向导数

方向导数采用 \(t\downarrow0\)：

\[
J'(\theta_0;d)
 =\lim_{t\downarrow0}\frac{J(\theta_0+t d)-J(\theta_0)}t.
\]

**命题 C。** 在上述有限 \(C^1\) 条件下，

\[
J(\theta_0+\eta)
=J(\theta_0)+\max_{\pi\in I(\theta_0)}g_\pi^\top\eta
  +o(\|\eta\|),
\qquad
J'(\theta_0;d)=\max_{\pi\in I(\theta_0)}g_\pi^\top d.
\tag{A9}
\]

**证明。** 非活跃分支在 \(\theta_0\) 具有严格值差；由有限性及连续性，它们在足够小邻域不会超过所有原活跃分支。每个活跃分支有展开
\(J_\pi(\theta_0+\eta)=J(\theta_0)+g_\pi^\top\eta+o_\pi(\|\eta\|)\)。
有限个余项的最大绝对值仍是 \(o(\|\eta\|)\)，取最大值得 A9。

由此，普通 Fréchet 梯度存在**当且仅当所有活跃分支梯度相同**。充分性由 A9；必要性是：如果 \(\max_\pi g_\pi^\top d\) 对所有 \(d\) 都等于某个线性形式 \(g^\top d\)，则每个 \(g_\pi^\top d\le g^\top d\) 对所有 \(d\) 成立，取 \(d=g_\pi-g\) 即得 \(g_\pi=g\)。并列策略不一定导致不可微；只知道有并列，也不能选择一个梯度并把它称作无条件的 \(\nabla J\)。

### 3.3 单个被选分支梯度能保证什么

取任意精确活跃策略 \(\bar\pi\)，令 \(g=\nabla J_{\bar\pi}(\theta_0)\)。

- 对任意方向 \(d\)，一般只有 \(J'(\theta_0;d)\ge g^\top d\)，未必相等。
- 若 \(g\ne0\)，开参数域内沿 \(+g\) 的足够小正步是严格上升：

\[
J(\theta_0+t g)
\ge J_{\bar\pi}(\theta_0+t g)
=J(\theta_0)+t\|g\|^2+o(t)>J(\theta_0).
\tag{A10}
\]

- A10 只是局部存在足够小步的结论。它不保证某个固定学习率、带噪声梯度、裁剪后 Adam 更新或大步跨菜单边界仍上升。
- \(g=0\) 不能证明没有上升方向。例如 \(J(x)=\max\{0,x\}\) 在零点若选常数分支，则返回零梯度，但 \(J'(0;1)=1\)。甚至所有活跃梯度都为零也不能证明最优，例如 \(\max\{0,x^2\}\) 在零点。

若使用 Clarke 记法，此有限 \(C^1\) 最大值满足

\[
\partial_C J(\theta_0)
=\operatorname{conv}\{g_\pi:\pi\in I(\theta_0)\}.
\tag{A11}
\]

这里也可直接核对：定义
\(J^\circ(\theta_0;d)=\limsup_{y\to\theta_0,t\downarrow0}[J(y+td)-J(y)]/t\)。
局部仍只需考虑原活跃分支。取在 \(y+td\) 最大的分支 \(\pi\)，有
\(J(y+td)-J(y)\le J_\pi(y+td)-J_\pi(y)\)；有限 \(C^1\) 导数的统一连续性给出上界 \(\max_I g_\pi^\top d\)。下界取 \(y=\theta_0\)，由 A9 得同一个值。按广义梯度的支持函数定义，这正是 A11 的有限凸包。它不意味着 \(J\) 全局凸或凹，也不赋予全局支持超平面保证。特别是 \(0\in\partial_C J\) 不是本最大化问题的充分最优条件。

### 3.4 近似内层解不能沿用精确包络保证

若实际策略仅满足
\(0\le J(\theta_0)-J_{\widehat\pi}(\theta_0)\le\varepsilon\)，固定它更新参数只能推出

\[
J(\theta')-J(\theta_0)
\ge J_{\widehat\pi}(\theta')-J_{\widehat\pi}(\theta_0)-\varepsilon.
\tag{A12}
\]

证明只需 \(J(\theta')\ge J_{\widehat\pi}(\theta')\)。很小的固定策略提升可能不足以超过 \(\varepsilon\)。

具体例子：\(J_1(x)=x\)，\(J_2(x)=-x-\varepsilon\)，在 \(x=0\) 错选第二分支的梯度为 \(-1\)。沿该方向走 \(0<t<\varepsilon/2\)，其自身值增加 \(t\)，但真实最优值变成 \(J(-t)=-t<J(0)\)。小的值误差也不能单独控制梯度误差。浮点并列容差、近似 critic 和未验证的 action gap 必须如实归入这个范围，不能直接称作精确活跃分支。

## 4. 一步导数与完整反向传播

### 4.1 原仿射一步，无需概率下界

固定动作和后继索引，对 A3 直接求导：

\[
\nabla_\theta y
=\frac{
 \sum_e p_e\nabla_\theta v_e+
 \sum_e v_e\nabla_\theta p_e+
 h\nabla_\theta r_\theta
}{1+h\delta}.
\tag{A13}
\]

三项分别是续接值、联合结果概率和净运行收益的导数。若 \(r_\theta=f_{\rm flow,\theta}-\lambda\mathcal L_\theta\) 且 \(\lambda\) 固定，其直接导数包含
\(\nabla f_{\rm flow,\theta}-\lambda\nabla\mathcal L_\theta\)。若运行收益本身是某个结果函数的期望，计算 \(\nabla r_\theta\) 时还必须保留该期望的概率导数。

仅改变当前 row 的 softmax logits \(\ell\)、将 \(r,v\) 暂时固定时，

\[
\left.\frac{\partial y}{\partial\ell_j}\right|_{r,v}
=\beta p_j\left(v_j-\sum_e p_ev_e\right).
\tag{A14}
\]

这只是当前概率通道的偏导。共享参数同时影响 \(r\)、后继值或 encoder 时，其余链式项必须另外保留。若已对完整有限求和直接微分，不再为同一分布变化另加一份 score 项。

由于 \(g_z=0\)，A13 不要求噪声基底、\(p_{\min}>0\) 或含 \(Z\) 扩展的单调性阈值。A3 对续接值的边权为 \(\beta p_e\ge0\)，row 和为 \(\beta\le1\)；有限时域反向归纳不要求严格压缩。

### 4.2 固定已选策略的反向占用

先在同一参数版本求出一个精确最优策略 \(\pi^*\)，然后固定其动作索引，用 A4 重新评价并求导。为一般 A2 写
\(C_{ksa,e}=R_\theta(k,s,a,e)+\beta_{ksa,e}V^{\pi^*}_{k+1,\theta}(T_{ksa}(e))\)。

初始化 \(\lambda_0(s)=\mu(s)\)，对每个当前已选动作 \(a=\pi^*_k(s)\)，累加

\[
\lambda_{k+1}(s')
\mathrel{+}=
\lambda_k(s)\sum_{e:T_{ksa}(e)=s'}p_e\beta_{ksa,e}.
\tag{A15}
\]

于是

\[
\begin{aligned}
\nabla J_{\pi^*}={}&
\sum_{s\in S_H}\lambda_H(s)\nabla G_\theta(s)\\
&+\sum_{k=0}^{H-1}\sum_{s\in S_k}\lambda_k(s)
  \sum_e\left[
       C_{ksa,e}\nabla p_e+p_e\nabla R_\theta(k,s,a,e)
  \right],
\qquad a=\pi^*_k(s).
\end{aligned}
\tag{A16}
\]

这里的 \(\nabla R,\nabla p,\nabla G\) 是固定状态 / 事件标签和固定策略索引下的完整参数导数；在这一局部求和内，续接 \(V\) 的导数已由 A15 向后传递，不能再加一次。若共享子状态有多个父节点，要累加所有 \(\lambda\)，不能覆盖。\(\lambda\) 是折扣占用，不通常是归一化概率。

**证明。** 对 A4 求导，逐边出现
\(C_e\nabla p_e+p_e\nabla R_e+p_e\beta_e\nabla V_{k+1}\)。
把最后一项按后继状态收集，恰好得到 A15；有限层展开至终端后得到 A16。

对隐式 Euler 特例，\(\sum_e\nabla p_e=0\)，A16 每个非终端节点的局部项简化为

\[
\lambda_k(s)\beta_{ksa}
\left[\sum_e V^{\pi^*}_{k+1,\theta}(T(e))\nabla p_e
      +h_{ksa}\nabla r_\theta(k,s,a)\right].
\tag{A17}
\]

如果初始分布确实是声明的可训练 \(\mu_\theta\)，还需加
\(\sum_s V^\pi_{0,\theta}(s)\nabla\mu_\theta(s)\)；本文的任务混合固定，因此该项为零。若让时长或折扣率直接随参数改变，还会出现折扣导数；同时必须重新审查菜单和预算稳定性，不能继续使用本文的“固定时钟”简化。

### 4.3 并列时可以精确算方向导数，不必枚举全部完整策略

对于 A3，在 \(\theta_0\) 先做精确 Bellman，记录每个状态的活跃动作集合
\(I_k(s)=\arg\max_a Q^*_k(s,a)\)。
给定方向 \(d\)，令 \(\dot G=d^\top\nabla G\)，\(\dot p=d^\top\nabla p\)，\(\dot r=d^\top\nabla r\)，再逆序计算

\[
\dot V_H(s)=\dot G(s),
\qquad
\dot V_k(s)
=\max_{a\in I_k(s)}
 \beta_{ksa}\left[
  \sum_ep_e\dot V_{k+1}(T(e))
 +\sum_e\dot p_e V^*_{k+1}(T(e))
 +h_{ksa}\dot r_{ksa}
 \right].
\tag{A18}
\]

则 \(J'(\theta_0;d)=\sum_s\mu(s)\dot V_0(s)\)。证明从终端沿固定方向归纳：后继已有一侧的一阶展开，有限乘积给出每个动作沿该方向的展开；非活跃动作的严格值差排除它们，有限活跃动作取最大即得 A18。这里不要求含 \(V^*\) 的动作值本身在并列处为 \(C^1\)。它只比较当前真正活跃的动作；不是把所有次优动作重新纳入方向选择。一般 A2 相应使用
\(\sum_e[\dot p_e C_e+p_e\dot R_e+p_e\beta_e\dot V_{k+1}]\)。

A18 计算一个给定方向的最优值变化；固定一个并列分支做 A16 计算的是该完整策略的梯度。二者回答的问题不同。并列时不应拿任意选中分支对相反方向的内积冒充 A18。

## 5. 零概率：直接概率导数与 score 表达的边界

在固定有限标签上，

\[
D\!\left(\sum_ep_ev_e\right)[d]
=\sum_e\left(Dp_e[d]\,v_e+p_eDv_e[d]\right)
\tag{A19}
\]

只使用有限乘积法则，没有除以 \(p_e\)。零概率标签不导致除零，也不需要人为加一个概率地板。

但有三个不同问题：

1. **开域内部。** 若 \(p_e\ge0\) 在开邻域内成立且 \(p_e(\theta_0)=0\)，则 \(\theta_0\) 是该概率的局部最小点，必有 \(\nabla p_e(\theta_0)=0\)。沿 \(d\) 和 \(-d\) 展开即可证明。因此该标签的一阶贡献在此确实为零；这不表示它永久不可能出现，例如 \(p(\theta)=\theta^2\) 会在二阶打开。
2. **参数域边界。** 若只允许 \(\theta\ge0\)，\(p_{\rm good}(\theta)=\theta\)、\(p_{\rm bad}=1-\theta\)，则零点的可行右导数为 1。取 A3 的 \(h=\delta=1,r=0,v_{\rm good}=1,v_{\rm bad}=0\)，有 \(y(\theta)=\theta/2\)，右导数为 \(1/2\)。不能因为当前 \(p_{\rm good}=0\) 就删除 \((Dp_{\rm good})v_{\rm good}\)。此时应使用可行方向；A10 的 \(+g\) 也不再自动可行。
3. **值未定义或移动菜单。** \(0\times\)“未定义的后继价值”不是 A19。若一个零质量后继缺少完备的状态、合法菜单或有限终值，又打算通过参数更新打开它，本节假设未满足。固定参数下可以跳过数值求值的零质量后继，不等于求导时可以删掉可能开启的结果标签。

边界例中，仅从当前分布抽样的普通 score 表达会丢失尚未出现的 good 标签：当前只抽到收益为零的 bad，样本 score 项为零，却不能表示真实右导数 \(1/2\)。因此“直接有限求和在零概率仍可求导”不等于“任意零支持采样器已有无偏 score 梯度”。

## 6. encoder 和生成器怎样实际接入

令固定原始输入 / 历史标签为 \(x\) 或 \(s\)，encoder 特征为 \(z_\psi(s)\)，generator 参数为 \(\omega\)，\(\theta=(\psi,\omega,\ldots)\)。例如联合核为

\[
p_\theta(e\mid k,s,a)=P_\omega(e\mid k,s,a,z_\psi(s)).
\]

则 encoder 概率通道满足

\[
\nabla_\psi p_\theta
=(D_\psi z_\psi(s))^\top\nabla_zP_\omega,
\tag{A20}
\]

并应再加任何明确存在的共享参数直接通道。收益、终值或偏好状态若也依赖同一特征，其导数进入 A16。若在固定事件路径上有连续特征递推
\(z_{k+1}=F_\theta(z_k,a_k,e_{k+1})\)，必须保留状态链式导数；大网络可用反向自动微分，不能以“固定已选动作”为理由冻结特征。离散输出 token / 媒体事件的参数影响由其概率律处理，不能对 token 编号凭空作路径微分。

一个可实施的训练接口是：

1. 固定本次任务混合、外部质量规则、收费 / 折扣时点、状态和动作标签、合法菜单、参数版本；取得这个版本下的联合核和可微局部量。
2. 在同一版本上精确解 A5，保留值、已选动作、真实并列及 action gap。内层精确最优性只针对该核。
3. 固定动作索引，按 A16 / A17 反传到 generator 与 encoder；并列时明确记录返回的是哪一个分支梯度，必要时用 A18 检查指定方向。
4. 更新参数后重新求核与策略。若要声称一次精确目标增益，使用实际新参数下的有限目标复核，或证明选定步长满足 A10 的局部条件；不把一次随机优化器更新直接标成增益证明。
5. 另行验证真实输出任务质量、实际资源消耗、模型版本和估计误差。表内目标改进不替代这些验证。

这里还有一个与 encoder 尤其相关的边界：若真实 controller 只能读取 \(z_\psi\)，而理论内层允许读取全部原始历史，后者可能是更大的策略类。encoder 压缩改变可区分的状态时，可实现策略类也可能随 \(\psi\) 变化；这不再是 A6 的固定 \(\Pi\)。必须证明表中政策可以经该 encoder 实现，或明确承认是在优化一个放宽模型。若 encoder 只改变一个不影响核、收益或可实现策略的标记，它也不会凭公式获得有效训练信号。

同样，允许网络直接改变自己的内部偏好评分，只能得到相应内部目标的梯度。它不能证明固定外部任务质量同步提高；已存在的偏好形成反例和外部评价合同仍须保留。本文没有把 entropic pilot 的训练数据或结果改称为这条原仿射路线的训练验证。

## 7. 一个两步精确例子

该例只是有限联合结果标签，不生成真实文字、图像、音频或视频。取 \(\theta\in(-2/5,2/5)\)，两步均用 A3，\(h=\delta=1\)，每步扣一个固定资源单位、预算为 2，全部动作一直合法。

根状态只有一个动作，确定性到达第二层，净运行费用率为
\(r_0=\theta/10-1/20\)。
第二层在两种输出组合方案 \(A,B\) 中选择。联合终态只有 good / bad，终值分别为 1 / 0：

\[
\begin{array}{c|cc}
 & p_{\rm good} & r_1\\ \hline
A & (1+\theta)/2 & \theta/4-1/10\\
B & (1-\theta)/2 & -\theta/4-1/10
\end{array}
\tag{A21}
\]

这些 \(r\) 在给定参数域内均为负，因此是非负费用率的负值。它们是事先声明的可微合成费用，不是训练中可任意改写的外部质量标准；收费按本例的隐式 Euler 运行项处理。

第二层分支值及根值为

\[
V_1^A=\frac15+\frac38\theta,\qquad
V_1^B=\frac15-\frac38\theta,
\]
\[
J_A=\frac{V_1^A+r_0}{2}
=\frac3{40}+\frac{19}{80}\theta,\qquad
J_B=\frac{V_1^B+r_0}{2}
=\frac3{40}-\frac{11}{80}\theta,
\]
\[
J(\theta)=\frac3{40}+\frac{\theta}{20}+\frac3{16}|\theta|.
\tag{A22}
\]

反传可以分项核对：根运行项贡献 \(1/20\)，第二层的概率项贡献 \(\pm1/8\)，第二层运行项贡献 \(\pm1/16\)，合计分别是 \(19/80\) 和 \(-11/80\)。遗漏任一概率或直接费用导数，或遗漏根层的折扣，都会得到不同结果。

在零点两个策略并列，

\[
J'(0;d)=\max\left\{\frac{19}{80}d,-\frac{11}{80}d\right\}.
\tag{A23}
\]

选择 A 分支反传得到 \(19/80\)。对方向 \(d=-1\)，它的内积是 \(-19/80\)，真实方向导数却为 \(11/80>0\)。所以不能用一个已选分支描述全部方向；但沿其自身正梯度方向仍严格上升。这个零点也是严格局部最小点，尽管零位于两个梯度的凸包中。

## 8. 本地精确核对与复现代码

本轮实际使用本地 Python 标准库 fractions.Fraction 对 A21–A23、零质量边界例和近似内层反例作了一次有界核对。命令返回 exit 0，所有有理数断言通过；没有模型、云端资源、Rust gate 或随机训练。这是代数与边界核验，不是训练收敛实验。

| 参数 / 方向 | 实际精确结果 |
| --- | --- |
| \(\theta=-1/4\) | \(J_A=1/64,\ J_B=J=7/64\) |
| \(\theta=0\) | \(J_A=J_B=J=3/40\) |
| \(\theta=1/4\) | \(J_A=J=43/320,\ J_B=13/320\) |
| 唯一分支处 \(\theta=-1/4,\ 1/4\) | 对称差商分别精确为 \(-11/80,\ 19/80\) |
| 并列处方向 \(d=-2,-1,0,1,2\) | 一侧差商分别为 \(11/40,\ 11/80,\ 0,\ 19/80,\ 19/40\) |
| 沿 A 梯度，步长乘子 \(1/1000\) | 最优值增加 \(361/6400000\) |
| 沿 B 梯度，同一步长乘子 | 最优值增加 \(121/6400000\) |
| 零质量边界例 | 可行右导数 \(1/2\) |
| 近似内层例，\(\varepsilon=1/100,\ t=1/1000\) | 真实最优值变化 \(-1/1000\) |

以下为本轮实际执行的 Python 主体，可直接以 Python 3 运行。其差商之所以与导数精确相等，是本例在相应方向上的分支是仿射函数；不能把这个事实推广到一般网络。

~~~python
from fractions import Fraction as F
import json


def branch(theta, sign):
    p = (1 + sign * theta) / 2
    rate_last = sign * theta / 4 - F(1, 10)
    value_last = (p + rate_last) / 2
    rate_first = theta / 10 - F(1, 20)
    return (value_last + rate_first) / 2


def grad(sign):
    return F(1, 20) + F(3 * sign, 16)


def optimal(theta):
    return max(branch(theta, sign) for sign in (1, -1))


step = F(1, 1000)
values = []
for theta in [F(-1, 4), F(0), F(1, 4)]:
    actual = [branch(theta, sign) for sign in (1, -1)]
    formula = [F(3, 40) + grad(sign) * theta for sign in (1, -1)]
    assert actual == formula
    assert optimal(theta) == F(3, 40) + theta / 20 + F(3, 16) * abs(theta)
    values.append({'theta': str(theta), 'J_A': str(actual[0]), 'J_B': str(actual[1]), 'J': str(max(actual))})

unique_derivatives = []
for theta, sign in [(F(-1, 4), -1), (F(1, 4), 1)]:
    difference = (optimal(theta + step) - optimal(theta - step)) / (2 * step)
    assert difference == grad(sign)
    unique_derivatives.append({'theta': str(theta), 'derivative': str(difference)})

tie_derivatives = []
for direction in [F(-2), F(-1), F(0), F(1), F(2)]:
    actual = (optimal(step * direction) - optimal(F(0))) / step
    expected = max(grad(sign) * direction for sign in (1, -1))
    assert actual == expected
    tie_derivatives.append({'direction': str(direction), 'derivative': str(actual)})

ascent = []
for sign in (1, -1):
    change = optimal(step * grad(sign)) - optimal(F(0))
    assert change == step * grad(sign) ** 2
    assert change > 0
    ascent.append({'branch': 'A' if sign == 1 else 'B', 'gradient': str(grad(sign)), 'step_multiplier': str(step), 'value_increase': str(change)})

zero_mass_right = (step / 2) / step
assert zero_mass_right == F(1, 2)
assert (max(F(0), step) - max(F(0), F(0))) / step == 1
approx_gap = F(1, 100)
assert max(-step, step - approx_gap) == -step
print(json.dumps({'arithmetic': 'fractions.Fraction exact rational', 'policy_values': values, 'unique_derivatives': unique_derivatives, 'tie_directional_derivatives': tie_derivatives, 'selected_branch_ascent': ascent, 'zero_mass_boundary_right_derivative': str(zero_mass_right), 'flat_active_branch_zero_gradient_still_has_positive_direction': True, 'approximate_branch_step_decreases_optimal_value': str(-step), 'all_assertions_passed': True}, ensure_ascii=False, indent=2))
~~~

## 9. 这项连接闭合到哪里

现已明确：给定固定有限联合核、固定合法菜单与可微参数化，精确内层策略选择可以和原始仿射 NDU 的外层 encoder / generator 训练连接；唯一分支、并列方向导数、单分支上升方向、零概率及近似内层误差各有清楚的公式与条件。不需要把一般 \(Z\)-driver 的全词表概率下界搬到原仿射模型。

仍未由此闭合的内容包括：真实多模态条件核及其导数的可靠估计、压缩状态充分性、真实 controller 的策略可实现性、动态菜单 / 实际资源边界、外部任务效用校准、连续极限，以及大网络参数的全局最优训练。数学内层精确求解和一次局部训练方向，不能替代这些实际合同。

## 来源与定位

- 原仿射目标：[仓库保存的 NDU 主稿摘录](../continuation_theory/NDU_MAIN_REPAIRED_EXCERPT.tex)，及[仿射 NDU 与联合生成形成推导](../conditional_bridge_20261219/AFFINE_NDU_FORMATION_ZH.md)。本文沿其原目标，不沿 entropic 替代目标。
- John M. Danskin, “The Theory of Max-Min, with Applications”, SIAM Journal on Applied Mathematics 14(4), 641–664, 1966，[出版社 DOI / 摘要](https://doi.org/10.1137/0114053)。本轮核对书目信息与摘要，未声称获取该付费全文。
- Pierre Bernhard and Alain Rapaport, “On a Theorem of Danskin with an Application to a Theorem of von Neumann–Sion”, Nonlinear Analysis 24(8), 1163–1181, 1995，[作者机构公开全文](https://www-sop.inria.fr/members/Pierre.Bernhard/publications/berrap95.pdf)。其 §1–2 提供最大值方向导数及唯一分支推论的经典背景；本文有限情形的证明在 §2–5 自含给出。
