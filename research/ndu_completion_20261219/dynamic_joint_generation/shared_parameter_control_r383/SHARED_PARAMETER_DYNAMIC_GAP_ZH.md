# 共享 checkpoint 与动态 NDU：逐节点最优的可部署缺口

状态：SOURCE_ONLY；固定研究 ref f8cb871de35c82206c9e1e6b3c5a740aa7acc13c。本稿没有运行 H、风险求解器、Torch、模型、provider、训练、参数搜索或新验证脚本，没有修改既有实验与普通 Git ref。

## P0. 查重后的窄增量

本轮全文重读了十件相关原文/实现，精确路径、blob、字节和 SHA256 见 SOURCE_MAP.json。已有文稿已经证明：

- selector13 对固定 law、固定已生成 bank、固定费用与终止时点的二次收益，在声明 dyadic 格点上全局选优；连续 F-gap 为 L/(8N²)，H 后需要另除斜率下界 m。
- R377 动态稿与 R380 END_TO_END_ERROR 已给充分状态、共同单调盒、矩形策略、真实 next-state/费用 law、有限误差递推和固定模型最优。
- nested_control 已将 gate 角点、allocation 完整 cover 与适用时的固定-law exposure 求解接合；它明确不保证共享 NN 同时实现各状态最优控制。
- registered-control 代码绑定同一完整 body/head/gate、context、clock、费用和 invoice；代次变化拒绝，而非在线免费更换权重。
- clock V2 已说明新读取步数不能偷偷继承旧 tick，隐式备份并非精确时间细分不变。

本稿不重报这些定理或实际资格。新增内容是：把“同一 checkpoint 必须跨状态、跨时刻、跨固定输入分布共享”写成一个明确的优化约束；给出严格正的放松 gap 和旧 continuation 接受错误的精确实例；证明参数盒的逐节点放松何时是可用 upper、何时能随盒收缩接近一份真实固定参数策略。最后明确共享 actor 受限时，哪些收敛说法仍然不成立。

这是后继权重/策略优化的合同增量，不是对当前冻结代码已发生越代次采用的指控。

## P1. 原目标与冻结对象

沿用唯一原参数化
\[
 F_t(p,Y)=\mu-\beta_t\delta_t
 \left(\sqrt{1+\operatorname{Var}_p(Y)/\delta_t}-1\right),
 \qquad \beta_t\ge0,\quad\delta_t>0.
\]
所有对比使用同一已声明的偏好和 clock。不能把它换成另一种 δ 缩放，也不使用单调扩展替换原 F。

考虑有限时域 t=0,...,T、共同有限充分状态集合 S_t、非空共同合法动作集 A_t(s)。终端或直接 STOP 值为 G_{θ,t}(s)。参数 θ 在整个 episode、所有所比较初态以及全部模型/actor 调用中固定；θ 的域 Θ 可以是有限候选库或紧参数集。不同 θ 是不同的完整模型点，不是每节点可重新选择的免费动作。

