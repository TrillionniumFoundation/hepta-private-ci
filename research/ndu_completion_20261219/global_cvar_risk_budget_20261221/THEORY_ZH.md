# 有限历史上的全局 CVaR 承诺与条件风险预算

状态：SOURCE ONLY，2026-12-21。本文补足 fixed-η root CVaR 如何成为可执行条件预算，而非新的实际 solver。没有模型、权重、305 个世界、数据、训练或资格执行。文中例子为独立有限有理构造。一般 CVaR/约束动态规划及嵌套风险的已有理论见末尾一手文献；本文不主张这些一般方法的新颖性。

## G1. 模型、状态与费用先固定

取有限深度、有限动作/结果的公开历史树；已知物理核 \(p(y\mid s,a)\)。动作可包含完整的生成/精化/STOP/提交以及一个已声明的规划合同。策略可依赖全部公开历史和已实现的自身随机选择，不能看到尚未观察的隐变量。有限 DAG 可先展开成此树；这里不存在跨请求的未建模共享资源耦合。

一个可合并的状态至少包含
\[
s=(n,t,b_{\rm belief},\mathrm{cache},\mathrm{portfolio},\mathrm{menu},c,B,\mathrm{objective\ memory}),
\qquad \widetilde s=(s,\eta,z).
\tag{G1}
\]
其中 c 是已实际支付的资源/费用向量，B 是剩余硬预算及完成责任，t 是物理时间。belief/cache 必须足以确定未来公开结果、终端损失与目标的条件律；不能只凭 encoder 均值或低维向量相同合并节点。若隐藏折扣的原仿射 NDU 需要额外折扣加权信息状态，该状态与物理 posterior 分别保留，不能拿加权测度代替本稿风险的物理概率。

令终端损失 \(L=\ell(\mathrm{portfolio},\mathrm{latent})+\lambda_L^\top c_T\)，目标终端收益 U 可另定义，如联合质量减 \(\lambda_U^\top c_T\)。每个可达公开终端须有 \(E[|L|+|U|\mid s]<\infty\)；公开树有限本身不保证隐藏 latent 的损失支持有限。模态互补和最终联合提交可以在同一个 \(\ell,U\) 内；不要求模态质量可相加。期望收益部分先取 \(J_\pi=E_\pi U\)。原仿射 NDU 若有阶段收益/折扣，须按其既有公式增加累计收益/折扣状态或保留原仿射递推，不能把这些量漏掉后称同一 J。

