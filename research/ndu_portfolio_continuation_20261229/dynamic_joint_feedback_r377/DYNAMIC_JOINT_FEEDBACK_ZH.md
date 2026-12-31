# 有限充分状态上的联合生成动态反馈 NDU

状态：SOURCE_ONLY。此稿提出一个最小可闭合的受控模型及其条件全局意义；不修改既有六例、内层风险或 owner，不执行任何新模型、风险评价、求根、优化器或 provider。

## F0. 本次真正新增的接点

已冻结六例解决的是固定同情景 joint law 下的静态暴露权重：
\[
\max_{\alpha\in\Delta_M}\bar F_p(X\alpha-c)-\kappa\|\alpha\|^2/2.
\]
这里 \(p,X,c\) 固定，\(\alpha\) 只进入标量读出。它没有定义实际输出生成后的状态转移。

动态控制必须另给完整受控核
\[
P(d\omega\mid s,a),\qquad s^+=T(s,a,\omega),
\]
以及同一事件上的实际费用、预算消耗、终止与输出语义。本稿以 \(a\) 表示生成资源分配，保留 \(\alpha\) 表示静态输出暴露；若实现打算用同一变量承担两种作用，必须同时写出两种映射，不能只复用静态梯度。

本稿不重新主张有限 Bellman 压缩、encoder 误差或内层前缀解是新一般原理。新增内容是完整 joint next-state 的解释、连续动作的一个可实现有限核、连续动作的全局覆盖误差，以及它们与已有值盒/encoder/数值残差的接合。

## F1. 状态、动作与信息时序

先取有限集合 \(S\)。每个状态包含足够信息，至少按模型需要区分：

- 全输入 encoder 的 context code；四种输入缺失、长度、版本及条件不能默默省掉；
- 全模态生成进展、缓存或其已证明等价的有限状态；
- 剩余物理预算、剩余决策次数、必要 age/clock/reset 标记；
- 对未来有影响且未观测的持久变量的 belief，除非它已由状态精确概括。

每个 \(s\) 有非空紧动作集 \(A(s)\)，另有直接 STOP。合法动作取决于当前完整状态，不取决于待求 \(V\)。所有后续节点可独立选择其合法动作；跨时间硬约束须经预算等状态变量使该条件成立。没有这种矩形性，逐节点 max 不等于原受约束策略问题。

执行顺序固定为：观察 \(s\) → 选择一个动作 \(a\) → 发生一个完整共同事件 \(\omega\) → 支付费用并更新真实状态 → 再作后续决策。不能分别给四个 marginal outcome 抽取不相容的事件后声称它们来自同一 joint law。下文全局策略类首先是确定性的可行反馈/历史策略，随机性包含于显式受控核；额外随机策略必须另行说明随机化处于哪一个风险节点。

## F2. 最小有限核：共同 latent、同时进展、真实状态更新

下面是模型定义，不是对现有神经 decoder 的经验拟合结论。

令
\[
s=(z,k_1,\ldots,k_M,b,n),\quad
k_m\in\{0,\ldots,K_m\},\ b\in\{0,\ldots,B_{\rm phys}\},\ n\in\{0,\ldots,N\}.
\]
继续动作 \(a\in\Delta_M\) 是资源份额。每一步先从有限 \(h\in\{1,\ldots,L\}\) 抽取共同 latent，权重 \(w_h(s)\)。给定 \(h,s,a\)，各模态进展位 \(B_m\) 条件独立：
\[
u_{mh}(s,a)=u^0_{mh}(s)+v_{mh}(s)a_m,\qquad
P(h,B\mid s,a)=w_h(s)\prod_m u_{mh}^{B_m}(1-u_{mh})^{1-B_m}.
\]
系数必须预先保证所有合法 \(a\) 上 \(0\le u_{mh}\le1\)；完成的模态令其进展位恒0。允许零概率，不能为了取 log 隐藏支持变化。核的总质量严格为1，有至多 \(L2^M\) 个共同事件；不是“随机只选一个模态”。

