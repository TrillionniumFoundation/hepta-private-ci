# 被选 action 的真实观测怎样进入全局 NDU 训练

本推导连接当前 owner terminal 数据与尚在实现的 masked head 数值核。已知数据每条只观测一个 action 的结果；不构造未观测 action 的标签，不将一组 evidence digest 当成监督语义。以下分别给出可识别的目标、有限风险 proper loss、零风险 ridge 和部署后误差界。没有在本文中执行新的训练实验。

## 1. 数据与目标的最低条件

令 H 表示决策时实际可见的信息，A 为实际执行动作，X 为该动作之后、按固定目标与固定策略版本定义的随机 target。行为机制为 beta(a|H)。训练记录至少要冻结：原输入/feature 来源、动作含义、episode 与参数/策略版本、偏好与效用单位、target 的事件来源及观测时点、已扣和未扣的真实费用、合法动作集合。

若要学习同一 H 上多个动作的条件目标，相关动作需要正的观测概率；数值上某个 action 有样本也不保证所有相关状态都被覆盖。对已有数据，条件分布 P(X|H,A=a) 是其行为机制与信息条件下的目标；将它解释为更换动作后的受控转移，还需适当的可观测状态及条件独立性。未记录的混杂因素不能靠 ridge 正则解决。

真实 Decision/Outcome 的配对解决“谁执行了什么、之后观察到什么”，但不自动给出相同输入在其他动作下会发生什么。没有覆盖时，可构造两个生成系统在全部已观测动作上完全相同，而在未观测动作上分别得到高收益和低收益；任何只读这些记录的训练算法无法区分它们，因而不能同时保证两个系统上的最优动作。保留旧权重是一个明确的工程处理，不是对未观测 action 最优性的证明。

## 2. Masked loss 可以学习条件 CE，无需填造向量标签

对固定风险 eta>0，定义

\[
\ell_\eta(q,x)=
\frac{e^{\eta(q-x)}-1-\eta(q-x)}{\eta^2},
\qquad
\ell_0(q,x)=\frac12(q-x)^2.
\tag{1}
\]

给定 H=h,A=a，假设所需指数矩存在且允许微分进入期望；有界 X 和有界候选 q 足够。条件总体损失的导数与二阶导数分别为

\[
\partial_q E[\ell_\eta(q,X)|h,a]
=\frac{e^{\eta q}E[e^{-\eta X}|h,a]-1}{\eta},
\quad
\partial_{qq}E[\ell_\eta(q,X)|h,a]
=e^{\eta q}E[e^{-\eta X}|h,a]>0.
\tag{2}
\]

因此唯一无约束极小点恰为

\[
q^*(h,a)=-\frac1\eta\log E[e^{-\eta X}|h,a],
\qquad q^*_0(h,a)=E[X|h,a].
\tag{3}
\]

对每条真实样本仅更新 q(H,A) 即可形成 masked 目标。没有被选中的其他 action 不产生该样本的损失项，而不是产生标签零。

如需在同一历史分布下按预先声明的 action 权重 nu(a|H) 优化，且 nu 的支持包含于 beta 的支持，可用已知真实倾向权重 w=nu(A|H)/beta(A|H)。直接条件求和得到

\[
E\!\left[w\ell_\eta(q(H,A),X)\mid H\right]
=\sum_a\nu(a|H) E[\ell_\eta(q(H,a),X)|H,A=a].
\tag{4}
\]

这只是更换 action 加权分布的恒等式，不能修复隐藏混杂、缺失支持或错误的 target 策略版本。若 beta 未记录，不能从最后的样本计数假装已知逐状态 propensity。使用共享有限参数时，不同权重也会改变投影目标；仅在能逐个 h,a 自由表示且权重为正的总体问题中，权重不改变 (3) 的条件最优点。

实际数据可以随历史适应采集。下面的 Gram 和残差恒等式是确定性代数，不需要 iid；但有限样本泛化、置信界和独立验证必须另用相应独立样本或鞅条件。训练损失小、线性系统残差小，都不单独证明真实策略收益。

