# 风险递归中策略正则项的放置与可解接口

将全局 NDU 接入 RL 时，需要固定策略概率代价在递归中的位置。本文处理有限可行动作、固定风险参数的熵确定性等价特例，给出最优策略、精确次优差和一个不等价反例。这是既有风险与熵正则控制结构在本项目中的接口推导，不作数学首创声明，也不改变已冻结的 continuation 或三臂训练目标。

## 1. 条件价值和合法先验

固定含剩余预算与完成状态的节点 $s$，确定有限可行动作集合 $A(s)$。参考策略 $\pi_0(a\mid s)$ 在该集合上归一化且处处正，实际策略 $\pi$ 的支持集限制在其中。动作 $a$ 的随机后续效用为 $F_a$，定义

$$
Q_a=-\kappa^{-1}\log E[e^{-\kappa F_a}\mid s,a],\qquad\kappa>0.
$$

假定指数矩有限且严格为正，故 $Q_a$ 有限。在当前节点优化 $\pi$ 时，各动作的条件转移律与后续 continuation 固定，或后续已经取其最优值，因此 $Q$ 不额外依赖当前待选策略 $\pi$。若策略同时改变条件生成核，或当前与未来共享待更新参数，下面的局部最优策略不能直接当作整体参数最优解。风险参数 $\kappa$ 的单位是效用的倒数，温度 $\tau>0$ 的单位是效用。随机未来 $F_a$ 先取条件确定性等价，得到当前节点可测的 $Q_a$，再对动作求和。

截去非法动作后重新归一化 prior 是明确的目标选择；若保留原 prior 的未归一化合法质量，价值中会多出状态项。两种合同不能静默互换。路径预算、必需模态完成与停止条件继续由 $A(s)$ 限制，prior 和动作规则均绑定模型及任务版本。

## 2. 将路径对数概率代价放入确定性等价

在动作随机性积分之前，收取路径代价 $\tau\log(\pi_a/\pi_{0a})$，得到

$$
J_{\rm in}(\pi)=-\kappa^{-1}\log\sum_a
\pi_a^{1+\kappa\tau}\pi_{0a}^{-\kappa\tau}e^{-\kappa Q_a}.
$$

零概率项取连续延拓值零。令 $Z=\sum_a\pi_{0a}e^{Q_a/\tau}$、$q_a=\pi_{0a}e^{Q_a/\tau}/Z$、$r=1+\kappa\tau>1$。

**命题 1。** 任意合法策略均满足

$$
J_{\rm in}(\pi)=\tau\log Z-\tau D_r(\pi\Vert q),\qquad
D_r(\pi\Vert q)=\frac1{r-1}\log\sum_a\pi_a^r q_a^{1-r}.
$$

所以唯一最优策略是 $\pi^*=q$，最优值为 $\tau\log Z$，精确次优差为 $\tau D_r(\pi\Vert q)$。

**证明。** 由 $q_aZ=\pi_{0a}e^{Q_a/\tau}$，原对数内的和等于 $Z^{-\kappa\tau}\sum_a\pi_a^{1+\kappa\tau}q_a^{-\kappa\tau}$，代入即得恒等式。因为 $q_a>0$，严格凸函数 $u^r$ 的 Jensen 不等式给出

$$
\sum_a q_a(\pi_a/q_a)^r\ge(\sum_a\pi_a)^r=1.
$$

等号仅在全部比值相同、即 $\pi=q$ 时成立。证毕。

给定 $Q$ 时，风险参数从最优 softmax 的显式形式消失，不表示风险无效：$Q_a$ 本身依赖 $\kappa$、条件转移和后续策略，精确次优差的散度阶数也依赖 $\kappa\tau$。

## 3. 外置平均 KL 代价是不同的问题

另一种目标为

$$
J_{\rm out}(\pi)=-\kappa^{-1}\log\sum_a\pi_a e^{-\kappa Q_a}
-\tau\sum_a\pi_a\log(\pi_a/\pi_{0a}).
$$

它通常不由命题 1 的 $q$ 最大化。取两个动作，$\kappa\tau=1$、$Q=(0,\tau\log2)$、$\pi_0=(1/2,1/2)$，记 $p=\pi_2$。内置代价给出 $p=2/3$；外置目标的导数却为

