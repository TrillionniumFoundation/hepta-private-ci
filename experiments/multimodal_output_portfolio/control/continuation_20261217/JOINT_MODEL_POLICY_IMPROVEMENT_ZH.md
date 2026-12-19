# 联合更新 encoder、generator 与 policy 的有限步改进合同

状态：数学推导与可审接口，未执行 AST、模型、积分、抽样或新实验。
本页比较两个已冻结候选 i=0,1，其中 omega_i 决定 encoder/生成与终端完成 law，theta_i 决定实际 policy。
目标是验证这一对候选的 root value 改进，不是证明全神经参数类的全局最优或 SGD 收敛。
已有局部策略替换证明 [1] 固定生成核；本页补上核、状态、可行集与终端共同变化时的项。

## 1. 先确定能够比较的状态与目标

使用共同的有限层信息空间 S_k，允许完整可观察 history；预算、真实时间、缓存、已提交输出及必需完成约束属于状态。
两个 encoder 的 latent 不自动是同一坐标。必须给出各自状态到共同信息空间的解释，或把两系统提升到共同 history 后定义算子。
这里旧 continuation V^0 在新候选可能到达的状态上必须有指定、有限的模型版本；仅在旧 law 几乎处处定义的 critic 不够。
把新 latent 数组直接送入旧 critic，或者只给相同维度/均值，不建立这种解释。
信息充分性及隐藏累计奖励的处理采用 [2] 的精确条件，不在本页重新假定 ordinary posterior 总是充分。