## 3. Target 必须是同一全局目标下的延续值

对固定生成参数和固定后续策略 pi，若完整总回报的递归形式为 R=r+D R'，风险状态为 eta>=0，随机折扣 D>=0 且 eta D 落在已定义的风险域内，并且 r,D 在下一次动作之前已观察，则 entropic profile 的一步 target 为

\[
X^\pi=r+D\,U^\pi(S',\eta D),
\quad
Q^\pi(s,a,\eta)=\mathrm{CE}_\eta[X^\pi|s,a].
\tag{5}
\]

这里 D=0 时采用 eta=0 的已定义延拓，且 D U=0。U 的 terminal 来自实际完整 output bundle 的共同质量和全部费用。它可以包含音画对齐、跨模态一致性、完成条件和失败结果；不是某个局部 head 的代理分数。公式 (5) 需要可观测、充分的下一状态以及所用递归的可积性和动态规划条件。隐藏 D 不能直接成为下一 actor 的输入。

如果 X 是某次行为策略 beta 实际完整 rollout 的 terminal return，式 (3) 直接学习的是这组行为 continuation 对应的值。它不会仅因变量改名就成为当前候选 pi 或最优策略的值。可行连接包括：用固定 pi 真正执行的完整回报；在可靠受控 transition 上使用固定 target critic U^pi；或在满足支持、信息和可积性条件时使用明确的完整轨迹修正。只有单步 action propensity 修正不能自动更换未观测的整个未来策略。

若实际使用 Uhat，且在所有涉及下一状态有 |Uhat-U^pi|<=e、0<=D<=dbar，则由 CE 的单调性和平移性质，

\[
\left|\mathrm{CE}_\eta[r+D\widehat U]
-\mathrm{CE}_\eta[r+DU^\pi]\right|\le\bar d e.
\tag{6}
\]

这项误差还要与 feature 表示、联合 law、数值解和 argmax 误差一起传到最终策略价值。复用旧 critic 不会免除其误差。

一般依赖 (U,Z) 的 NDU driver 使用相应 BSDE/递归算子；(1) 只针对明确的 entropic CE profile。MSE 是 eta=0 的条件均值目标，不能作为任意一般 NDU 的无偏目标。前面已发布的敏感度方程说明，非零参考参数或不同 driver 的边界导数也未必是负半方差。

## 4. 可实施的零风险 masked ridge 核

令 Q=2^24；feature 原字为 z_i，其中包含常数 bias Q；target 原字为 y_i，参数原字为 t。实际实数分别为 z_i/Q、y_i/Q、t/Q。对一个 action 的 N>0 条真实数值行，冻结 prior t0，选正整数 P，lambda=P/Q，优化

\[
J(t)=\frac1{2N}\sum_{i=1}^N
\left(\frac{z_i^\top t}{Q^2}-\frac{y_i}{Q}\right)^2
+\frac{P}{2Q}\left\|\frac{t-t_0}{Q}\right\|_2^2.
\tag{7}
\]

这里 bias 也正则化；若另选不罚 bias 的 profile，必须重新给出最小特征值与解的存在条件。定义整数充分统计

\[
G=\sum_i z_i z_i^\top,\qquad h=\sum_i z_i y_i.
\]

连续参数的唯一极小点 t* 满足

\[
(G+NPQ I)t^*=Qh+NPQ t_0.
\tag{8}
\]

不同 action 各有自己的 N,G,h；未观测 action 保留 prior，而不把无样本解释成零回报。批次合并必须检查全局 sample identity 不重叠，且特征布局、target 单位、prior 和 profile 相同。

浮点 Cholesky 可用于产生候选；实际部署后权重为整数 that，采用显式 ties-to-even 量化，并遵守 CellHead 的原参数界。真正验证使用 checked 整数运算计算

\[
R=G\widehat t-Qh+NPQ(\widehat t-t_0).
\tag{9}
\]

因为 G 半正定且 NPQ>0，矩阵的最小特征值至少为 NPQ，所以

\[
\|\widehat t-t^*\|_2
\le\frac{\|R\|_2}{NPQ}
\le\frac{\sum_j|R_j|}{NPQ}.
\tag{10}
\]

对最后一项作整数向上取整得到 raw 参数单位的保守界；实数参数误差再除 Q。不能将浮点 Cholesky 的内部 residual 当成精确值。任何整数溢出、非有限候选、越界量化、过大部署后误差均须拒绝。误差界衡量当前固定 empirical ridge 问题的数值解，不等于无正则总体 CE、全局 NDU 或最终策略损失。

这个数值核可在目前 <=64 feature、<=16 action 的明确布局内更新真实 CellHead 的 A 个 action 行，逐字保留 value、uncertainty、阈值和未观测 action。最高 512 维的 F32WordCell 布局需要另一个明确实现或已声明投影，不能静默截断。gated worker 的 drive/prediction ABI 也需要独立的映射与监督。

## 5. 参数误差与最终 NDU 改善之间，还需一个接受条件

下面给出能同时容纳策略调整和生成参数更新的有限时域条件。旧策略/生成参数的递归值为 V_n，候选的真实递归算子为 T'_n，其实际值满足 V'_n=T'_n V'_{n+1}。两者必须在共同语义的信息状态、外部目标、预算和终端规则上比较；仅仅 hidden width 相同并不建立这种对应。这里 T'_n 已含候选实际执行的反馈策略，不是在每一步另选一个不属于候选网络的自由控制。

假设 T'_n 在以下用到的有界 continuation 及其常数平移上有限、单调，对 sup 范数具有常数 dbar_n>=0 的 Lipschitz 性。取 delta_n>=0，终端满足 V'_N>=V_N-delta_N，并且所有相关状态上

\[
T'_n V_{n+1}\ge V_n-\delta_n.
\tag{11}
\]

定义 E_N=delta_N、E_n=delta_n+dbar_n E_{n+1}。则候选真实价值满足 V'_n>=V_n-E_n。证明只需逆向归纳：若下一步成立，则单调性和 Lipschitz 性给出 T'_n V'_{n+1}>=T'_n V_{n+1}-dbar_n E_{n+1}，再用 (11)。所有 delta 都为零时，得到真正的非降价值结论。一般 NDU 需自身具备所用比较性质，不能从熵特例直接推及所有 driver。

当只更换反馈动作、生成转移与目标固定时，(11) 退化为基于旧 continuation 的策略改善条件。若一个 critic 对所有涉及动作的旧 Q 值都有统一误差 e，那么仅接受满足 Qhat(new)-Qhat(old)>=2e 的动作变更，即保证真实旧-continuation 优势非负；actor 必须能按该规则实际执行。若改变了生成参数，必须评价新的 T' 对旧 continuation 的作用，旧 kernel 下的动作排序不够。

因此，masked ridge 的精确残差可以关闭“所声明 empirical 数值问题是否求对”的缺口；独立状态覆盖、目标误差、联合 law 误差以及候选 (11) 的评价仍各有工作。若只在有限测试状态上成立，就只能报告这些状态及其数据来源下的结果，不能推出所有自然输入的统一非降改善。已有 encoder 压缩误差也可按其独立推导的界加入 delta。

## 6. 下一条真实接线

目前最窄路径是：从同一 owner 的历史 admission 读出原 frozen features 和 operation/request 绑定；补齐并验证 Cell operation 与 Ledger Decision 的来源关系，再配对真实 Decision/Outcome；冻结目标、策略版本与费用语义；构造 selected-action 数值行；实际求解和量化；以独立后续任务评价新候选，再按原 bundle/registry owner 采用与回滚。现有 Memory/Generator 来源机制可作为实现基础，但目前还没有上述 Cell operation 的 typed 关系。

数值模块不能替代这个数据 join，也不能填造其内存、耗时或训练步数。将它纳入 CellUpdate 时，需要真实观察这些费用，并明确哪些 action/head 行被更新。这样才能逐步把已有的 owner、安全恢复、条件估计与全局输出目标连接为训练循环。