每个 \((s,h,B)\) 给出一个非负整数物理消耗 \(d(s,h,B)\) 和更新：
\[
T(s,h,B)=
(z,\min(k_1+B_1,K_1),\ldots,\min(k_M+B_M,K_M),b-d(s,h,B),n-1).
\]
同事件的效用费用 \(C(s,a,h,B)\in[0,C_{\max}]\) 可以与进展、下一状态和 latent 相关。物理预算单位与效用费用单位分开；除非已有明确换算，不能把 MAC、秒、货币和效用直接相加。此有限模型的物理消耗是事件上的整数，并不拿连续的 \(C\) 直接更新一个声称有限的预算状态。

最小安全版本只在 \(n>0\) 且 \(b\ge\max_{h,B}d(s,h,B)\) 时允许整个 simplex，否则直接 STOP。更细的动作相关可行集可以使用，但必须证明所有正概率分支都可执行。不能只约束期望费用后任由某条实际分支越过硬预算；若采用失败吸收态，失败规则、消耗和 payoff 必须预先进入同一核。每个事件的 \(T\) 必须落在预先枚举的同一有限 \(S\)，不是仅凭 outcome 数有限推断 state 有限。

这里 \(h\) 每步按 \(s\) 重新抽取，或其相关性已经由 \(s\) 概括。若 \(h\) 在整个 episode 中持久且未观测，posterior 一般随连续动作和观测连续变化，有限 \(z,k,b,n\) 通常不再充分。必须保留 belief、证明一个有限 lumping，或者将近似误差纳入 F8；不能因 latent 取值有限就宣称 belief-state 有限。

## F3. 继续值中的 random cost 和非线性外层

