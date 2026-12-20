# 附录：公开 partition 变化项的精确分解与误差界

## A. 固定物理坐标，保留原条件信息集

本附录补充 nonlinear_ndu_policy_difference_peer_v1；不修改原 peer、ROOT 初稿或冻结的同 θ 实验。这里只做静态推导，没有执行 mixed evaluator。

设 \(\Omega\) 是固定有限物理叶索引集合，包含原 context、动作／创新前缀、STOP 深度和叶位置。该索引用于比较和积分，不自动成为策略或风险算子可观察的信息。两版 law/payoff 为 \(P_1,g_1\) 和 \(P_0,g_0\)。\(\Pi=(\Pi_k)_{k<T}\) 包含 root 和每个 child 层的公开条件分组；每版内部保持自己的父子信息关系。

正概率公开 cell \(A_k^\Pi(\omega)\) 上的风险条件核为
\[
 K_k^\Pi(\omega,i)=P(i\mid A_k^\Pi(\omega)).
\]
这是原公开条件 law 的表示，不能替换成对隐藏噪声前缀的 conditioning。零概率 cell 不参与该 law 的期望；若混合／交叉对象需要在那里定义核，必须显式给出，不能使用 \(0/0\) 或未计算值。

活动节点使用共同固定 profile：
\[
 \mathcal T_k^\Pi f=F_k^{-1}\{C_{\alpha_k}(K_k^\Pi,f)\},\quad
 C_\alpha(P,x)=E_Px-\alpha\operatorname{Var}_P(x),
\]
\[
 F_k(u)=u+h_k\beta_ku+h_k\eta_ku^3.
\]
终端已扣费用时不再添加阶段成本。若额外确定阶段项随 partition 改变，下面残差必须加入该项的差；CE 内随机支付必须中心化完整分支回报，不能照抄纯 continuation 密度。

STOP 后仅使用恒等延续 \(\mathcal T f=f\)，不新增风险步、费用或 cubic 折扣。两 partition 必须保留停止／活动状态。下面先写固定活动 profile；有恒等补齐时精确式使用原节点算子，统一上界必须容纳恒等节点的常数 1，或保留路径相关系数。