固定 θ 的继续备份为
\[
 B_{\theta,t}^{a}W(s)=H_{t,s,a}^{-1}
 \left(F_t(P_{\theta,t}^{s,a};
        \gamma_t W(S')-C_{\theta,t}^{s,a})
       +b_{\theta,t}(s,a)\right).                                      \tag{1}
\]
S'、完整联合输出和 C 必须来自同一事件。θ 可以影响真实转移 law、decoder readout 与发生的费用；这些影响全部在 (1) 中，不能只对旧 payoff 表改系数。H 固定为原已准入函数
\[
 H_{t,s,a}(v)=(1+\delta_t\rho_{t,s,a})v+
             \delta_t\lambda_{t,s,a}\log\cosh v
\]
或其已声明的同一固定实例；在完整相关根域有 H'≥m_t>0。γ_t≥0，记 κ_t=γ_t/m_t。有限期不要求 κ_t<1。

假设所有 θ、合法动作、真值/数值所用 continuation 及比较线段均在共同有界闭值盒 K_t；净 payoff 的共同宽度 D_t 满足 β_tD_t≤1。每个备份和 STOP 都映回 K_t，全部 RHS 在其完整 H 逆域内。由已发表原 F 性质，
\[
 W\le Z\Longrightarrow B_\theta^aW\le B_\theta^aZ,\qquad
 \|B_\theta^aW-B_\theta^aZ\|_\infty
 \le\kappa_t\|W-Z\|_\infty.                                           \tag{2}
\]
这里不对盒外平移使用 (2)。

对每个固定 θ，策略类 Π 是可逐状态拼接的完整合法反馈类；固定初态权重 ρ 不随 θ 重加权。定义
\[
 V_{\theta,t}^*=\max\{G_{\theta,t},\sup_aB_{\theta,t}^{a}V_{\theta,t+1}^*\},
 \qquad
 J_{\rm fixed}^*=\sup_{\theta\in\Theta}E_\rho[V_{\theta,0}^*].           \tag{3}
\]
若当前目标是额外的初态 NDU/setup 节点，就按原合同保留该节点，不能换成这里的条件值均值。紧致、连续性不足时保留 sup，不声称 max 取得。

共同有限 S_t 是实质前件。真实 neural fast state 随 θ 变化时，必须有共同完整历史标签/精确状态对应，或接既有 E2E 的近似状态误差。有限 outcome 数不自动给有限状态，也不保证两个 checkpoint 的 hidden vector 可当成同一状态。θ-dependent hard guard、预算合法域改变或未获准控制，需要另建集合变化界，不能默认为共同 A_t(s)。

## P2. 逐节点 max_θ 是放松，不是共享参数训练

定义允许每个节点独立选 θ 的表
\[
 U_T(s)=\sup_{\theta\in\Theta}G_{\theta,T}(s),
\]
\[
 U_t(s)=\max\{\sup_\theta G_{\theta,t}(s),
                    \sup_{\theta,a}B_{\theta,t}^{a}U_{t+1}(s)\}.        \tag{4}
\]
由末层开始，对任一固定 θ，V_{\theta,T}^*≤U_T；若下一层成立，(2) 与取 supremum 给 V_{\theta,t}^*≤U_t。因此
\[
 J_{\rm fixed}^*\le E_\rho U_0.                                      \tag{5}
\]

(4) 的 θ 可以随已观察 state 改变，也可在不同后继分支、终端质量中分别取不同值。它放松了同一个 checkpoint 的一致性约束。除非实际问题本来准许这些更新、且把更新方法、optimizer/数据状态、信息访问、时钟、费用和真实状态重接全部列入可执行动作，否则不能从 (4) 的节点 witness 合成一个合法 θ。

若有一份 θ* 及一份合法策略，能同时实现 (4) 所需的所有最优节点，并且其终端/STOP 与全部后续备份一致，则该 witness 可使等号成立。这是一个充分的共同实现性条件，不由各节点分别存在 argmax 推出。某些节点不可达或风险权重为零时，等号可能在更弱条件下成立；本稿不声称上述条件必要。

### P2.1 两 tick、负 MSE、原单调盒内的严格 gap

取 θ∈[0,1]，两个终端标签 L、R，共享 scalar decoder 在两个标签都输出 θ，目标分别是0和1：
\[
 G_{\theta,2}(L)=-\theta^2,\qquad
 G_{\theta,2}(R)=-(1-\theta)^2.
\]
t=1 的两个状态各有一个确定 continue 到其同名终端；t=0 根节点以 (1/2,1/2) 到 L/R。所有费用和 b 为0；各非终端另有直接 STOP=-1。取同一原族 β=1/4、δ=1、H(v)=2v（ρ=1、λ=0）、γ=1。此为数学反例参数，不替换真实 joint 既有 binary64 profile，数值 -1/16 不移作实际训练非线性 H 的值。

所有 payoff 位于 [-1,0]，βD≤1/4；H 后 continue 严格优于 STOP。令 z=θ-1/2：
\[
 V_{\theta,1}(L)=-\theta^2/2,\quad
 V_{\theta,1}(R)=-(1-\theta)^2/2,
\]
\[
 J(\theta)=-\frac1{16}-\frac{z^2}{4}
           -\frac18\left(\sqrt{1+z^2/4}-1\right).                     \tag{6}
\]
第一项之外均非正，且 z≠0 时第二项严格负，所以共享 θ 唯一最优为1/2，值为 -1/16。

逐节点放松在 L 取 θ=0、在 R 取 θ=1，得到两个0及根值0。因此
\[
 E_\rho U_0-J_{\rm fixed}^*=\frac1{16}.                               \tag{7}
\]
每个局部负 MSE 子问题都已精确解，原风险保序、clock和根域也全部成立；失败点仅是把两份不同权重当成同一份共享 checkpoint。它不是概率非单调或数值求根误差。

更窄的对称参数盒 B_r=[1/2-r,1/2+r]、0≤r≤1/2，仍含共享最优点。节点放松为
\[
 U_{B_r,0}=-\frac{(1/2-r)^2}{4},\qquad
 U_{B_r,0}-J_{\rm fixed}^*=\frac{r-r^2}{4}.                            \tag{8}
\]
这说明参数盒收缩可减少放松误差；增加固定节点的求根精度不能消除整个 Θ 上的1/16。

## P3. 已求解旧 continuation 不可跨代次沿用

同样取两 tick、β=1/4、δ=1、H=2v、确定 law、γ=1和直接 STOP=-1。预先定义同一参数化模型：
\[
 G_{\theta,2}=-\theta^2,\qquad
 C_{\theta,0}=(1-\theta)^2/4,\qquad C_{\theta,1}=0.
\]
此 C 是事先固定的真实费用函数，不是看完结果后修改 tariff。对完整合法 continuation 盒 W∈[-1,0]，包括 child 直接 STOP=-1，根节点净 payoff 的共同盒为 [-5/4,0]；θ=0、child STOP=-1 即取到 -5/4。因此 βD=5/16<1，原 F 仍保序。H=2v 后继续值位于 [-5/8,0]，与 STOP=-1 一起保持值盒 [-1,0] 不变。实际最优继续轨迹的净值在 [-1,0] 内，但不能用它代替完整合法盒。

真实值为
\[
 V_{\theta,1}=-\theta^2/2,\qquad
 J(\theta)=-\theta^2/4-(1-\theta)^2/8
          =-\frac1{12}-\frac38(\theta-\tfrac13)^2.                    \tag{9}
\]
旧 θ=0 的 J=-1/8，旧 child continuation 为0。若只把新 θ=1 的根费用代入旧 continuation，计算
\[
 \widetilde J(1;V_{0,1})=0,
\]
便会报告提升1/8。实际重新生成并递归评价后
\[
 J(1)=-1/4,\qquad J(1)-J(0)=-1/8.                                   \tag{10}
\]
两种提升方向相反。

正确修补并不是多做一次旧标量 H：必须重接新 continuation，或有其完整严格误差 e。由 (2)，本根的 stale error ≤κ_0e。这里 e=1/2、κ_0=1/2，误差上界1/4恰好取到。旧表预测 gain=1/8 小于1/4，不能通过严格采用门。

一般若同一新 θ、同一真实可执行 policy 的预测值带为 [L_pred,U_pred]，整棵新目标与该预测的单边误差不超过 E_new，旧完整目标上界为 U_old，则
\[
 L_{\rm pred}-E_{\rm new}>U_{\rm old}                                \tag{11}
\]
足以声明严格改善。若新目标已经直接给出完整严格 lower，则使用它，不再重复扣同一个 E_new。未知的 continuation/law/成本误差不能设为0。

## P4. 共享参数盒的单份误差定理

令 B⊂Θ 为一个非空参数盒，θ_B∈B 为一份真实见证 checkpoint。将 (4) 的参数 supremum 限于 B，得到 U_B。假设对所有 θ∈B、全部 state/action 和共同 continuation 盒都有
\[
 |G_{\theta,t}(s)-G_{\theta_B,t}(s)|\le g_t(B),
\]
\[
 |B_{\theta,t}^{a}W(s)-B_{\theta_B,t}^{a}W(s)|
 \le\epsilon_t(B).                                                   \tag{12}
\]
第二项已经在 H 后的 value 单位，不能再把它当 RHS 单位。若采用区间估计，(12) 必须是真实统一界，不是已访问点的经验最大差。

定义
\[
 E_T(B)=g_T(B),\qquad
 E_t(B)=\max\{g_t(B),\,\epsilon_t(B)+\kappa_tE_{t+1}(B)\}.              \tag{13}
\]
则
\[
 0\le U_{B,t}(s)-V_{\theta_B,t}^*(s)\le E_t(B).                        \tag{14}
\]

证明下界：θ_B 是 (4) 的合法候选，按 (2) 反向归纳。上界：若下一层满足 (14)，对任意 θ,a，
\[
 B_{\theta,t}^aU_{B,t+1}
 \le B_{\theta_B,t}^aU_{B,t+1}+\epsilon_t
 \le B_{\theta_B,t}^aV_{\theta_B,t+1}^*
       +\epsilon_t+\kappa_tE_{t+1}.
\]
STOP 分支至多多 g_t，取 supremum/max 即得 (13)。两个被比较的值表均在原共同盒内；无需给任意值表加常数后越界再调用单调性。每层只有一份参数扰动 ε，不是两份；这是放松 upper 到固定中心最优的单边比较。

设在 θ_B 下实际合法策略 π_B 已有真实 gap
\[
 0\le E_\rho V_{\theta_B,0}^*-J(\theta_B,\pi_B)\le\eta_B.
\]
因此
\[
 0\le E_\rho U_{B,0}-J(\theta_B,\pi_B)\le E_0(B)+\eta_B.               \tag{15}
\]
若有共同 setup 映射 H_setup^{-1}(v-S)，其费用/时点固定且斜率≥m_setup，差值上界再除 m_setup；若 S 或规划费用不同，必须把其差纳入相应完整节点，不可只作此缩放。

对 (8) 的例子，终端与中心 θ_B=1/2 的差至多 r+r²，两次 κ=1/2，故 (13) 给 E_0=(r+r²)/4。真实放松 gap=(r-r²)/4 在其内；r→0 时两者都趋零。这里没有估计实际 NN 的参数模量，只核该完整解析族。

### P4.1 参数误差的可用来源，不新增假定数据

复用 R380 E2E：同一事件表示、固定 next-label 对应下，若整个参数盒上有
\[
 \operatorname{TV}(P_\theta,P_{\theta_B})\le d_P,\quad
 \sup_\omega|C_\theta-C_{\theta_B}|\le d_C,\quad
 |b_\theta-b_{\theta_B}|\le d_b,
\]
则可取
\[
 \epsilon_t(B)\le
 \frac{(D_t+\beta_tD_t^2/2)d_P+d_C+d_b}{m_t}.                          \tag{16}
\]
若 next state/encoder 对应也变，须加入全 continuation 盒上的完整路径误差，或用已有 E2E 的标签失配/耦合界。只给参数向量距离、logit 样本变化或单模态边际，不足以填 (16)。若在该次比较中 H 系数也真的改变，先说明这是允许的目标变化，再加已证 sup_{K_t}|H-H_B|/m_t；本稿冻结偏好时不包含这种变更。

(12)–(16) 保留 θ 对概率、随机费用、状态和输出的完整影响，不要求动态动作目标凹。若 action-dependent law/费用无法给共同上界，则 U_B 的条件值仍可陈述，但不能声称参数盒算法的有限精度已经闭合。

## P5. 从参数盒得到真正全程一致的有限全局界

给 Θ 一个完整有限覆盖 {B_k}，所有实际合法参数均在至少一个盒内。每盒保留：

1. θ_k∈B_k 的完整可用 checkpoint、同一个合法策略 π_k，以及从头到尾一致的 state/参数/actor/费用绑定。
2. 真实 J(θ_k,π_k) 的严格 lower l_k；其来源不能是节点分别换参数的 witness。
3. U_{B_k} 的严格 upper u_k，或由已证 (14)/(15) 与相同见证点严格评价导出的 upper。所有缺少的分支、参数或连续动作仍须有上界。

令 k* 取得最大合法 l_k，L=l_{k*}、U=max_k u_k，则
\[
 0\le J_{\rm fixed}^*-J(\theta_{k*},\pi_{k*})\le U-L.                 \tag{17}
\]
证明：每个固定 θ 落在某盒，按 (5) 被对应 upper 控制；选择的真实 witness 值至少 L。重叠盒不造成问题，未覆盖的 θ 则使全域上界失效。

没有合法 lower 时可以报告完整 upper 和 L=None，不能把放松 witness 当成已部署策略。某个盒准入失败、计算预算到限或缺少 law 数据时，也不能删除该盒后宣布完整 gap；应保留 unknown/未决上界。MACHINE_SUBSET 只限制 lower，并不自动删掉声明实数 upper 的域；要界机器目标还须其完整映射及误差合同。

假设共同参数模量可计算，随盒直径趋零有 g_t(B)、ε_t(B) 一致趋零；固定 θ 的内层全反馈策略求解 gap η_B 也能趋零，严格数值带能任意细化且所有合同成立。有限 T 下 (13) 给 E_0→0，即使某些 κ_t≥1。于是用足够细的完整参数覆盖与真实 witness，可以达到任意给定正容差。

一个无需实际采用任何 θ-switch 的具体 upper 构造是：在中心 θ_k 的真实可执行策略上取得严格值带 [l_k,h_k]，并给其同一固定 θ 的真实全反馈 regret 上界 η_k。由 (15) 可设
\[
 u_k=h_k+E_0(B_k)+\eta_k.
\]
于是该盒对所选 witness 的宽度至多 (h_k-l_k)+E_0(B_k)+η_k。数值带宽只计一次，参数误差也只计一次；η_k 如果已经包括相同的数值误差，须按其原定义避免重复计入。本式不从缺失的 actor gap 猜 η_k=0。

这只是一个有限维、统一可计算模量下的条件全局算法。参数维度、共同状态树、连续动作覆盖与严格求根的代价都可能极大；固定运行预算耗尽只能给剩余 U-L，不能由该存在性证明宣称一般 NN 已全局求解。有限 checkpoint 库更直接：每个点单独解其完整固定模型，按严格界比较，得到该有限库中的全局界，而不是库外的权重最优。

(17) 并未要求执行每个被 upper 使用的 θ-switch。upper 可以是明确的放松；只有 lower/采用必须满足同一全程参数。两者的身份标签应分开保存，避免“数值均有出处”被误读为“这些数值来自一条合法共同策略”。

## P6. 若实际 actor 也共享权重，不能把 η_B 自动归零

(3) 的 Π 是完整可拼接反馈类。若部署只允许同一共享 actor 参数 w 产生 π_w，则正确目标是
\[
 J_{\rm NN}^*=\sup_{\theta,w}J(\theta,\pi_w)
 \le J_{\rm fixed}^*.                                                \tag{18}
\]
各 state 的最优 lookup 不必由某一 w 同时实现。即使参数盒 B 在 θ 上收缩到一个点，actor 实现 gap 仍可能为正。不能仅凭精确 selector 或小训练梯度宣布 η_B→0。

一个合法办法是把 ξ=(θ,w) 都作为全程固定参数。对每个固定 ξ，先按真实 π_w 的执行语义形成固定策略备份 K_{ξ,t}，包括真实随机 mask-law 或直接 STOP；然后对 ξ-cell 定义逐节点 sup_ξ K_{ξ,t} 的放松。只要 K_ξ 在同一完整值盒上保序、κ_t-Lipschitz，并具有对应的统一参数误差，P4 的同一证明成立，此时不再把“任意 statewise 动作”作为实际 inner 解。

硬 argmax、hard STOP、状态依赖 machine guard 可破坏该连续模量。可以把已知的有限不连续边界分区，或直接枚举有限已登记 ξ 库；没有这种完整处理时，不声称 cell 直径小就控制了真实策略变化。有限 softmax 的正概率也不能绕过当前 log/支持/费用门。将参数域扩大成所有 nodewise law 的笛卡尔积，仍只得到另一个放松。

### P6.1 两块都精确求解也不保证双层全局最优

取同族 β=1/4、δ=1、H(v)=2v，一节点、确定 law、θ∈[0,1]，两可行确定动作 A/B；payoff 为
\[
 Y_A(\theta)=-\frac12-\frac{\theta^2}{2},\qquad
 Y_B(\theta)=-\frac14-\frac{(\theta-1)^2}{2}.
\]
均在 [-1,0]，原 F 就是该确定值。H 后
\[
 Q_A(\theta)=-\frac14-\frac{\theta^2}{4},\qquad
 Q_B(\theta)=-\frac18-\frac{(\theta-1)^2}{4}.                           \tag{19}
\]
每个固定动作的权重目标都严格凹。θ=0 时 A 的 -1/4 严格大于 B 的 -3/8；固定 A 后，θ 的唯一全局最优又是0。因此“精确求当前策略，再精确优化该策略权重”永久停在 (0,A)。

完整联合最优却是 (1,B)，值 -1/8，严格高出1/8。其 envelope max(Q_A,Q_B) 不是凹函数：θ=1/4 时为 -17/64，严格小于两个端点值的1/4线性插值 -7/32。固定策略全梯度与 strict-gap 分支内 Danskin 导数可以全部正确，仍不给这份联合目标的全局最优保证。

这不是实际训练轨迹或 NN 失败观测，而是同一原数学族中、两块都可解析求解的反例。它排除了从“每个局部控制问题已全局解 + 每次权重更新正确”直接推出双层训练全局完成。

## P7. selector13 的误差如何进入真正的闭环单位

只有在当前 state、θ、续值、bank、费用、clock 全固定，且内层控制确实只改变同事件二次 payoff 时，才使用 selector13。其格点精确性不需要未来动作目标也凹；动态外层仍须原全动作比较或完整 cover。

令同一次合格调用的 F 单位连续缺口为
\[
 d_{F,t}\le L_t/(8N_t^2).
\]
若该调用确实位于 (1) 的 H 前，且完整同一根域有 H'≥m_t，则真实 action-value 缺口
\[
 d_{Q,t}\le d_{F,t}/m_t.                                              \tag{20}
\]
若直接 STOP 的收益没有该 H 层，则不能擅自再除 m_t。原来已经给 Q 值带的宽度也不再除第二次。δ 的作用已在原 F 与 H 中，不另乘/除一个没有来源的 tick 数。

如果每层在真实最优 continuation V*_{t+1} 上所选实际动作都有完整一步 gap d_t，有限层反向比较给
\[
 V_t^*-V_t^\pi
 \le d_t+\kappa_t\|V_{t+1}^*-V_{t+1}^\pi\|_\infty.                   \tag{21}
\]
证明在 T_tV* 与同一所选动作 B^\pi_tV* 之间插入 d_t，再用 (2) 比较其后续值；STOP 分支不传续值误差。因此根界是各 d_t 按此前 κ 的乘积加权和。

实际选择若只在近似续值 W_{t+1} 上完成，且
\(\|W_{t+1}-V_{t+1}^*\|_\infty\le e_{t+1}\)，则将真实 gap 转到该近似表通常需两份 κ_te_{t+1}，分别用于最佳动作和所选动作。这与 P4 的单份参数误差不是同一比较，不能互相替换。更一般的数值残差、选择 gap、encoder/model 误差应直接使用已发表 E2E 的 E20–E23，保留其原单位与不重复计数规则。

此外，(20) 不填补以下缺口：后续生成 law 随控制变化、旧 bank 不再可用、当前混合输出回灌 hidden state、新 decoder 参数已更新，或实际费用/时长改变。此时必须先重建 (1)；增加 N 或严格 H 精度不能把一个错误的控制模型变正确。

## P8. 到现有 source 的最小接合与冻结边界

当前代码已正确保留冻结边界，尚没有执行本稿的参数盒算法：

- composite_control_binding.py 的 BoundControlTarget.check 调完整 fence.check(content=True)，比较 context 元数据与完整 shared gate bytes；参数、费用和 invoice 点不同就拒绝。
- evaluate_bound_policy 只调用原 fixed_policy_value / differentiate_context，没有外层参数更新；它明确不微分选择 lookup/argmax，不继承旧 strict band。
- frozen_actor_controls.py 的 FrozenStateActor 是四个非强制 state 的预声明 lookup，manifest 明确 neural_selector_trained=False；它不是共享 NN 实现性证明。
- PrepaidSelectionInvoice 是每 episode 一次的固定 selector/replanning reserve，live_replanning_supported=False。FixedMask 免原 gate 并不免新 selector。
- nested_control 的 upper 包括实数放松，lower 需要真实合法见证；当前未建立共享参数 realizability 时，不能只摘 control_id 丢掉 vertex/generation 约束。

一个后继可用的最小数据合同如下；它不要求改当前四个冻结模块：

| 对象 | 必须绑定/验证的字段 |
| --- | --- |
| 共同目标 | 原 F/H 系数 lift、clock、STOP/setup 次序、固定输入权重与完整费用函数 |
| 全程参数 | decoder/encoder/body/head/gate/actor 各完整身份；哪些属于同一共享 ξ；episode 与 generation |
| cell upper | 完整参数域 B、共同动作/状态对应、值盒与 m、全 W 的 g/ε 来源、是否允许逐节点切换 ξ 的放松标签 |
| 合法 lower | 单份 ξ 的真实可执行策略、完整备份/状态/参数一致性、严格值带、控制合法性及来源权限 |
| 接受 | 整目标 lower_new>upper_old，或同一预测值扣完整跨代次误差后的严格判别；保留 unknown |
| 成本 | 规划、selector、模型重算、bank取得、更新及保留工作是否属于该目标；相应实际账本或预声明共同 reserve |

若应用打算在 episode 中真的更新 θ，需要另建 augmented state：旧参数、optimizer状态、可访问训练信息、所有已生成 asset 的生成代次、fast state/cursor、剩余预算与clock；更新动作必须有真实算子、费用、状态重接和后续 law。这是新的受控学习过程，不是把 (4) 的免费 θ-switch 解释成现有部署。

旧 checkpoint 生成的资产可以在新参数下继续保留，前提是它们仍是显式有来源的冻结资产，模型状态同时记录混合代次；不能将整个 bank 改标签成新 θ。这样的混合代次状态一般不属于本稿固定 θ 家族，需独立模型合同或明确的 state correspondence。

teacher 的二次系数可能含 target；参数盒与 Bellman upper 可以是回顾研究对象，但合法 lower 的部署 actor 必须遵守真实信息边界。完整数学 upper、有限开发集资格和实际 target-free policy 是不同结论。

## P9. 最小可复算源与未执行范围

随包 check_shared_parameter_gap.py 仅用标准库 Fraction 做三个解析反例的有限有理恒等检查：

1. P2 的完整均值/方差多项式、中心零方差值、四个对称参数盒的放松 gap 与 (13) 上界。
2. P3 的完整二次 J、两份 continuation、错误预测与真实提升方向，以及修正误差恰好1/4。
3. P6 的两份严格凹二次、每块唯一最优点的代数身份、coordinate 固定点、全局 gap 和 envelope 非凹不等式。

脚本不导入候选 selector、旧 reference、Torch、H 或 risk 求解器；不开方、不调用 isqrt、不载入任何真实 checkpoint，不产生新模型参考值。连续域结论由本文的平方非负、风险罚项非负和归纳证明承担，有限检查不冒称穷举连续参数。所有有理输出采用已约分分子/正分母 decimal strings。

该脚本当前未执行。建议后续只在已审正常本地 owner 下做一次有界纯算术核验，不能复用该脚本声称真实 NN 的全局 gap 已闭合。本文不再创建一套重复的执行 owner。

本轮仍未知的是：真实 θ/actor 参数盒上的统一 joint-law/状态/费用模量、合法机器控制域的全覆盖、共享 actor 的可实现 gap，以及更新后完整新生成过程的误差。没有这些输入时可保留 (5) 的明确放松或有限固定候选比较，不能把 (17) 输出为已完成的真实训练全局最优。