每步按实际结果更新 \(c'=c+k_{\rm plan}+k_{\rm execute}+k_{\rm submit}\) 及 t、B。费用随机时纳入已声明结果核；尚未公开的费用保留在联合 belief。STOP 只是一个带真实终端核与费用的动作；强制 STOP、已经发生的规划费用和剩余提交责任不能被清零。硬预算要求所有可能实际路径合法，不能由期望风险预算替代。

物理时间须更新为 \(t'=t+\Delta t_{\rm wall}\)，并明确计时窗口覆盖规划、执行和提交的哪些实际区间。并发时段按实际首尾窗口/重叠合同计 wall，不能把各 kernel 时长简单相加当 wall。延迟必须登记到 c 的对应分量、L/U 的自变量或硬 deadline 之一；本稿不强加新的时间价格，未定义的时间影响仍为未知。实测时间若不在冻结有限核内，有限 LP 的精确性不自动覆盖它，需另行建模或证明连续核扩展。

理论中的随机化要求其实际费用已在核/状态中，且允许所用混合合同。若选择或规划费用非线性依赖整个混合权重、控制器实现或候选数量，后面的线性规划结论不直接适用：先扩展实际合同，不能假设随机选择免费。

## G2. 固定一个根阈值

用 confidence \(\alpha\in(0,1)\)，尾质量 \(\tau=1-\alpha\)。包括离散原子在内定义
\[
\operatorname{CVaR}_\alpha(L)=\min_{\eta\in\mathbb R}
 \left[\eta+\tau^{-1}E(L-\eta)_+\right],\qquad \psi_\eta(l)=(l-\eta)_+ .
\tag{G2}
\]
有原子时不能简单用 \(E[L\mid L\ge\mathrm{VaR}]\) 代替此式。给根风险上限 K，先固定根 η；只有 \(\eta\le K\) 才有非负预算
\[
z_0=\tau(K-\eta),\qquad E_\pi\psi_\eta(L)\le z_0 .
\tag{G3}
\]
z 的单位是“条件期望超额损失”，不是剩余现金、CVaR 本身或一个新的 confidence level。已经支付 c 仍在完整 L 中；可以令阈值随 c 做代数重参数化，但必须证明与固定全局 η 等价，不能把沉没费用丢掉。

有限损失集合使 G2 的最小值取得。于是全局问题满足
\[
\sup_{\pi:\operatorname{CVaR}_\alpha(L_\pi)\le K}J_\pi
=\sup_{\eta\le K} V_\eta(s_0,\tau(K-\eta)).
\tag{G4}
\]
这是一族 fixed-η 子问题的并集。若所有允许合同的终端损失取值都落在一个共同有限集合，η 可限于其中不大于 K 的值：每一政策的分位数最小点可选为其支持点。真实连续损失、可连续变化的计费或模型参数没有这个有限枚举保证；任取一个 η 网格只是另需误差分析的近似。

## G3. 条件风险预算的等价递推

对固定 η，记政策后续真实条件超额风险
\[
R^\pi_\eta(s)=E_\pi[\psi_\eta(L)\mid s].
\]
终端若 L 尚有隐藏随机性，定义 \(g_\eta(s)=E[\psi_\eta(L)\mid s]\)；必须先取 hinge 再积分，不能取 \(\psi_\eta(E[L\mid s])\)。终端期望收益同理为 \(\bar U(s)=E[U\mid s]\)。也可显式增加一个无后续决策的终端机会节点。

在未停止状态，先选择合法动作分布 μ 与对每个公开结果 (a,y) 的后续预算 \(z_{ay}\ge0\)，并要求
\[
q_{ay}=\mu(a\mid s)p(y\mid s,a),\qquad
 \sum_{a,y}q_{ay}z_{ay}\le z,\qquad
\text{每个 }q_{ay}>0\text{ 的子状态存在满足 }R_\eta\le z_{ay}\text{ 的后续政策}.
\tag{G5}
\]
预算表必须在看到 y 前确定；实际看到 (a,y) 后传递这个 \(z_{ay}\)。随机动作本身也是条件分支，不能只对环境噪声分配预算。零概率分支不参与求和，不做除以零；其策略不能被当作变化后模型的保证。存在终端 \(g_\eta\) 的共同有限上界 M 时可把 z 子预算截到 [0,M]，不损失可行性。

**命题 G1（可行性等价）。** 有限树上存在某政策 π 使 \(R^\pi_\eta(s)\le z\)，当且仅当存在 G5 的动作律、预算分配及各子可行后续；终端条件是 \(g_\eta(s)\le z\)。若左侧指定一个固定 π，右侧的 μ 及全部子后续必须是这个 π 的动作律与相应条件限制，不能另选更安全的政策来证明原 π 可行。

**证明。** 必要方向对给定政策取每个正概率子预算为其真实条件期望 \(E[\psi_\eta(L)\mid s,a,y]\)，塔式等式给 G5。充分方向，子风险各不超过分配预算，先对 q 加权，再由 G5 得父风险不超过 z；从叶向根归纳即可。预算可以留松弛，等号不是必要条件。所有条件期望是相同固定 η、相同总费用和物理核下的量。

因此沿实际政策的预算过程 Z 满足 \(E[Z_{t+1}\mid\mathcal F_t]\le Z_t\)，终端 \(E[\psi_\eta(L)\mid\mathcal F_T]\le Z_T\)。有限深度塔式展开给 \(E\psi_\eta(L)\le z_0\)。Z 可以在稀有分支上增加；它不是逐路径剩余损失上限。

## G4. 期望目标的 Bellman 方程与承诺

在可行域上，终端 \(V_\eta(s,z)=\bar U(s)\)；不可行状态单独标记 infeasible。未停止节点有
\[
V_\eta(s,z)=
\sup_{\mu,\{z_{ay}\}\ {\rm satisfying}\ G5}
 \sum_{a,y}q_{ay}V_\eta(T(s,a,y),z_{ay}).
\tag{G6}
\]
所有目标费用已在 U/增广状态中时不再重复减费。若采用保留阶段收益的表示，则右侧使用同一原收益/折扣公式并确保只计一次。实现不能用零概率乘负无穷掩盖 infeasible 子节点。

**证明。** 任意可行政策由 G1 诱导可行子预算，其每个后续值不超过相应 V，给上界。反之为预算表的每个子节点选择可行最优后续，再按实际观察拼接；期望的可加性给等号。有限模型、紧政策单纯形、连续已计费用和有限终端值保证最大值取得；无取得性时需要相应 ε-最优拼接及连续性条件。

这给出 root static CVaR 的一种**承诺实施**。到达节点后，可以在同一 η、实际 c、继承 z 和原完成合同内重新优化；替代后续仍满足自己的条件风险预算，故保持全局约束。新增重规划费用必须先进入该次条件问题，不能执行后再忽略。此结论没有把 static CVaR 本身改成时间一致的嵌套风险度量。

在每个节点重新选择 η、重新施加同一个数值 K 的 conditional CVaR，或直接把 z 重置为 z0，是另一问题。未经根预算重新验证，不可用这个新问题的解替换原承诺。

DAG 仅当完整增广状态和后续目标/核都相同才可合并。两个历史的 cache 相同但 c、z、belief、模式记忆或物理时间不同，仍是不同状态。把它们的 z 或成本平均后合并通常丢失可行性。共享神经参数还会耦合不同子树的可选政策；若不能独立拼接，本稿 Bellman 是放宽的控制基准，不是该有限参数网络的可达全局最优性证明。

## G5. 凸性、LP、对偶与 policy mixture 的准确范围

固定 η、固定有限物理核及计费、期望目标，令 x 为公开历史树/等价增广 DAG 的状态动作流量。非负流量、根流量 1、子流量守恒和已删除的硬预算非法边形成一个有限多面体。风险和目标分别为
\[
H_\eta(x)=\sum_{\ell\ {\rm terminal}}x_\ell g_\eta(\ell),\qquad
J(x)=\sum_\ell x_\ell\bar U(\ell).
\tag{G7}
\]
于是最大化 J、约束 \(H_\eta(x)\le z_0\) 是有限 LP。正流量处用动作流量/状态流量恢复随机政策，零流量处任取合法备用。此式不允许用隐藏结果选择动作；隐变量须先以公开 belief 正确聚合。

随机化可合法实现且完整费用仍服从 G7 时，\(V_\eta(s,z)\) 对 z 非减、凹、分段线性。有限完备历史政策的风险/期望收益点构成凸包；一个风险不等式和归一化约束给出一个最优 root lottery，至多支持两个确定性完整政策。这个结论要求 lottery 的模式可被控制器记住，实际调度费已计入，且不改变允许的政策类。

可行、有限有界 LP 有强对偶；不必额外要求 Slater。令 d 遍历确定性完整政策，则
\[
V_\eta(s_0,z_0)=\min_{\lambda\ge0}
 \left\{\lambda z_0+\max_d[J_d-\lambda H_{\eta,d}]\right\}.
\tag{G8}
\]
严格可行点 \(H_{\eta,d}<z_0\) 可帮助给乘子界，但不是有限 LP 强对偶的必要条件。对一般连续凸推广，要另核闭性、紧性/可积性及适当约束资格；Slater 只在这些条件下支持相应对偶结论。神经参数化或随训练变化的生成核通常是非凸的，不能照搬 G8 为全局最优保证。

**不要把 fixed-η 凸性推广到完整 CVaR 的政策混合。** 对固定 terminal law 的随机混合，G2 是关于混合权重的仿射函数族的下确界，CVaR 对 law mixture 为凹而非通常需要的凸。α=1/2 时，law A 恒1，law B 为0（3/4）、2（1/4），各自 CVaR=1；各取一半的新 law 的 CVaR=5/4。不同政策各自存在一个 η 见证，不代表它们能共用一个根 η。

这与同一情景下形成 \(L^\lambda=\lambda L_1+(1-\lambda)L_2\) 的点态暴露组合不同。后者是 CVaR 关于随机变量的通常凸性适用对象，却可能要求实际执行两条生成分支并支付全部费用；不能用 Merton 的暴露混合替代一次请求抽取一个 policy 的成本和风险律。

## G6. 一般递归 NDU：可行递推保留，线性结论不保留

设原目标在此树上已经定义为
\[
J_n=\mathcal A_n(u_n,\{J_{ay}\}),
\]
其中 u 包含动作随机化、物理核、当前公开状态和费用；动作随机化与环境机会的分组/嵌套顺序固定。非线性时不能因 q 联合化就假设不同分组等价。

若每个 \(\mathcal A_n\) 对全部子值坐标非减且连续，允许后续政策在各公开子历史独立拼接，局部可行集合紧、与子政策的耦合仅通过已包含状态和分配预算表达，则同一 G5 可行集上
\[
W_\eta(s,z)=\sup_{u,\{z_{ay}\}}
 \mathcal A_s(u,\{W_\eta(s_{ay},z_{ay})\})
\tag{G9}
\]
成立。终端用该 profile 的真实终端值；风险仍使用物理核下的 G5。证明沿 G6 的上界/拼接进行，期望可加性换成坐标单调性与取得性。原仿射 NDU 的非负折扣符合单调条件；它的概率/折扣权重不能拿来替换风险预算的物理 q。

非线性递归目标不再是 G7 的线性收益，不能因此宣称凹的预算价值、LP 对偶或至多两个政策的最优混合。精确例子是独立 profile \(A_q(v)=(\sum_iq_i/v_i)^{-1}\)、\(v_i>0\)：它坐标单调，常数政策的值为1与3，但半数 root lottery 的值为3/2，不是二者均值2。这个例子只划定混合线性的边界，不替换原 NDU。

单调性不能删除：父算子 A(v)=−v、子可选1或2、风险全0时，保留子最大值2得到父值−2；真正父最优却选1得到−1。非局部共享 critic/权重或未纳入状态的跨分支约束也破坏独立拼接；只能改用更完整联合可行集，不能把 G9 当作已经实现的神经训练算法。

## G7. 两阶段精确例子与费用

α=1/2，根公开分支 A/B 各概率1/2。A 的末端基础损失恒1；B 可选 safe 恒3/4 或 risky：0（3/4）、2（1/4）。收益取总损失的负值。所有政策共同实际支付合成费用 c：根规划 c/4、分支规划/dispatch c/4、STOP/提交 c/2。每个终端 L 等于基础损失+c；这些是预声明合成单位，不是实测 MAC 或墙钟。

| 合同 | 根期望损失 | 根 CVaR | B 的 conditional CVaR |
|---|---|---|---|
| 根承诺 B=safe | c+7/8 | c+1 | c+3/4 |
| 到 B 后改为 risky | c+3/4 | c+5/4 | c+1 |

以 K=c+1 设根约束。naive conditional CVaR 允许 risky，且条件均值更好，然而根上限被超出1/4。根固定 \(\eta=c+1,z_0=0\)，两个子预算只能为0；B risky 的条件 hinge 为1/4、根 hinge 为1/8，故预算实施拒绝该变更。取 c=1/2 时已付费分别1/8、1/8、1/4，总上限3/2，naive 根CVaR7/4。

反方向也存在：以概率 0<p<1/2 到达损失 c+2 的坏分支，其余为 c。固定 η=c，分配好支0、坏支2，根预算2p，则根CVaR=c+4p，完全可行；坏支的 conditional CVaR=c+2 大于根上限。逐节点强制同一个 K 会错误拒绝这个合法全局承诺。

独立 LP 例子：L/R 各1/2，L 的 risky 基础损失2、质量3，R 的 risky 损失1、质量2，safe 均为0；收益为质量−c，η=c。对子预算 \(z_L\in[0,2],z_R\in[0,1]\) 有 \((z_L+z_R)/2\le z\)，局部随机化收益分别 \(3z_L/2,2z_R\)。因此
\[
V_\eta(z)=
\begin{cases}
2z-c,&0\le z\le1/2,\\
3z/2+1/4-c,&1/2\le z\le3/2,\\
5/2-c,&z\ge3/2 .
\end{cases}
\tag{G10}
\]
独立检查源码将比较流量 LP 顶点/两政策交点、对偶折线、子预算 Bellman 和完整 terminal law 回放，不能把本例称作真实模型求解器。

## G8. 可直接接线的接口与失效条件

| 接口 | 必需输入/输出 |
|---|---|
| objective_contract | 固定 α、K、根η、目标profile、完整loss/payoff、单位、模型/encoder/费用版本 |
| public_state | belief、cache、portfolio、menu、物理时间、已付c、硬预算B、继承z及所需原NDU信息状态 |
| plan_budget | 在观察前输出动作分布和公开子结果预算表；记录物理q及带数值包络的加权预算不等式 |
| execute_and_update | 只执行已选择动作；记录真实规划/生成/STOP费用与公开结果，更新c/B/t/z；不重置η或删已付费 |
| terminal_check | 在真实posterior下积分完整hinge；终端payoff/费用只计一次，保留可行/拒绝原因 |
| value_solver | 期望目标可用固定η LP/预算DP；非线性目标绑定G9条件和分组顺序；不能混淆两者 |
| evidence | 保存每步预算分配、模型/数值误差界、实际费用、全部违约/保守拒绝与真实执行退出 |

这里的精确保证以实际物理核正确为前提；学习到的 q、终端critic或近似规划器要另有覆盖/误差保证。若使用明确模型不确定集合，逐节点对该集合取加权预算最坏上界是一种充分保守条件，但该集合本身仍需验证。未知项不得填零。支付规划费用后的备用合同不能冒充未调用规划器的旧免费 fallback。

## 一手来源与符号对照

- Rockafellar–Uryasev，Optimization of Conditional Value-at-Risk（Journal of Risk，2000）；[作者原文](https://sites.math.washington.edu/~rtr/papers/rtr179-CVaR1.pdf)。
- Rockafellar–Uryasev，Conditional Value-at-Risk for General Loss Distributions（Journal of Banking & Finance，2002）；[作者原文](https://sites.math.washington.edu/~rtr/papers/rtr187-CVaR2.pdf)。离散原子及阈值表示使用这一一般定义。
- Chow–Ghavamzadeh–Janson–Pavone，Risk-Constrained Reinforcement Learning with Percentile Risk Criteria；[JMLR 正式版本](https://www.jmlr.org/papers/volume18/15-636/15-636.pdf) 标明18卷、2018年发表，包含累计约束成本的增广状态；其参数化局部收敛结论不是本稿有限LP的全局结论。
- Ruszczyński，Risk-Averse Dynamic Programming for Markov Decision Processes（Mathematical Programming，2010）；[作者存档全文](https://optimization-online.org/wp-content/uploads/2009/12/2497.pdf)。这里据此区分嵌套风险与static root约束，不把两者互换。
- Chow–Tamar–Mannor–Pavone，Risk-Sensitive and Robust Decision-Making: a CVaR Optimization Approach（NeurIPS，2015）；[正式全文](https://proceedings.neurips.cc/paper_files/paper/2015/file/64223ccf70bbb65a3a4aceac37e21016-Paper.pdf)。该文 α 表示尾质量，本稿 α 表示confidence；其畸变概率/变动tail-level增广与这里固定η的条件hinge预算不是同一状态变量。

以上原文均已实际浏览。G1–G10 给出本任务所用有限合同的自含推导；未执行的有理算例只能在另行冻结/发布后检查，不代替一般证明或真实学习模型的风险保证。
