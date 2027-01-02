# 从固定 head 到完整轨迹价值

本稿是 Selected704 结果后的下一研究建议，不修改原预注册、候选或结果。无新 solver、模型、score、RNG、H 或 ref 操作。

## 1. 最优性对象

原 12 维优化解决固定 384 TRAIN 的正则化平方目标与原379约束，不是分类正确率或经济NDU。实际新704个分数已经闭合原F64消费者；primary两族均与current零动作变化。64流已暴露，只有32个独立镜像对，每族16对。

经验目标为冻结的半MSE加锚中心正则项：J(a)=Σ_i(b_i+d_iᵀa−y_i)²/(2·384)+(λ/2)Σ_h D_h(a_h−a0_h)²，λ=1/256，D_h沿用原两列RMS平方和。这里a0是current系数，不是zero-posterior parent。物理old48固定、current动作保护与zero-posterior parent预算分别成立。已有很小的代理gap只表明继续优化同一目标的余量小。若Hessian Q≥μI，gap ε最多先给 ||a−a*||₂≤sqrt(2ε/μ)；再结合特定行特征与真实浮点误差才能排除符号改变。它不产生分布外或收益界。本稿不重算gap/μ/margin。

## 2. 完整支付

固定受控轨迹、信息law、时钟与策略w：
\[
G_w=G_{\rm terminal}+\sum_{t<\tau}(r_t-c_t^{obs}-c_t^{exec}-c_t^{reset}-c_t^{funding}-\cdots).
\]
未知费用不填0。log wealth需另定净财富与正值条件，不是现金PnL线性换单位。
\[
F(G)=EG-\beta\Delta(\sqrt{1+\operatorname{Var}(G)/\Delta}-1).
\]
当前末端Z的−1/0回报不包含金融执行、query/reset或continuation费用。

必须先绑定环境/信息law、全部动作转移与资源、实际字段/行为身份、生效时点、终止规则和反事实来源。单条旧策略轨迹不自动支持替代动作后的支付；704末端分数不足以补造全轨迹。无可信coupling/模型/离线支持时，保留未知。

## 3. 精确 NDU 到共同 terminal utility 的桥

令 \(k=\beta\sqrt\Delta\)。对 \(G\in L^2\)，
\[
F(G)=EG+\beta\Delta-k\sqrt{\Delta+\operatorname{Var}(G)}.
\]
由 \(\min_mE(G-m)^2=\operatorname{Var}(G)\) 和 \(\min_{s>0}(s+z/s)=2\sqrt z\)，
\[
F(G)=\sup_{s>0,m\in\mathbb R}
\left[E\left(G-\frac{k}{2s}(G-m)^2\right)
+\beta\Delta-\frac{k}{2}\left(s+\frac\Delta s\right)\right].
\]
β>0时紧辅助值为 \(m=EG,\ s=\sqrt{\Delta+\operatorname{Var}(G)}\)；β=0退化为均值。固定共同(s,m)，终端效用 \(U_{s,m}(z)=z-k(z-m)^2/(2s)\) 可直接进入完整控制目标。

这不是“每时刻重新算条件NDU再贪心”：后者通常改变原precommitment目标。上确界层面 \(\sup_\pi F(G_\pi)=\sup_{\pi,s,m}\Psi(\pi,s,m)\)，不是任意交替优化全局收敛保证。在基线紧辅助值处，候选完整Ψ严格提高才可推出F提高；近似/采样值另扣求解、模型、统计误差，不能用训练loss代替。

## 4. continuation Q 与 RESET

若充分的受控Markov状态存在，状态应含belief、累计净支付z、剩余预算、时钟、仓位/现金/未决承诺及必要policy memory。这里不声称当前48维已有这些量。

固定共同(s,m)时，终止分支用 \(U_{s,m}(z+G_{\rm terminal})\)，其他分支
\[
Q_t(S_t,u)=E[V_{t+1}(S_{t+1})\mid S_t,u],\qquad
V_t(S_t)=\max_{u\in\mathcal A(S_t)}Q_t(S_t,u),
\]
即时费用进入z的更新。状态充分性、转移、收益核和资源都须绑定。

任意逐状态max所得策略类通常大于共享参数神经策略类。它可作oracle或teacher，不能宣称已经由同一组shared weights实现；实际共享策略还要评价完整支付。

RESET有两种不同语义。只重置内部记忆时，世界latent law不会回到prior，必须在真实条件law下评价重置后的受限记忆策略；没有资源/计算限制收益时不能预设忘记信息有价值。真实环境干预/重启则必须绑定新转移、费用、耗时和权限。两者都不能用原action-independent旧轨迹冒充改变后的law。

## 5. 表示与权重共享

当前二元Z的0–1/proper-score最优预测只需q(Z)。full q(h,z)可能影响未来转移、信息价值和停止，但需任务核证明。原q(h,+)+q(h,−)=q(h)，不是每对等于1。对非负a：
\[
\sum_h a_h(q_{h+}-q_{h-})
=E[Z]\sum_h a_hq(h)+
\sum_h a_h(q_{h+}-q_{h-}-q(h)E[Z]).
\]
系数全部相同时关联项求和为0。Gaussian摘要不能reshape成12假设，更不能直接命名continuation Q。