两候选在状态 s 的合法动作集合为 A_i(s)，policy pi_i 仅支持 A_i(s)。可以不同，但均须满足同一个外部预算与完成任务。
动作费用、执行耗时、下一状态联合进入 P^i_k(dr,ds'|s,a)，不能只核 next-state marginal 或平均 reward。
固定外部 scorer、费用单位、风险/递归评价准则和 prompt 目标；改变 decoder 输出引起的质量变化属于 law 变化。
直接修改评分尺或 driver 使数值上升，若未声明共同评价目标，不能称为原任务改进。
下文 Phi_i 的差异可表示已声明的实际状态/控制差异或实现误差；任意改写效用定义不获得这一解释。

encoder/initial generator 若改变初始 law 或费用，将其作为从共同输入 x 出发的第 -1 层核，再统一重编号；所有公式也包括该层。
这避免遗漏初始状态漂移。STOP 和 forced terminal 吸收延拓到同一 H；无共同有限上界时须另证可积停止极限。
terminal value 已包含最终随机 decoder/FINISH 和尚未支付的实际费用；reserve 仅保证可行容量，不是额外一次效用收费。
decoder 可放在最后一个联合核或 terminal operator 中，选择一种，不能重复记账。
真实 encoder/policy/critic 调用费用进入新核；评 policy 后选择 STOP 仍收费，forced 未调用的 policy 不虚构费用。

## 2. 一般单调递归：联合残差定理

先限于明确的离散递归合同
\[
(T_k^i v)(s)=\sum_{a\in A_i(s)}\pi_i(a|s)
 \int\Phi_k^i(s,a,r,v(s'))P_k^i(dr,ds'|s,a),
\quad V_H^i=g_i,\quad V_k^i=T_k^iV_{k+1}^i. \tag{1}
\]
g_i 是已完成 terminal operator 的有效值。假设所有相关量有限，Phi_i 对 y 非减。
比较范围包含新 law 可达状态及其后继；不是仅旧训练访问点。定义
\[
m_k(s)=T_k^1V_{k+1}^0(s)-V_k^0(s),\qquad d_H(s)=g_1(s)-g_0(s). \tag{2}
\]
**定理 1。** 若所有相关状态 m_k>=0、d_H>=0，则 V_k^1>=V_k^0，尤其共同 root 不下降。
证明由终端倒推：单调性给 T_k^1V_{k+1}^1>=T_k^1V_{k+1}^0=V_k^0+m_k。
无需 P_1 对 P_0 绝对连续，也不要求两个 policy 的合法动作集合相同；但式 (2) 的每个新动作核必须确有定义。

还有一个显示传播权重的精确版本。令 D_k=V_k^1-V_k^0，并在新轨迹每段定义割线
\[
c_k=\frac{\Phi_k^1(S_k,A_k,r_k,V_{k+1}^1(S_{k+1}))-
\Phi_k^1(S_k,A_k,r_k,V_{k+1}^0(S_{k+1}))}{D_{k+1}(S_{k+1})}. \tag{3}
\]
分母为0时取 c_k=0，乘积恒等式仍成立。设 0<=c_k<=L_k、相关项可积，C_0=1、C_k=prod_{j<k}c_j，则
\[
D_0=E_1\left[\sum_{k=0}^{H-1}C_km_k(S_k)+C_Hd_H(S_H)\right]. \tag{4}
\]
证明：D_k=m_k+E_1[c_kD_{k+1}|S_k]，重复条件期望；C_k 对第 k 层历史可测。
这里期望是**新 policy 与新物理核**的共同 law。非线性递归的权重通常不是普通 occupancy，也不是固定 gamma。
非根状态的严格正 margin 只有被正权重访问才保证 root 严格提升；若某个 Phi 对 y 平坦，提升可以被抹去。

若 m_k>=-epsilon_k、d_H>=-epsilon_H，epsilon 非负且统一，则
\[
V_0^0-V_0^1\le\sum_{k=0}^{H-1}\Big(\prod_{j<k}L_j\Big)\epsilon_k
 +\Big(\prod_{j<H}L_j\Big)\epsilon_H. \tag{5}
\]
正 margin 也可用式 (4) 与负误差共同记账。若不能证明正权重下界，不把所有正 margin 简单相加。
Euler 型 Phi=y+Delta*g 的必要单调检查是 1+Delta*g_y>=0；L 可以大于1。
含 martingale Z 的一般 BSDE 必须先得到正确的单调离散算子；仅检查 g_y 不覆盖其 Z 依赖、噪声结构或连续极限。

## 3. 旧 Q 的策略 margin 与模型漂移分账

对两边均有定义的动作，令 q_i^0(s,a)=E_{P_i}[Phi_i(s,a,r,V_{k+1}^0(S'))]。
若 pi_1 支持共同动作，则精确有
\[
m_k=\underbrace{\sum_a\pi_1q_0^0-V_k^0}_{\text{旧核下的策略 margin}}
 +\underbrace{\sum_a\pi_1(q_1^0-q_0^0)}_{\text{联合核/driver 漂移}}. \tag{6}
\]
所以只改 policy 的证明并不能忽略第二项。pi_1 在新 encoder 上的完整实际分布进入本式，不能保持旧 feature 后偷用旧概率。
若共同动作上 TV(P_1,P_0)<=delta_a，采用 sup_B|P(B)-Q(B)| 约定，
且 f_0(r,s')=Phi_0(s,a,r,V^0(s')) 在两 law 的联合 support 上跨度<=S_a，
同时 |Phi_1-Phi_0|<=e_a，则
\[
|q_1^0-q_0^0|\le S_a\delta_a+e_a. \tag{7}
\]
这是在同一旧 continuation 下的界；reward、state、cost 的相关性包含在联合 law 中。
确定性 encoder/生成器的微小参数变化可能使两点质量 TV=1，不能由权重距离或 feature MSE 假定小 delta。
可改用共同坐标下的耦合/IPM/Lipschitz 证书，所需函数范围仍须真实有效，见 [2][3]。

如果出现新动作而旧核无定义，式 (6) 不用于该动作；若旧动作被删除，也不能继续给其分配新概率。
一个不要求共同动作支持的完整 interval gate 是
\[
\sum_{a\in A_1}\pi_1(a|s)L_{1,a}(s)-U_{V^0}(s)\ge\alpha_k(s), \tag{8}
\]
其中 L_{1,a}<=q_1^0，U_{V^0}>=V_k^0，终端另有 g_1-g_0 的下界。
gate 使用真实新 legal mask；动作名称相同但语义改变也须视为新的核，而非免费迁移旧 Q。
critic、law、数值、量化与 policy projection 误差若已包含于这些区间，不再重复扣一次。
若另有目标分布 nu 与实际 pi_1 的 TV<=zeta，q_1^0 跨度<=S，则实现分布再损失至多 S*zeta。

## 4. 固定 eta 的 entropic 子类：正 partition 另行处理

固定 eta>0、共同 additive root reward R=sum r_k+G，不将本节公式概括为一般递归 NDU。
若有折现，先把每个实际时间的 reward 写成同一固定 root 单位；学习 duration 不允许暗改风险准则。
本节显示式要求 r_k 在下一决策前已观察，且共同状态满足 [2] 对该 root 目标的信息充分性。定义
\[
Z_H^i=z_i,\quad z_i(s)=E_i[e^{-\eta G_i}|s],\qquad
(K_k^i z)(s)=\sum_a\pi_i(a|s)\int e^{-\eta r}z(s')P_k^i(dr,ds'|s,a).
\tag{9}
\]
terminal 若已经完全观察，z_i=e^{-eta G_i}；否则取正确的条件完成核，不能提前泄漏实际 target。
Z_k^i=K_k^iZ_{k+1}^i，V_i=-log Z_i/eta。所有相关 partition 严格正且有限。
定义 d_k=K_k^1Z_{k+1}^0-Z_k^0、t_H=z_1-z_0，W_k=exp[-eta sum_{j<k}r_j]，W_0=1。
线性正算子的望远镜给出
\[
Z_0^1-Z_0^0=E_1\left[\sum_{k=0}^{H-1}W_kd_k(S_k)+W_Ht_H(S_H)\right]. \tag{10}
\]
这是包括模型更新和 terminal 漂移的全局差；新 law 下的权重严格为正。
若各 d_k<=0 且 t_H<=0，则新 CE 不下降；若右边严格负则 CE 严格提高。
负 reward/真实费用会放大 W，不能换成未加权访问频率。
若过去 reward 隐藏，须先构造正确的风险信息态正算子；其观测核权重/质量可能不是式 (9) 的普通物理条件概率。
此时只能对那个已证明的正算子使用相应乘积权重，不能直接套用本页的 W 或把质量丢掉。

共同动作上写 Q_i^0(a)=E_{P_i}[e^{-eta r}Z_{k+1}^0(S')]，则
\[
Z_k^0-\sum_a\pi_1Q_1^0
=\underbrace{Z_k^0-\sum_a\pi_1Q_0^0}_{\text{旧 partition 策略收益}}
 -\sum_a\pi_1(Q_1^0-Q_0^0). \tag{11}
\]
这里值越小越好，与一般 value 式 (6) 的方向相反。
若 f=e^{-eta r}Z_{k+1}^0 的两 law 共同范围为 [l_a,u_a]，TV<=delta_a，则
|Q_1^0-Q_0^0|<=(u_a-l_a)delta_a。
若使用 |Zhat-Z^0|<=e 的 critic，单个新核额外误差<=E_1[e^{-eta r}]e；把它放进相应 action 区间。
如果直接在耦合下证明 |r_1+V_{k+1}^0(S'_1)-r_0-V_{k+1}^0(S'_0)|<=e，
则 e^{-eta e}Q_0^0<=Q_1^0<=e^{eta e}Q_0^0，不需绝对连续或小 TV。

新动作和新 mask 的 entropic gate 为 sum pi_1 U_{Q_1^0}<=L_{Z^0}-alpha，terminal 单独验证。
例如 d_k<=-alpha_k+epsilon_k、t_H<=epsilon_H，则右边<=
E_1[sum W_k(-alpha_k+epsilon_k)+W_H epsilon_H]；这个上界为负即可接受净改进。
若仅有非负统一误差且 r_j>=r_j^-，可取
\[
B=\sum_{k=0}^{H-1}e^{-\eta\sum_{j<k}r_j^-}\epsilon_k
 +e^{-\eta\sum_{j<H}r_j^-}\epsilon_H,\qquad
V_0^0-V_0^1\le\eta^{-1}\log(1+B/Z_0^0)\le\eta^{-1}\log(1+B/m_0),\quad Z_0^0\ge m_0>0. \tag{12}
\]
terminal reward 的误差不能直接当 partition 误差：若在共同完成耦合下 G_1>=G_0-e_H，
则 z_1<=e^{eta e_H}z_0，故可用 t_H<=z_0(expm1(eta e_H))；law 误差则用完整 terminal kernel 的范围。

只有仍满足同一精确费用势 R=Q-rho(B-b_tau)，才可照 [1] 化为 Y、去掉显式费用因子。
新模型的实际费用仍要更新 b；异价、不同单位或 F64 逐字费用不能凭名称假定该恒等式。
普通平均 prompt CE 与跨 prompt 的 joint-root CE 不同：后者须先按固定 prompt law 混合 Z 再取 log。
点态改进可推出两种共同单调聚合的改进；只有平均残差证书时，必须明确它对应哪一个 root operator。

## 5. 一个小的精确反例：旧 Q 方向提高，联合实际值反而降低

一步、动作 A/B、固定外部质量 q(output)=output，质量记为 r_0，随后 G=0。
旧 generator 的输出为 A:1、B:0，旧 pi(A)=1/2。新 pi(A)=5/8，但新 generator 的 A 输出降为1/2，B仍为0。
固定 eta=log 2，旧 Z=3/4；只在旧核评价新 policy 得 11/16<3/4，旧 Q 梯度确实支持增加 A。
实际联合候选却有
\[
Z_1=\frac{5}{8\sqrt2}+\frac38>\frac34,
\quad 5/\sqrt2>3\ \text{因为}\ 25>18. \tag{13}
\]
所以真正 CE 下降。式 (11) 中旧收益1/16，被 generator 漂移 (5/8)(1/sqrt2-1/2) 严格超过。
没有改变 scorer、动作集合、预算或 terminal，失败仅来自旧核证书遗漏了联合 reward law 变化。
这也不是只对大步成立：取 eta=1、pi(A)=1/2+t、A输出1-4t，0<t<1/4。
在 t=0，旧核策略 partition 导数为 e^{-1}-1<0，真实联合导数为 3/e-1>0（e<3）。
因此存在任意小的共同参数更新使旧 Q 指示的方向与真实 root 改进方向相反。这里只作解析证明，未求值或抽样。

## 6. 可实施的训练/权重编辑验收

1. **候选先冻结。** 记录两版 encoder/generator/decoder/policy、真实 costs、外部 scorer、信息时序和共同 root 目标。
   参数编辑改变状态/费用/合法动作时，重新生成当前版本的核与 q 证书；旧 TT 区间不自动覆盖新 omega。
2. **明确状态覆盖。** 使用式 (8) 或 (11) 的完整新核、旧 continuation 与 terminal 区间，覆盖候选可达域或一个可闭合局部改动域。
   单次 batch 的 old-Q 梯度、旧模型 critic loss 或均值改善都不是该统一 margin。
3. **局部回退需完整。** policy-only 时未覆盖状态退回 pi_0 可令残差0；联合更新后即使 pi_1=pi_0，通常仍有
   T_1^{pi_0}V^0-T_0^{pi_0}V^0!=0。只有相关模型、terminal、合法集及状态解释也恢复一致，才可使用零残差回退。
   中途换回旧权重而 latent 不兼容同样不闭合；否则须保留域外 model-error 项或做完整 root 候选比较。
4. **有限步不等于梯度。** 若完整参数 u=(omega,theta) 的 joint objective J 可微且沿候选段有已证 Hessian 范数<=L，
   完整梯度估计误差<=e，则 J(u+d)-J(u)>=ghat·d-e||d||-L||d||^2/2。
   正下界才给有限步改进；旧 policy-only 的 smoothness 常数不能迁移到 encoder/generator，hard guard 的可微性也须另证。
5. **无法给全域 margin 时。** 用 [4] 的冻结候选/独立真实 law 评估直接比较同一 root 目标；共同随机数只给合法耦合，不证明梯度。
   若用数据构造局部门，联合置信事件须覆盖全部实际修改状态/动作及 adaptive selection；不能把 pointwise 区间当 uniform。
   旧 law importance sampling 无界时，不无证使用 bounded concentration；数值误差和失败处理仍按独立合同保留。

本页给出有限候选对的条件性全局改进与可量化退化界。它不验证当前自然 encoder 的状态充分性或统一模型误差，
不宣称 shared85/147 类对 Bellman 拼接封闭，不把 entropic 线性 partition 当一般 NDU，也未产生新的训练结果。

## 已读项目依据

[1] `LOCAL_POLICY_SWITCH_GLOBAL_NDU_ZH.md`，blob `c268834fd0ff8c61260dbb7e1b2330cbf3486b06`：固定核策略差与费用势、同状态 gate。
[2] `ENCODER_INFORMATION_STATE_NDU_ZH.md`，blob `c6d8b4f9d456f376c14b4dfc2e0024ad5586b5a1`：共同信息状态、joint reward/state、hidden-past 条件。
[3] `CONTROL_ERROR_CHAIN_ZH.md`，blob `53a849d137515a361fb23f2da4534b6595151963`：条件模型误差与正确 Bellman 对象。
[4] `global_ndu_20261216/JOINT_CANDIDATE_EVALUATION_ZH.md`，blob `b6ef45f58b16e50ab40729819ae20f29f4203bec`：真实 law 的新候选比较；本页不重述或替换该统计合同。
以上比较/正算子方法属于标准有限期递归控制结构；新增的是本仓联合参数更新的残差、费用、状态与验收接线。