$$
\frac{dJ_{\rm out}}{dp}=\frac\tau{2-p}-\tau\log\frac p{1-p},\qquad
\left.\frac{dJ_{\rm out}}{dp}\right|_{p=2/3}=\tau(3/4-\log2)>0.
$$

严格符号可由 $1/x$ 的严格凸性和 $[1,2]$ 上的梯形积分上界 $\log2<3/4$ 得出。所以该内点不是外置问题的驻点，无须数值优化或新增轨迹即可证明两种目标不等价。

当 $\kappa\to0$、$Q$ 有界且相应极限存在时，两种目标均退化为 $E_\pi Q-\tau\mathrm{KL}(\pi\Vert\pi_0)$。风险中性极限不能证明有限风险参数下两个目标相同。

## 4. 递归与学习接口

在固定有限时域和有界回报下，取 $V_T=G$，对合法动作先求

$$
Q_t(s,a)=-\kappa^{-1}\log E\!\left[
e^{-\kappa(r_t(s,a,S')+V_{t+1}(S'))}\mid s,a\right],
$$

再由命题 1 得 $V_t(s)=\tau\log\sum_a\pi_0(a\mid s)e^{Q_t(s,a)/\tau}$。这对应每一节点的路径对数概率代价进入同一风险递归，参考策略在当前节点固定。这里未引入折扣；若选择含折扣 $0<\beta\le1$ 的递归，应把 $\beta V_{t+1}$ 放进该条件确定性等价的指数内。一般不能将它改写成 $\beta\,\mathrm{CE}_{\kappa}(V_{t+1})$，因为对随机值有 $\mathrm{CE}_{\kappa}(\beta V)=\beta\,\mathrm{CE}_{\beta\kappa}(V)$。一般递归 NDU driver 的节点优化必须另行推导。

固定 prior 下，$\partial V_t/\partial Q_t(s,a)=q_a$。动作条件 $Q$ 对后续参数的导数还含风险扭曲后的条件分布，以及转移概率的参数导数，应接入仓内已有 NDU 参数梯度语义桥。若 prior 也随被求导参数变化，还出现 $\tau\sum_aq_a\nabla\log\pi_0(a\mid s)$。

实现上可以先估计 $Q$，再让 actor 拟合 $q$。在可精确表示 $q$ 的策略类中，拟合到 $q$ 同时达到命题 1 的最优值；有限容量 actor 中，普通交叉熵/KL 投影与最小化 $D_r(\pi\Vert q)$ 通常不同，应继续核验实际递归目标。critic 的训练均方误差也不等同于统一动作值误差界。

若另行证明 $\|\widehat Q-Q\|_\infty\le\varepsilon$，固定策略的 $J_{\rm in}$ 对 $Q$ 在无穷范数中为 1-Lipschitz。设 $\widehat\pi$ 精确优化估计目标，两次应用该界得到

$$
0\le J_Q(\pi^*)-J_Q(\widehat\pi)\le2\varepsilon.
$$

这是已有单步近似控制论证在此特例的应用。当前拟合头与三臂训练没有提供该统一界；三臂程序仍执行无策略正则、零资源费、固定四步的 $E[G]$，结果不能改名为本节风险递归的实证。

## 5. 与已有控制训练研究的关系

Diffusion Controller（ICML 2026）把预训练反向扩散核的重加权放入带 $f$-divergence 费用的控制框架，推导策略梯度和 reward-weighted regression，并使用冻结骨干加轻量控制修正。它为冻结生成核后的控制学习提供已有技术依据；本节单独核对 Hepta 选定风险递归与路径概率代价的数学合同。

来源：[Diffusion Controller 原论文页面](https://proceedings.mlr.press/v306/yang26bk.html)、[仓内 NDU 语义桥](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c11481263abbf48c01b4b5ae5c928df5b2810f0b/research/ndu_completion_20261219/continuation_theory/NDU_SEMANTIC_BRIDGE_ZH.md)、[整体框架](FRAMEWORK_ZH.md)。这里限定有限动作的熵风险特例；连续 Merton 配置及一般 NDU 仍遵守各自的动力学、效用与可行性条件。