同一参数若参与belief更新、readout和continuation，必须逐处列明共享关系、state/clock/generation/backend。冻结feature后优化head是受限干预；改变belief参数后也不能继续把旧缓存当新模型实际轨迹。

## 6. 完整目标进入 shared weights

若同一外生概率空间上的G_w可微且可交换导数与期望，记μ=EG、v=Var(G)：
\[
\nabla_wF=
E\left[\left(1-\frac{\beta(G-\mu)}{\sqrt{1+v/\Delta}}\right)\nabla_wG\right].
\]
∇G须包括状态、belief、各次动作与费用的全部参数路径；冻结一条路径应标为偏导或近似。

若使用离散动作随机策略、收益核不显式依赖参数，满足支持/可微/可积条件时：
\[
\nabla_wF=
E\left[\left(G-\frac{\beta}{2\sqrt{1+v/\Delta}}(G-\mu)^2\right)
\nabla_w\log P_w(\omega)\right].
\]
确定性sign/stop/reset通常不适用普通pathwise微分；STE、连续放松与有限差分都是另一个明确方法，不能将阈值导数置0后声称得到完整策略梯度。本稿未实现或执行训练。

## 7. 可解形式与实际限制

若固定有限law p下完整支付真为 \(G_j(w)=r_j+v_j^\top w\)，并且域可有限SOC表示，则
\[
\max \mu+\beta\Delta-\beta\sqrt\Delta\,t,\quad
\mu=\sum_jp_jG_j(w),\quad
\|(\sqrt\Delta,\{\sqrt{p_j}(G_j(w)-\mu)\}_j)\|_2\le t
\]
是SOCP。阈值、停止、reset或权重依赖的occupancy通常破坏仿射前提；固定旧action trace的局部仿射模型不代表整个策略域。

若两策略在所有相关历史执行相同动作、停止、reset和费用核，且共用同一外生噪声，完整支付逐路径相同，NDU也相同。本次只有末端动作相等，尚无全部中间决策等价；下一完整轨迹诊断应保存首次控制分歧。

不得引入可自由降低支付的hypograph来骗取低方差；这类松弛必须另证范围内序单调性与精确性。

## 8. 真实收益的接受门

可信共同coupling上，X,Y∈L²，记a=E(X−Y)、b=||center(X−Y)||₂：
\[
|F(X)-F(Y)|\le|a|+\beta\sqrt\Delta\,b
\le\sqrt{1+\beta^2\Delta}\|X-Y\|_2.
\]
标准差反三角不等式、风险对标准差导数≤β√Δ及均值/中心正交即给此界。若两支付只在控制分歧事件上不同、同一支付盒宽R，则L²差≤R√Pr(分歧)。费用无界、动作改law或无coupling时不能直接套用。

候选接受应两侧扣界：
\[
LCB(F_{\rm cand}^{proxy})-\epsilon_{\rm cand}>
UCB(F_{\rm base}^{proxy})+\epsilon_{\rm base}.
\]
数值、模型/coupling、统计和完整费用误差分别列出，未知不填0。Brier/NLL/logit/经验目标gap不是这些误差。

## 9. 最小后续路线

先做下节decision-cell可达性诊断，区分原域表示限制与平方目标错位；它仍不是NDU实验。

随后固定current/selected及同一个因果router，保存全时钟、可见观察、belief/state/字段身份、全部分支/预算/费用/终止、首次控制分歧、完整G/G²和paired差。没有现成Q路由时明示缺失，不加任意sigmoid把score变成概率。可先在已暴露完整合成流上检查机制，但当前末端子集不足以恢复全时序；原完整流和filter源需另绑输入、另获计算准入。

主比较先保持同一表示、共享参数域与信息预算，只改变原平方目标和完整支付目标；joint/marginal放在同一已接线目标下作次级辨识。保护域若改，单列新域对照，不同时改变容量、目标、保护再归因于算法。

新的确认集必须在新标签前冻结seed、law、horizon、费用、βΔ、初态、reset、预算、模型/字段与选择规则。旧64流继续暴露。镜像cluster r保存
\(A_r=(G_{r,+}+G_{r,-})/2,\ B_r=(G_{r,+}^2+G_{r,-}^2)/2\)；
uniform-member第二矩用B_r，不能用A_r²。新预声明配对统计以独立cluster为单位；不事后对旧结果增加显著性声明。

完整资源不能只写rollout数：belief更新、规划分支、训练/反传/求解/投影、统计、持久化与失败都计账；有限规划深度不冒充完整Bellman最优。正常云优先，历史UNKNOWN沿原身份恢复。生产服务/订单/现场RESET和采用均不属于本方案。

## 10. Decision-cell：原379域中的30条未保护TRAIN

这是下一项更小、能直接回答“表示不可达还是平方目标错位”的实验。只用已保存原TRAIN/域，不新采样、不调用encoder/filter。30条未保护行是15个镜像对，但不能未经精确对称/浮点偏差审计就把30个约束合并成15个。