所有实际、混合及交叉值必须有定义并在公共域中。第 \(k\) 层 continuation 的共同区间宽度记为 \(D_k\)，要求
\[
 \alpha_k,h_k,\beta_k,\eta_k\ge0,\qquad 2\alpha_kD_k\le1.
\]
逆函数的公共 Lipschitz 界记为 \(\rho_k\)，固定活动 profile 可取 \((1+h_k\beta_k)^{-1}\)；若已证更窄逆像区间，可用 \(1/\inf F'_k\)。混有 STOP 的统一界不能强行仍取活动节点的严格折扣。

在 root classes 外普通平均的语义下，
\[
 V_T=g,\quad V_k=\mathcal T_k^\Pi V_{k+1},\quad
 J(P,g,\Pi)=E_P[V_0].
\]
所以 root partition 的变化已经包含在 \(V_0\) 和条件 law 内，不能只分析 child。若“全局”目标另有非线性根，需要把它作为额外节点写入图。

混合 \(J(P_1,g_1,\Pi_0)\) 是把候选物理 law/payoff 按基线 partition 条件化的分析 evaluator。它可能不对应任何可实现神经参数、合法可观察策略或可部署模型。实际定义、可计算和策略可实现性必须分开。

## B. 两项精确分解

加减同一个明确定义的混合值：
\[
\begin{aligned}
 J(P_1,g_1,\Pi_1)-J(P_0,g_0,\Pi_0)
 &=\underbrace{J(P_1,g_1,\Pi_1)-J(P_1,g_1,\Pi_0)}
       _{\mathcal E_{\rm partition}}\\
 &\quad+\underbrace{J(P_1,g_1,\Pi_0)-J(P_0,g_0,\Pi_0)}
       _{\mathcal G_{\rm fixed\ partition}}.
\end{aligned}
\]
不需要 partition 稳定或 codec 可微，但三个对象的域、停止规则及条件算子都必须合法定义。

第二项是固定 partition 下真实 law/payoff 的变化，不等于冻结 baseline feedback 的 soft loss 变化。当前 soft graph 使用固定观察和 soft quality，而实际 \(P_1,g_1\) 来自重新生成和 codec；二者还有独立的代理误差，见 K 节。

## C. partition 项的精确残差与望远镜

本节固定 \(P=P_1,g=g_1\)，令
\[
 V_k=V_k^{P,g,\Pi_1},\quad W_k=V_k^{P,g,\Pi_0},\quad
 Z_k=\mathcal T_k^{\Pi_1}W_{k+1},\quad R_k=Z_k-W_k.
\]
\(W_{k+1}\) 不一定对候选的同层观察 partition 可测，但作为公共物理索引上的有限积分对象已定义；这正是混合评价的分析性质。

使用候选公开核 \(K_k^1\)，令两均值都按该核计算，并定义
\[
 Q_k(i\mid\omega)=K_k^1(\omega,i)
 [1-\alpha_k\{V_{k+1,i}-\mu_V+W_{k+1,i}-\mu_W\}],
\]
\[
 c_k(\omega)=
 [1+h_k\beta_k+h_k\eta_k(V_k^2+V_kZ_k+Z_k^2)]^{-1}.
\]
共同域保证 \(Q_k\) 为概率核。前一 peer 的代数直接给
\[
 V_k-W_k=R_k+c_kE_{Q_k}(V_{k+1}-W_{k+1}).
\]
本节终端相同，故 \(\Delta_T=0\)。从初始 \(P\) 出发的辅助链满足
\[
 \boxed{\quad
 \mathcal E_{\rm partition}
 =E_{P,Q}\!\left[\sum_{k<T}
       \left(\prod_{j<k}c_j(H_j)\right)R_k(H_k)\right].
 \quad}
\]
两 partition 不必互为细化。\(Q\) 是分析权重；风险的条件信息由原公开 cells 决定，不能把 \(\Omega\) 的每个隐藏原子另造为风险观察节点。

这是精确命题。后面的界是可核验的充分界，并不宣称所有全局上界都最优或必要。

## D. 局部差只需两个条件矩

固定 \(x=W_{k+1}\)，对同一物理位置令
\[
 m_a=E_P[x\mid A_k^{\Pi_a}],\quad
 v_a=\operatorname{Var}_P[x\mid A_k^{\Pi_a}],\quad a=0,1.
\]
共同 profile 和相同确定阶段项下，
\[
 B_k=(m_1-m_0)-\alpha_k(v_1-v_0)=F_k(Z_k)-F_k(W_k),
\]
\[
 R_k=\widetilde c_kB_k,\quad
 \widetilde c_k=[1+h_k\beta_k+
 h_k\eta_k(Z_k^2+Z_kW_k+W_k^2)]^{-1}.
\]
这里无需对 partition 求导。所有相关 \(B_k\ge0\) 足以推出 partition 项非负；全部 \(B_k=0\) 足以推出该项恰为零。反向不成立，根上可有抵消。

特别是，两 partition 在 \(P\) 正支持上为同一等价关系时差为零，标签可全部重命名。即使分组不同，只要所有相关层对冻结 \(W_{k+1}\) 的条件一、二阶矩相同，也给零差。

固定深度、无额外非线性根、\(\alpha_k=\eta_k=0\) 且 \(h_k\beta_k\) 只依赖层时，塔式法则给
\(J=(\prod_k\rho_k)E_Pg\)，所以所有合法信息 partition 同值。停止深度不同或折扣随节点变化时不能无条件套用；一般 mean-variance/cubic 递归也不满足此 partition 不变性。

## E. 尖锐的单节点 TV 模量

对区间宽度 \(D\)、\(2\alpha D\le1\)，定义
\[
 \omega_{\alpha,D}(\delta)
 =D\delta+\alpha D^2\delta(1-\delta),\quad 0\le\delta\le1.
\]
两个 law 作用于同一个区间变量 \(x\)，TV 为 \(\delta\)，则
\[
 \boxed{|C_\alpha(P,x)-C_\alpha(Q,x)|
 \le\omega_{\alpha,D}(\delta).}
\]
亦可用两个 \(x\)-pushforward law 的 TV，通常更小。

证明：有限 maximal coupling 将 law 拆成质量 \(1-\delta\) 的共同部分和各自质量 \(\delta\) 的不同部分。域内 CE 点态单调，所以要最大化某一方向的差，可将较大方不同部分替换成 \(U\)，较小方替换成 \(L\)。共同部分均值为 \(m\) 时差为
\[
 D\delta+\alpha D\delta(1-\delta)(2m-L-U)
 \le D\delta+\alpha D^2\delta(1-\delta).
\]
反向同理。一个 law 恒为 \(U\)，另一个在 \(L,U\) 的质量为 \(\delta,1-\delta\)，达到等号。因此这是所述域下的尖锐均匀模量。

它改进线性界 \((D+\alpha D^2)\delta\)，且 \(\delta=1\) 时只为 \(D\)。证明用到了单调性，不能外推到任意 \(\alpha D\)。

于是局部 partition 残差满足
\[
 |R_k(\omega)|\le
 \rho_k\,\omega_{\alpha_k,D_k}(\delta_k(\omega)).
\]
如果已有精确条件矩和逆函数区间，可直接界 \(R_k\)，通常更紧。

## F. 条件 cell 的 TV 与 W1 可直接核验

固定 \(P=P_1\)，两公开 cells \(A,B\) 含同一个正概率原子，记
\(a=P(A)>0,b=P(B)>0,c=P(A\cap B)\)。则
\[
 \boxed{\operatorname{TV}(P(\cdot\mid A),P(\cdot\mid B))
 =1-\frac{c}{\max(a,b)}.}
\]
因为共同概率质量为 \(c\min(1/a,1/b)\)。此量对 root 和 child 都适用，并且与标签重命名无关。它要求同一物理 law 上真实 cell 交集，不能以“组数相同”或不对应的 hash 列表代替。

对冻结 \(x=W_{k+1}\) 的条件值分布 \(\nu_A,\nu_B\)，还可取
\[
 |B_k|\le\min\{
 \omega_{\alpha_k,D_k}(\operatorname{TV}(\nu_A,\nu_B)),
 (1+2\alpha_kD_k)W_1(\nu_A,\nu_B)\}.
\]
后一界由任意耦合 \(X,Y\) 的 CE 精确差与密度绝对上界 \(1+2\alpha D\) 得到，再对 \(E|X-Y|\) 取最小。物理组差异大而 continuation 分布接近时，W1 可能明显更紧。raw embedding 距离不能直接替代该效用距离。

若有 cell 质量下界 \(m>0\) 且
\(P(A\triangle B)\le\varepsilon\)，则
\(\delta\le\min(1,\varepsilon/m)\)。
小的全局改变概率不保证每个稀少条件 cell 稳定；没有质量下界时点态 \(\delta\) 可接近 1。

## G. 全局 sup-norm 界与误差单位

令
\[
 \Gamma_k=\prod_{j<k}\rho_j,\qquad
 e_k(\omega)=\omega_{\alpha_k,D_k}(\delta_k(\omega)).
\]
精确式和 \(Q\) 的概率性给
\[
 \boxed{|\mathcal E_{\rm partition}|
 \le\sum_{k<T}\Gamma_k\rho_k\|e_k\|_\infty.}
\]
若有 \(\delta_k\le\bar\delta_k\)，可直接代入
\(\omega_{\alpha_k,D_k}(\bar\delta_k)\)。若根值在同一 root 区间，也可与该区间宽度取最小值。

\(e_k\) 是 CE/RHS 单位，所以包含本层 \(\rho_k\)；若直接使用价值残差 \(|R_k|\)，则只乘此前的 \(\Gamma_k\)。不能把两种误差单位混用。

固定 \(\Pi_0\) 下的真实 law/payoff 第二项也有同类稳定界：局部条件 law 的 TV 贡献上述 CE 项，终端变化额外贡献
\((\prod_{j<T}\rho_j)\|g_1-g_0\|_\infty\)，前提是初始 root 分布相同。若初始分布改变，还须加入初始分布差作用于基线根值的项；不能只因为叶索引相同就省略。

## H. 稀少分组变化的平均界

本附录的有限条件 partition kernel 保持固定 \(P\)：
\[
 \sum_\omega P(\omega)K_k^1(\omega,i)=P(i).
\]
STOP 子集的恒等核也保持对应质量，前提是活动／停止不被 partition 混淆。

记
\[
 b_k=1+2\alpha_kD_k,\quad
 B_k^{\rm occ}=\prod_{j<k}b_j.
\]
精确差分的非归一化占用
\(\lambda_0=P,\ \lambda_{k+1}=\lambda_k c_kQ_k\) 满足
\[
 \lambda_k(\Omega)\le\Gamma_k,\qquad
 \lambda_k(i)\le\Gamma_kB_k^{\rm occ}P(i).
\]
第二式由 \(Q_k\le b_kK_k^1,\ c_k\le\rho_k\) 和 \(P\)-不变性归纳。该不变性是本节额外结构；任意外部 history kernel 不得照抄此 bound。

因此
\[
 \boxed{|\mathcal E_{\rm partition}|
 \le\sum_{k<T}\Gamma_k\rho_k
       \min\{\|e_k\|_\infty,\ B_k^{\rm occ}E_Pe_k\}.}
\]
这比一律取最坏 cell 有用，但仍是充分上界，不是已经算出的真实占用。

若该层交集矩阵为 \(c_{AB}=P(A\cap B)\)，则
\[
 E_P\delta_k=
 \sum_{A,B:c_{AB}>0}c_{AB}
 \left(1-\frac{c_{AB}}{\max(P(A),P(B))}\right).
\]
这个量可由同一叶 law 和两套完整映射直接核验。
\(\omega_{\alpha,D}\) 在该域内递增且凹，故
\[
 E_Pe_k\le\omega_{\alpha_k,D_k}(E_P\delta_k).
\]
保留交集矩阵逐项计算 \(E e_k\) 通常更紧，不必先做 Jensen 放宽。

还可选定一个明确的共同 cell 标签对齐，令
\(\varepsilon_k=P(\ell_k^0\ne\ell_k^1)\)。则
\[
 E_P\delta_k\le\min(1,3\varepsilon_k).
\]
证明：不同标签部分总质量 \(\varepsilon_k\)，TV 至多 1。同标签 \(j\) 的交集质量为 \(c_j\)，其贡献
\[
 c_j(1-c_j/\max(a_j,b_j))
 \le(a_j-c_j)+(b_j-c_j).
\]
左右两类遗漏质量各自求和都是 \(\varepsilon_k\)，合计至多 \(3\varepsilon_k\)。

此平均界不需要最小 cell 质量，但不提供每个 context／稀少 cell 的点态保证。标签对齐必须明确，任意重命名不是 partition 错误；完整交集矩阵比某个标签匹配更可靠。

若另有“好集合上 \(\delta_k\le d_k\)，坏集合的 \(P\)-质量为 \(\varepsilon_k\)”证据，也可给该层贡献界
\[
 \Gamma_k\rho_k\left[
 \omega_k(d_k)+
 (D_k-\omega_k(d_k))
       \min\{1,B_k^{\rm occ}\varepsilon_k\}
 \right].
\]
风险占用的放大不能省掉。真实 rollout 中事件概率小，不等于其 NDU 影响恰好按同一概率线性缩放。

## I. refinement 的差项没有固定符号

两层、无动作、\(F=\mathrm{id}\)、\(\alpha=1/4\)、域 \([0,1]\)。
隐藏中间类 \(A,B\) 等概率；\(A\) 内终端 \(0,1\) 等概率。比较中间单一公开类与细化为 \(A/B\)：

- \(B\) 终端恒为 1 时，原值为 \(45/64=2880/4096\)，细化后为 \(2863/4096\)，差 \(-17/4096\)。
- \(B\) 终端恒为 0 时，原值为 \(13/64=832/4096\)，细化后为 \(847/4096\)，差 \(+15/4096\)。

同一合法 refinement 形式、同 profile 和域，partition 项可正可负。现在是在显式比较两种风险信息结构，所以目标改变被如实计入差项；不能据此声称隐藏细分原本不改变目标。数字为有限有理手算，没有执行实验。

## J. 可认证改善的充分条件；质量门仍独立

若固定 partition 的真实改善有下界
\(\mathcal G_{\rm fixed\ partition}\ge L_{\rm fixed}\)，且
\(|\mathcal E_{\rm partition}|\le E_{\rm partition}\)，则
\[
 J(P_1,g_1,\Pi_1)-J(P_0,g_0,\Pi_0)
 \ge L_{\rm fixed}-E_{\rm partition}.
\]
只有右侧严格为正时，这条路线认证严格改善。若 partition 项可直接得到带符号区间，应直接相加而非强行降格为绝对误差。

它不认证硬质量门。全局 \(J\) 的误差不能代替每个 context×modality 的原 κ；稀少 cell 的退化仍可违反该 cell 的硬门。每个质量坐标须保持真实评估，或另有对应误差与裕量证书。混合 evaluator 的 quality 通过也不意味着候选真实过程通过。

本附录不改变已冻结实验的 eligibility、selection、heldout、资源或部署状态。NDU 提升而原质量门未全过时，仍应保持拒绝选择；不能用新的 partition 分解重新定义原门。

## K. soft 代理到实际目标还需要独立误差项

记实际 \(A_i=J(P_i,g_i,\Pi_i)\)、混合
\(M_1=J(P_1,g_1,\Pi_0),M_0=A_0\)，冻结 feedback/soft quality 目标为 \(S_1,S_0\)。则
\[
 A_1-A_0=
 (A_1-M_1)
 +\{(M_1-S_1)-(M_0-S_0)\}
 +(S_1-S_0).
\]
大括号同时包含 soft/codec payoff 差，以及 frozen feedback 与真实 dynamics/law 差。即使 \(\Pi_1=\Pi_0\)，它也不自动为零。baseline 的 soft 与 actual 本来不同，不能只界候选端而漏掉 baseline 端。

若确有 \(|M_i-S_i|\le e_i\)，则
\[
 A_1-A_0\ge(S_1-S_0)-E_{\rm partition}-e_1-e_0.
\]
直接界两端误差的差可能更紧；没有已证误差时不能预填为零。当前实际实验重新生成和评价两候选，避免把这项未知量冒充证明。

Q32 或其他数值舍入误差应有独立账本：现有实际差区间已含两端传播 margin 时，不重复扣同一误差；本分析若用未量化 \(g\) 而输入只有 Q32，就需补相应传播界和共同域条件。partition 差与数值舍入差不能混称。

## L. 稳定性与细时间网格

最强的零 partition 差证据是所有正概率物理前缀的公开等价关系不变，而不是每个 public key 的字面字节不变。全部标签可重命名，partition 仍相同；仅组数相同却不能保证等价关系相同。

要在参数邻域证明稳定，需要对相关 argmax、codec 舍入、合法动作和 root/child 合并建立有效分离裕量，保证更新不越界。参数范数小或 embedding 接近并不足够。有限两个候选之间可以比较完整物理前缀到公开类的映射；那是实现对象的功能事实，不自动证明邻域可微。

深度或 \(h\to0\) 时，
\[
 B_k^{\rm occ}=\prod_{j<k}(1+2\alpha_jD_j).
\]
若 \(\alpha_jD_j\le C h_j\) 且总时间有界，则
\(B_k^{\rm occ}\le\exp(2C\sum_{j<k}h_j)\)。
固定每步 \(\alpha D\) 时不能使用这条连续时间一致性结论。误差之和也要求每步 partition 偏差足够小：约 \(1/h\) 步、其他常数有界时，统一 \(o(h)\) 的逐步误差可令总和趋零；仅“趋零”不够，\(O(h)\) 一般只能给有界且未必消失的总误差。

本附录没有执行 mixed evaluator、model forward 或测试。若以后计算混合值、条件矩或交集证书，应另行固定该有限分析的输入、源码、预算与实际输出身份，不能记作旧冻结实验中不存在的步骤。
