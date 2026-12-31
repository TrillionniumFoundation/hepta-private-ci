# γ=1 参考图上的策略与参数联合有限改进

## 1. 目标与本次增量

本包沿用父 f0305858 的同一个算子：γ=1、h=1/4、β=1/2、计算单价 P=1/2000、时间单价 C_T=1/1000、外部请求 μ=(1/2,1/2)。不修改物理核、13 个 θ、预算、Stop/Reset/Flow 时点，也不把旧 γ=0.8 值或排名转贴到新目标。

本次改变的是搜索对象。父实验主要比较同一个已登记策略 π_fixed 的 13 个参数值。本包对每个 θ 都计算完整 Bellman 最优包围，再把其 first-max-lower 标签视为一个完整可行策略 π_θ，重新用这个策略自己的 children 计算 own value。标签不是精确最优性证明。随后对各自冻结的 π_θ 计算 moment JVP 与独立 q/ψ 反向；不对 argmax 或策略选择程序求导。

根报告的父实际显示基点 fixed-own 与可行优化策略之间约 0.0812 的差距，远大于已观测固定策略参数步约 2.3e-5。本包将重新计算基点 fixed-own 与基点 π_0 以直接证明策略收益；这些近似历史数字不作为新数值输入或验收常数。旧不利参数方向及旧 γ=0.8 的质量下降记录保持原件，不删除或改判。

## 2. 有限可行类、Bellman 和包围

每个 θ 的图有 564 个当前历史状态、814 个合法动作槽。Stop 终止；Flow 降 n；Reset 保持物理时钟与 n，严格降 fuel，消耗预算、回同 θ origin 并 carry raw。所有动作的 rank 严格下降。合法 mask 不随 θ 改变；每个完整策略在每个状态选一个合法动作，构成有限集合 Π。

固定策略递推为

\[
V_i^\pi=\begin{cases}
g_i-P,&\text{Stop},\\
V_j^\pi-P,&\text{Reset},\\
G^+_{h,\beta}(p_i(\theta),(V_{j_e}^\pi-r_eP)_e)-P-hC_T,&\text{Flow}.
\end{cases}
\]

Bellman V* 在每个状态取所有合法动作的最大值，所有 action 都使用 V* 的 children。rank 归纳和 G+ 单调性给 `V^π≤V*`；有限动作逐状态取得最大值，所以存在一个完整可行策略同时达到全状态最优。根目标是 μ 加权的两请求值，setup 费用保持父输入原字。

同样的归纳证明有理下/上区间递推包围精确 V* 与 V^π。对 max 使用 max(lower)、max(upper)；own 只取其固定选择，必须使用该 own 表自己的后继。原 G+ kernel 对每行保留完整 active-prefix 和两个 outward Q96 根见证；reader 独立核全部动作、后继和平方关系。

父费用容量证明对所有合法策略成立：`-1-bP-nhC_T≤V≤0`，净子值振幅≤803/800。因此 β=1/2 时正部风险密度至少 797/1600，G+=G0 对整个参数盒内这些 own 策略成立。该事实允许光滑固定策略导数；并不使 max 在并列处光滑。

## 3. 每点策略证书与有限参数集上界

设 Bellman root 区间为 `[L_i*,U_i*]`，由展示标签重评的可行策略 root 为 `[l_i,u_i]`。则

\[
0\le U^*(\theta_i)-U^{\pi_i}(\theta_i)
\le U_i^*-l_i.
\]

同时可保存下界 `max(0,L_i*-u_i)`。必须检查上界非负；空证书拒绝。使用 own upper 代替 optimal upper 是错误的。

对严格登记的 13 点集合 Θ_reg，令 `L_reg=max_i l_i`、`U_reg=max_i U_i*`。则有限集合上的真正最优值属于 `[L_reg,U_reg]`。提交策略的缺口上界为 `U_reg - submitted_own.lower`。这不证明整个连续参数盒 [-1,1]^3 的全局最优，也不证明共享神经 actor 能表示所有历史查表策略。

## 4. 两个分开的改进门与 HOLD

