# 二原子递归 NDU 的压缩性与 critic 误差界

这是独立的实数数学推导，不报告新实验。当前 [hard-NDU 源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/44133e5c7e31363d328297cdafa218616e08c344/experiments/multimodal_output_portfolio/hard_output_recursive_ndu_20261227/executable_profile_v1/source/research/hard_ndu_actor.py) 使用固定有限树；本节给出在统一条件成立时用 critic 替代完整树展开的路线。

## 1. 单步形式

固定状态和动作的后继为 \(s_+,s_-\)，概率为 \(p,q=1-p>0\)，回归坐标差 \(d=x_+-x_-\ne0\)。定义

\[
z=(y_+-y_-)/d,\quad m=py_++qy_-,\quad
F(v)=(1+\rho)v+\kappa v^3=m-A\tanh^2z,\quad Q_a[V](s)=v-c.
\]

假设 \(A,\kappa,c\ge0\)、\(\rho\ge\rho_0>0\)。参数、后继与概率可以依赖 \((s,a)\)，但在比较两个值函数时固定。\(F'\ge1+\rho_0\)，且 \(F\) 连续、两端趋于正负无穷，因此每对有限子值有唯一实根。

## 2. 单调性与压缩率

令 \(r(z)=\tanh^2z\)。隐函数求导给出

\[
v_{y_+}=\frac{p-Ar'(z)/d}{F'(v)},\quad
v_{y_-}=\frac{q+Ar'(z)/d}{F'(v)},\quad
v_{y_+}+v_{y_-}=\frac1{F'(v)}.
\]

两项分别非负是关键，只有和为正并不充分。令 \(u=|\tanh z|\)，则 \(|r'|=2u(1-u^2)\le4/(3\sqrt3)\)，最大值在 \(u=1/\sqrt3\)。所以一个全局充分条件为

\[
\min(p,q)|d|\ge4A/(3\sqrt3).\tag{M1}
\]

若子值只在 \(I=[L,U]\)，令 \(D=U-L\)。利用 \(|\tanh z|\le|z|\) 也得到充分条件

\[
\min(p,q)d^2\ge2AD.\tag{M2}
\]

两者任选其一，且必须对所论全部状态与动作成立。沿两对输入间的线段积分非负偏导，可得

\[
|Q_a[V](s)-Q_a[W](s)|\le\beta\|V-W\|_\infty,
\qquad\beta=(1+\rho_0)^{-1}<1.\tag{1}
\]

费用在同一动作比较中抵消。证明没有假设 C0 的现金可加性。一次 VJP 返回正子状态权重，只验证实际点，不能替代 M1/M2 的统一条件。

## 3. 显式不变区间

设停止收益 \(g\) 有界，\(A\le A_{\max}\)、\(c\le C\)。可取

\[
U\ge\max(0,\sup g),\quad
L\le\min\left(\inf g,-\frac{(1+\rho_0)C+A_{\max}}{\rho_0}\right).\tag{2}
\]

当子值在 \(I\) 内，隐式方程右侧在 \([L-A_{\max},U]\)。因 \(U\ge0\)，\(F(U)\ge U\)，故 \(v-c\le U\)。又因 \(L+C\le0\)，

\[
F(L+c)\le(1+\rho)(L+c)
\le(1+\rho_0)(L+C)\le L-A_{\max}.
\]

严格单调性给出 \(v\ge L+c\)，故 \(Q_a[V]\ge L\)。每个动作与停止值都留在 \(I\)。若使用 M2，必须在这个实际区间上核验，不能换用更窄区间的导数界。

## 4. Bellman 与随机动作

确定性最优控制算子为

\[
(TV)(s)=\max\{g(s),\sup_{a\in\mathcal A(s)}Q_a[V](s)\}.\tag{3}
\]

对有限动作，也可使用固定风险参数 \(\eta>0\) 的动作 CE：

\[
\mathcal C_\pi(q_0,\ldots,q_K)
=-\eta^{-1}\log\sum_{j=0}^K\pi_j e^{-\eta q_j},\qquad q_0=g.
\]

其对各动作值的偏导为归一化非负指数权重，和为 1。因此 CE 单调、位于最小和最大输入之间，并对最大范数 1-Lipschitz；\(\eta=0\) 的加权平均极限同样成立。零概率项可以删除。

固定策略 \(\pi(s)\)，或在与值函数无关的可行集合 \(\Pi(s)\) 上取 CE 的上确界，都继承 (1) 的压缩率和 (2) 的不变区间。概率下限可以预先固定。这种随机动作选择与同时分配四种模态的算力不是同一物理控制。后者必须让动作真实改变四路生成过程。

对一般状态/动作空间还需保证所用函数可测以及可测的近似最大选择。有限动作可直接选择最大者。纯代数固定点可在全体有界函数上讨论；可执行策略仍需满足信息与运行约束。

## 5. critic 与策略误差

取值于闭区间 \(I\) 的有界函数空间在最大范数下完备。由 (1)，迭代 \(V_{n+1}=TV_n\) 的相邻差至多为 \(\beta^n\|TV_0-V_0\|_\infty\)。几何级数保证一致收敛；算子连续性使极限 \(V^*\) 成为固定点。两个固定点的距离至多为自身的 \(\beta\) 倍，故固定点唯一。

若 \(\widehat V\in\mathcal V_I\) 满足真正的统一残差界 \(\|\widehat V-T\widehat V\|_\infty\le\epsilon\)，三角不等式给出

\[
\|\widehat V-V^*\|_\infty\le\epsilon/(1-\beta).\tag{4}
\]

若部署策略满足逐状态近似贪心条件

\[
0\le T\widehat V-T_{\widehat\pi}\widehat V\le\epsilon_a,
\]

则固定策略残差不超过 \(\epsilon+\epsilon_a\)。策略算子也以 \(\beta\) 压缩，故得到保守界

\[
\|V^*-V^{\widehat\pi}\|_\infty
\le(2\epsilon+\epsilon_a)/(1-\beta).\tag{5}
\]

模型、数值求解与动作搜索误差若分别具有统一上界，可把它们加进 (4) 的残差预算。有限训练点的平均损失、有限点最大误差或两个方向的 FD 都不能自动成为统一界。

若 \(\rho_0=0\)，上述统一率可能等于 1。单步非扩张性仍可用于有限时域向后递推，逐层残差按层累加；这不直接给出无限时域唯一性或几何收敛。

## 6. 训练与推理的落点

固定生成器与偏好后，critic 学习单步递归 Bellman 目标，推理时只对可行动作求 continuation value，避免枚举全部后续树。encoder latent 应连同剩余预算、解码状态、已见内容和必要信念构成状态；无法由 latent 恢复的信息应显式携带，不能仅凭 latent 维度断言 Markov 性。

生成器、输出头与动作动力学更新会改变转移和收益，因此可以采用分阶段或双层优化：冻结生成器求值/优化控制，再以相同质量和费用评价生成更新，随后重新求值。本证明不覆盖任意神经网络的同时更新或全局训练收敛。

HIA 可以实现算子、状态接口、预算和回滚；单调性、值域、模型误差与数据外收益仍由实际模型和证据保证。已完成的 hard-NDU 两方向核验对应固定输出的路由导数，不能直接充当这些统一条件。