冻结每个状态的 profile
\[
\beta_s\ge0,\quad\delta_s>0,\quad\gamma_s\ge0,\quad
H_s(u)=(1+\delta_s\rho_s)u+\delta_s\lambda_s\log\cosh u,
\quad\lambda_s\ge0.
\]
令 \(m_s=1+\delta_s(\rho_s-\lambda_s)>0\)，于是 \(H'_s\ge m_s\)、\(H_s(0)=0\)。一般有符号 \(\lambda_s\) 时须改用 \(|\lambda_s|\)；本稿直接固定非负 profile。

\(\bar F\) 是同一平方根方差 profile 的单调扩展。对 \(\beta>0\)，其精确定义为
\[
\bar F_{p,\beta,\delta}(Y)=
\min_{\substack{q\ge0,\ \sum q=1,\ q\ll p\\
\chi^2(q\Vert p)\le\beta^2\delta}}
\left\{\sum_iq_iY_i+
\beta\delta\left(1-\sqrt{1-\chi^2(q\Vert p)/(\beta^2\delta)}\right)\right\},
\quad \chi^2(q\Vert p)=\sum_{p_i>0}q_i^2/p_i-1.
\]
零名义质量强制相应 \(q_i=0\)；\(\beta=0\) 单列为原均值。其固定 law 性质为单调、cash-equivariant、sup 范数1-Lipschitz。这里 \(q\) 是风险内层权重，不是控制动作、任务采样率或真实生成概率。它不是 entropic 算子，也不是悄悄更改 original 训练结果。定义
\[
Q_V(s,a)=H_s^{-1}\!\left(
 \bar F_{P(\cdot\mid s,a),\beta_s,\delta_s}
  \big(\gamma_s V(T(s,a,\omega))-C(s,a,\omega)\big)
 +\delta_s r(s,a)\right),
\]
其中 \(r(s,a)\in[-R_s,0]\)。直接 STOP 的完整 payoff 为 \(g(s)\in[-G,0]\)，不经过这个继续分支的 \(H_s^{-1}\)，除非物理目标另有明示定义。

Bellman 算子为
\[
(\mathcal TV)(s)=\max\{g(s),\sup_{a\in A(s)}Q_V(s,a)\}.
\]
在强制 STOP 状态，仅取 \(g(s)\)。随机费用位于同一继续原子内，发生一次。确定性的 \(\delta r\) 可以因 cash equivariance 放在风险内或外，但始终在本式同一个 \(H_s^{-1}\) 内。不能把每模态单独的 \(H^{-1}\) 值再相加当成该式。

费用反例：两个等概率事件的下一值为 \((0,-1)\)。费用为 \((0,1)\) 时净值 \((0,-2)\)；费用改为 \((1,0)\) 时净值 \((-1,-1)\)。它们的费用边际和下一值边际分别相同，均值同为 \(-1\)，但第一组方差为1、第二组为0。取 \(\beta=\delta=1\) 时本两原子 profile 原/扩展相等，风险值分别为 \(-\sqrt2\) 与 \(-1\)。减去平均费用会丢掉这个差异。

## F4. 为什么不能用 \(a\cdot V\)

真实继续值是 \(V(T(s,a,\omega))\)。除非已经证明状态价值对某个物理合成映射仿射，它不等于 \(\sum_m a_m V_m\)。

例：两个模态各自以概率1/2成功且条件独立，终态 payoff 在两个都成功时为0，否则为-1。真实四态终端均值为-3/4；把两个单模态成功/失败值的均值按 \(a=(1/2,1/2)\) 加权得到-1/2。两者连 beta=0 都不同。更换为完美同向或反向耦合还能保留每个 marginal 而改变实际联合终端 payoff。

静态六例的 \(X\alpha-c\) 可以作为某个明确 terminal readout 的子问题。它只有在终止之后无需携带输出组合的后续状态，或已另证充分聚合时，才可嵌入相应节点；它不能独自充当动态转移模型。

## F5. 不变域、压缩和条件全局意义

先取无限期的有界模型。假设
\[
c_*=\max_s\gamma_s/m_s<1,\qquad
B\ge \max_s\left\{G,\frac{C_{\max,s}+\delta_sR_s}{m_s-\gamma_s}\right\}.
\]
对任意 \(V:S\to[-B,0]\)，净继续原子位于
\([-\gamma_s B-C_{\max,s},0]\)。由单调与常值保持，
\[
Q_V(s,a)\in
[-(\gamma_s B+C_{\max,s}+\delta_sR_s)/m_s,0]\subset[-B,0].
\]
STOP 也在同一盒内。此处 profile 固定且所有动作共同满足值盒；不能只检查已选择动作。

同一动作下真实核与费用不依赖待求 \(V\)，所以
\[
|Q_V-Q_W|\le (\gamma_s/m_s)\|V-W\|_\infty.
\]
sup 和 max 不扩大此常数，故 \(\mathcal T\) 在完整闭盒上是 \(c_*\)-压缩，有唯一固定点 \(V^*\)。

有限状态、紧动作、对 \(a\) 连续的完整核/费用/奖励使 \(Q_V(s,\cdot)\) 连续，最优动作逐状态可达。无需对网络参数作凸性假设，也不需把非光滑最优值假设为 C2。选择 \(V^*\) 的逐状态 maximizer 得定常反馈 \(\pi^*\)，其固定策略算子的固定点等于 \(V^*\)。

这里的全局意义是：在这个完整、充分、矩形、冻结的受控模型内，对全部可行确定性反馈/历史决策最优。有限时间反向归纳覆盖历史依赖决策，因为相同充分状态下未来核和合法控制完全相同。无限期通过有限截断比较和统一压缩尾界取极限，历史依赖的额外记忆不增加值。

若允许额外随机动作，并把动作随机化直接并入本节点的联合 law，必须保留同一 profile 和所有费用。已有 \(\bar F\) 对名义 law 的凸性表明有限混合不能超过其中最佳纯动作（把 \(\delta r\) 按 cash equivariance 放入原子后比较）。对无限混合的延伸还需相应可测性和近似连续性；本稿不借一个未定义的额外风险层扩大策略类。

若动作达成条件不成立，保留 sup 与 epsilon-optimal selector；不能无条件声称最优策略存在。跨时间期望质量/预算约束若没有充分增广，不在这条矩形控制定理内。

有剩余次数 \(n\) 的最小模型其实是有限期有向无环图，可直接反向求解；它允许 \(\gamma=1\)，不需要人为添加折现。无限期压缩是并列合同，不把有限预算问题偷偷改成永久运行。

## F6. 连续动作不能直接继承静态强凹优化器

即使每个 \(u_{mh}\) 对资源份额仿射，联合事件概率及真实状态价值通常使 \(a\mapsto Q_V(s,a)\) 非凹。已有六例的 fixed-p 强凹 PG/global-gap 不自动适用。

精确反例：两模态进展独立，成功率分别 \(a\) 和 \(1-a\)。下一值在“恰好一个成功”时为0，否则为-1。两个 simplex 顶点的下一值都恒0；中点的下一值为0/-1各一半。beta=0、线性递增 H 即已在中点严格低于顶点平均。加入共同确定费用 \(\kappa\|(a,1-a)\|^2/2\) 且 \(0<\kappa<2\)，中点仍低于顶点平均；beta>0 的风险惩罚不会修复这个不等式。若非线性 H，不能用“不等式经 H 后仍保留凸组合”作证明；本反例明确选用合法的线性 H 子例即可否定一般凹性。

因此当前全局算法采用有明确覆盖半径的有限动作网格/分支界，或另行证明特定受控模型的凹性。不能把某个 stationary actor gradient=0 当作全局最优。

在固定正支持的可微局部区域，训练动作必须保留 law credit。对固定下一值表和固定事件映射，
\[
\partial_a Q_V=\frac{1}{H'_s(Q_V)}
\left[\sum_i q_i(-\partial_a C_i)
+\sum_i t_i\partial_a p_i+\delta_s\partial_a r\right],
\quad
t_i=-\frac{s_*}{2}(\tau-Y_i)_+^2
\]
为概率切向代表（这里 \(s_*\) 是内层风险尺度，不是控制状态）。若 \(\gamma\)、状态映射或 profile 也变，需加它们完整导数。此式只在内层 \(\beta>0\) 的该表示下使用；\(\beta=0\) 直接对 \(\sum p_iY_i\) 求导。零概率边界不默认允许 log-score；下面的覆盖方法不依赖 log 或二阶光滑。

## F7. 可计算的连续动作覆盖误差

假设同一有限事件表示上
\[
\operatorname{TV}(P_{s,a},P_{s,a'})\le L_{P,s}\|a-a'\|_1,\quad
\sup_\omega|C(s,a,\omega)-C(s,a',\omega)|\le L_{C,s}\|a-a'\|_1,
\]
且 \(|r(s,a)-r(s,a')|\le L_{r,s}\|a-a'\|_1\)。事件到下一状态的映射在此表示中固定；动作改变的是事件概率。若映射本身跳变，需要另给对完整下一状态 law 的相同界，不能忽略跳变。

令 \(D_s=\gamma_sB+C_{\max,s}\)。已有 bounded-law inequality（允许零概率）给
\[
|\bar F_p(Y)-\bar F_{p'}(Y)|\le K_{D_s}\operatorname{TV}(p,p'),\qquad
K_D=D+\beta_s D^2/2.
\]
这里 TV 为概率总变差，有限 law 上等于 L1 距离的一半。先比较同 payoff 的 law，再比较同 law 的费用，得到
\[
|Q_V(s,a)-Q_V(s,a')|
\le L_{Q,s}\|a-a'\|_1,\qquad
L_{Q,s}=\frac{K_{D_s}L_{P,s}+L_{C,s}+\delta_sL_{r,s}}{m_s},
\]
对所有盒内 \(V\) 一致。

F2 的固定 latent 权重模型有显式常数：
\[
\operatorname{TV}(P_{s,a},P_{s,a'})
\le \sum_h w_h\sum_m |v_{mh}||a_m-a'_m|
\le \left(\max_m\sum_h w_h|v_{mh}|\right)\|a-a'\|_1.
\]
证明可用每个 Bernoulli 的共同 uniform coupling，再作 union bound；pushforward 到真实状态不会增加 TV。若 latent 权重随动作变，还要加它的 TV 变化项，不能省略。

对完整 simplex，分母 \(N_a\) 的非负整数网格用最大余数舍入给可行点，L1 覆盖半径至多 \(M/N_a\)。一般受约束 \(A(s)\) 必须另给可行网格及覆盖证明；直接与格点取交集可能漏掉一个薄可行面，不能假定仍覆盖。

若 \(A_h(s)\subset A(s)\) 有半径 \(\varepsilon_a\)，则逐状态
\[
0\le\sup_{a\in A(s)}Q_V-\max_{a\in A_h(s)}Q_V
\le a_{\rm cover}:=\max_sL_{Q,s}\varepsilon_a.
\]
这是真正连续动作的全局余量，而不是只对 visited actions 比较。强制 STOP 状态的覆盖缺口为0。

## F8. 全输入 encoder、模型误差和最终策略损失

精确 encoder 条件：任意两段完整历史 \(h,\tilde h\) 若映到同一 \(z\)，则其合法动作、STOP 值、profile、deterministic stage 项以及完整下一 \((z^+,C,\text{budget charge},\text{terminal})\) 的受控 law 必须对每个动作一致。此时按历史长度归纳，每个反馈策略的值相同，最优值和策略可以在有限 quotient 上精确求解。输入/latent digest 只标识对象，不证明这个条件。

近似版本仍要求共同合法动作与可执行映射，并使用全动作统一算子误差：对每个真实历史映到 \(z\)、每个合法动作和每个 \(W:Z\to[-B,0]\)，真实与近似备份差不超过 \(\epsilon_{\rm op}\)，STOP 同样覆盖。共同有限事件、共同状态标签下，一个充分上界为
\[
\epsilon_{\rm op}\le
\max\left\{\epsilon_g,\
 \max_s\frac{K_{D_s}\epsilon_{P,s}+\epsilon_{C,s}+\delta_s\epsilon_{r,s}}{m_s}
 +\epsilon_{\rm numerical}\right\},
\]
这里应理解为右端是可选取的误差上界：概率/费用/奖励/STOP 与数值各项须先有真实可靠上界。概率误差针对完整联合下一状态/费用事件；没有真实上界时保留未知。只有 marginal 或已选动作数据不足以给此统一量。若近似动作集删去真实可行控制，还需另计删去动作的全局损失，不能仍直接套用下面公式。

令近似连续动作算子为 \(\widehat{\mathcal T}\)，其可行网格算子为 \(\widehat{\mathcal T}_h\)。假设共同值盒/压缩常数 \(c_*\)、覆盖缺口 \(a_{\rm cover}\)。给定完整表 \(W\in[-B,0]^Z\)，已验证
\[
\|W-\widehat{\mathcal T}_hW\|_\infty\le\eta,\qquad
0\le\widehat{\mathcal T}_hW-\widehat{\mathcal T}_\pi W\le g_{\rm greedy},
\]
且所选 \(\pi(z)\) 确在合法网格中并可映回真实动作。则
\[
\|V^*-W\circ E\|_\infty
\le\frac{\epsilon_{\rm op}+a_{\rm cover}+\eta}{1-c_*},
\]
\[
\|V^\pi-W\circ E\|_\infty
\le\frac{\epsilon_{\rm op}+\eta+g_{\rm greedy}}{1-c_*},
\]
从而
\[
0\le V^*-V^\pi
\le\frac{2\epsilon_{\rm op}+a_{\rm cover}+2\eta+g_{\rm greedy}}{1-c_*}.
\]
证明分别将真实 optimal/固定 policy 的一步备份与同一个 \(W\) 相减，再用压缩。覆盖缺口只进入第一条；实际 \(\pi\) 已是网格成员，第二条不再支付一次覆盖损失。

若真实完整历史不是有限 Markov，但上述全历史一致误差成立，可以先把真实历史当展开状态，用同一 bounded recursion 比较；不能将只在有限日志访问点测得的误差冒作此全历史条件。

有限期版本以每层 \(c_t=\gamma_t/m_t\) 反向传播：
optimal 误差一步为 \(\epsilon_t+a_t+\eta_t+c_te^*_{t+1}\)，
固定 policy 误差为 \(\epsilon_t+\eta_t+g_t+c_te^\pi_{t+1}\)。
无穷级数分母改为这些有限乘积和，并保留 terminal/STOP 误差；无需强制 \(c_t<1\)。

若初始目标是固定输入分布上的 conditional-value 均值，逐状态界可直接加权；初态 law 误差另计。例如同一 \(W\in[-B,0]\) 的初态 TV 误差贡献至多 \(B\epsilon_{\rm init}\)。若目标改成对混合输入 law 再取一次 NDU，则它是额外风险节点，须按本合同另算，不能与 conditional 均值互换。

## F9. 最小有限算法和真实计算费用

冻结状态表、联合事件核、费用/预算和 profile 后：

1. 验完整 closure：每个事件的 next state 存在，正概率分支预算合法，所有状态可 STOP 或有合法继续，概率归一。
2. 构造有覆盖证明的可行动作网格。F2 每动作最多 \(L2^M\) 事件。
3. 有限期按剩余次数反向；无限期在值盒内迭代并计算完整 sup 残差。每个动作先形成完整 \(Y_i=\gamma W(s_i^+)-C_i\)，再调用原单调扩展前缀解，最后严格包围 \(H^{-1}\)。
4. 用各动作值区间的上/下端给 \(\eta\) 和 greedy gap；不把未包围的浮点点值当误差0。若风险 RHS 包围误差为 \(e\)、实际 H 求根 RHS 残差至多 \(\zeta\)，对应值误差至多 \((e+\zeta)/m\)，还须包含计算 H 所用 logcosh 的包围误差。
5. 输出 policy table、全状态残差、动作覆盖界、模型误差来源以及全局控制损失上界。未知项保留 unknown，不以局部 PASS 代填。
6. 部署逐次读取真实 owner 状态、选择同版动作、实际执行/确认费用和下一状态；不从一个预测分支伪造实际确认。

有限网格一次 sweep 的基本代价为每个状态/动作一次完整联合事件风险计算及一次 H 包围；前缀风险子程序可用排序和已有 radical 表示。不能只按模态数计算代价而漏掉 joint 分支、状态、动作覆盖或反向层数。此处没有启动任何算例，也没有声称真实实现已经达到该代价。

若规划离线完成，运行时可以查表而非每步重新求解，但离线计算/模型估计的物理费用仍需单列。若在线求所有动作，其计算、监测和求解器费用必须进入相应 stage 或独立 setup 节点并减少实际预算；不能由数学 backup 的快慢假设计算免费。费用在 H 前后的次序必须与原目标一致。STOP 是否也先付规划费用，是信息时序的一部分，不能在比较完所有动作后才把 STOP 当作零规划费用分支。

## F10. 与实际源的差距

固定源码审阅 ref 为 63a8004c3a25760d1a34908b1155b79f01bfd2b8。完整阅读范围和 Git blob 见 SOURCE_MAP；这次没有把旧研究路径的 404 当作全仓不存在。

已读 owner 实际支持 EMIT 和四种单模态 REFINE、固定 max_refinements=2、注册 MAC、pending/ack 状态机。它不执行神经 kernel、不求 Bellman，也没有连续 allocation 动作。

已读 JOINT_CHOOSE_V1 在 request 内拟合有界经验 joint outcome/next-state count law，使用完整 eligible 五动作表，但接的是 FrozenJointEntropicTargetV1。其实际公式是 fixed-eta 的负对数指数均值；源码明确 numerical_error_bound 和 population_error_bound 为 None。它不是本稿的平方根 NDU/H/STOP 控制器。

因此最低实现增量是一个独立 profile/version 的完整联合动态模型和备份接口，复用 owner 的真实状态/确认/费用顺序，不改写已有 entropic 结果。现成有限前缀解可作为新接口的风险子程序；六例静态成功和这一理论尚不构成真实多模态 decoder 校准、encoder 充分性、随机硬件费用或全神经网络训练的闭合证据。