记原域 \(P=\{a:c+Aa\ge0\}\)，12个a非负、old48固定、原parent预算4。对未保护行i，理想readout
\(f_i(a)=b_i+d_i^\top a\)，truth符号 \(y_i\in\{-1,+1\}\)。
当前字段只在本轮真实consumer下确定了动作；理想有理符号不能代替实际binary64 readout。

### 10.1 三种可行性，必须分开

若已从固定消费者源码和实际backend前提获得统一向外误差
\[
|\widehat f_i(a)-f_i(a)|\le e_i(a)=e_{i0}+e_i^\top a,\quad e_{i0},e_i\ge0,
\]
则构造三组affine signed margins：

- ideal：\(g_i^I=y_if_i\)；
- sufficient：\(g_i^S=y_if_i-e_i\)，下界实际signed margin；
- necessary outer：\(g_i^N=y_if_i+e_i\)，上界实际signed margin。

误差前提未资格时，S/N结果仅条件性。可复用已审Γ/次正规包络，但不能把版本/CPU名称等同于FENV/实际dot路径证明，也不能用exact有理数符号当actualscore。新的F32候选还需原379全检、old48逐字、预算4及原消费语义。

对每组k∈{I,S,N}，只求一次
\[
\delta_k^\star=\max_{a\in P,\delta}\{\delta:g_i^k(a)\ge\delta,\ i\in U\}.
\]
原正成本预算使a有界，P已知含锚；U非空，δ最优值有限。三个LP都不是二次代理目标。

- 若δ_I>0，有理连续域存在同时strict-correct的点；不保证F32可存储或actualcorrect。
- 若δ_I≤0，不能同时得到理想正signed margin；仍须处理实际负标签允许零分和浮点误差。
- 若δ_S≥预冻结μ>0且对应F32字段复核通过，得到全部30的actual正margin充分证据。
- **δ_S≤0仅说明这条充分内界未找到保证，不证明12维表示不可能。**
- 若δ_N<0，连actual正确的必要闭包都不可行，才可排除全30同时正确（在误差前提和原域内）。δ_N=0保留边界UNKNOWN，不能忽略正标签严格>0、负标签允许≤0的差异。
- 若目标只是μ-margin，upper δ_N<μ排除的是该margin，不自动排除0–1正确。

### 10.2 独立精确 primal/dual 检查

对于任一组 \(g_i=\beta_i+v_i^\top a\)，保存原字有理primal、所有379+30 slack，以及非负dualν、λ，满足
\[
A^\top\nu+\sum_i\lambda_i v_i=0,\qquad \sum_i\lambda_i=1.
\]
则
\[
\delta\le U=\nu^\top c+\sum_i\lambda_i\beta_i.
\]
独立checker必须遍历全部行、拒重复/越界/bool索引、缺省乘子严格补0，并核非负、stationarity、互补性、目标上下界。本次源码采用有界精确有理active-set proposer；答案仍须独立全有理检查。未取得该检查通过不宣称最优或不可行。

若固定要求δ≥μ且U<μ，上式立刻给原行的Farkas负组合：
\(\nu^\top c+\sum_i\lambda_i(\beta_i-\mu)<0\)。
保存每个非零乘子的原row_id/role以及是379域行还是新truth行。正乘子支持是冲突证据，**不自动是最小冲突，也不是最大可纠正子集**。

### 10.3 最小有界计划

主阶段上限3次LP提案（I/S/N）和3次独立全有理检查；不能暗中多次调整μ、容差、参数或重提。另可预声明至多13次删一行试验，只在已验证负组合的新truth支持中按原row_id顺序进行，逐次用同一域检验；未知求解保留UNKNOWN。仅全部相应判定闭合时才称不可约冲突。此数目利用13维LP基本dual可选至多13非零项的结构，但实现不应伪造这种稀疏性：若实际已验证支持超过13，停止在原支持或另冻预算，不自动多跑。

这给“所有30是否可能”及小冲突支持，不能冒称求得最大正确子集。最大子集是不同的有限组合问题：30个布尔选择（只有精确镜像等价资格后才可合并），须另冻branch-and-bound节点上限、有效big-M或显式冲突约束，并保存上下界；超时/未遍历完只报告已证上下界。不能从一次冲突声称全空间最多仅修复某几行。

源完成后再固定实际solver依赖、每次CPU/wall、证据总量和失败规则。当前没有运行LP、Farkas重构、删除试验、F32候选生成或新C.score。classification可达性仍不等于NDU收益；它只决定下一步应换目标、换表示/保护域，还是先补数值资格。


## 11. 本次最小源码范围

配套 DECISION_CELL_METHOD_ZH.md 和 PROTOCOL.json 只实现3次LP与3次独立检查；没有实现或暗中计入10.3的可选删除试验/最大子集搜索。源级core已冻结，one-shot owner与实际runtime准入另行审核，当前执行0。354中固定332正确/22错误给同TRAIN分类上界362，selected348最多尚可修14；该上界以实际动作保护为前提，不证明可达到或NDU收益。