基点 θ0=(0,0,0)，当前完整策略为原 π_fixed。首先计算其 own 区间 `[l_f,u_f]`。由于它可行，真值也≤U_0*；可合法收紧为 `[l_f,min(u_f,U_0*)]`，空交拒绝。

参数候选 i 的强门是

\[
l_i>U_0^*.
\]

它证明该候选的可行 own 值严格超过基点所有参考策略的最优值，不依赖 fixed-policy 排名。保存 gain 区间 `[l_i-U_0*,u_i-L_0*]`，并完整保留所有 12 个候选，不删除不利或未决值。选通过门的最大 gain lower，精确同值取登记先后。

若无参数候选通过，独立检查基点策略改进 `l_0>min(u_f,U_0*)`。通过则只提交 θ0 与 π0，状态为 POLICY_ONLY_IMPROVEMENT，参数门仍明确 HOLD。两个门都未通过则保持原 θ0、π_fixed，完整 HOLD。不能强行从不确定的最优标签或导数符号提交更新。

如果参数门通过，其 own 值也严格超过原当前 π_fixed，因为原当前真值≤U_0*。对质量、计算费、duration、时间费及风险分别保存与基点 π0 及原 π_fixed 的差；NDU 改进不等价于质量改进。

## 5. 固定策略梯度、并列及 Danskin

固定完整历史策略 π 后，原 physical primitive 的 dp、dquality、origin/reset 导数均是同一 history 的共享 θ 总导数。原 moment 路径逐点使用 dmean、dsecond；反向使用

\[
q_e=p_e[1-\beta(v_e-m)/S],\qquad
\psi_e=v_e-\beta(v_e-m)^2/(2S),\quad S=\sqrt{1+\operatorname{Var}/h}.
\]

每个 Flow 的全导数为 `Σq_e dv_e+Σψ_e dp_e`，`Σdp_e=0`，可中心化 ψ。Reset 的 value adjoint 系数为 1；origin 的共享 θ 路径已在后继 primitive 总导数中，禁止再次沿物理 parent 累计。时间和单价固定，其直接切线为零；期望成本的 law 切线仍存在。

新的两方向模块仅放开“必须等于旧 π_fixed”这一身份限制，改为完整已重评可行策略，加入完整 policy identity。数值公式保持父源码原字。它们给的是 `∇U^{π_i}(θ_i)`，不是无条件的 `∇U*(θ_i)`。

有限 Π 下，所有固定策略函数在此严格支持邻域 C1，所以

\[
D U^*(\theta;d)=\max_{\pi\in\arg\max_\Pi U^\pi(\theta)}\nabla U^\pi(\theta)\cdot d.
\]

证明：非活动有限策略与最优值有正间隔，充分小步下仍不活动；对剩余活动策略取一阶展开的有限最大。并列时通常不存在一个对所有方向共用的普通梯度。区间 first-max-lower 标签不保证属于精确 argmax，因此不能直接套此公式。

另保存每个多动作状态的 strict margin：所选动作 lower 减所有竞争动作 upper 的最大值。所有这些 margin 都严格正时，所选完整策略在全状态唯一且由连续性在邻域保持，才可把其梯度同时解释为 Bellman 梯度。未证明此条件时，保留 frozen-policy 标记，不删并列或近并列记录。

## 6. 实现与未闭合范围

新 producer 进行 13 次独立 build_graph，不加载旧保存图或旧值。每点完整 OPTIMAL、SELECTED_OWN、费用 ledger、分解、moment 和 reverse 均保存；基点另外完整原固定策略 own 及分解。独立 reader 不导入 builder、producer 或新 root routine，从原保存 graph 重建全部关系并核所有有向根见证。

提交的只是该参考模型的三 Fraction 参数与完整历史策略表；不改模型权重。在线查表只能读取当前请求和已经发生的 action/atom/reset 历史，不读取未来质量或 optimal label。策略在新 θ/图/费用目标下必须重新构造和验证，不能从本登记集外泛化。

本包不宣称 FBSDE/PDE 收敛、硬 codec 梯度、真正设备成本校准、连续 θ 全局求解或全模态训练已完成。actual/root approval 均留空，所有失败与 HOLD 需要完整保留。
