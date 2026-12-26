# 一般递归 NDU 的两时间尺度闭环

状态：SOURCE_ONLY。本文接续有限一般 NDU [F]、条件预算 DP [B]、近似改进界 [A]。新有理数 fixture 尚未执行，不运行 H、宿主、HIA、模型或旧资格。

## 1. 固定目标与三类参数

θ 是生成器/decoder/forward 参数，χ 是可执行 actor 参数或动作表，w 是 critic 参数。评价语义 ϑ、效用单位、投影、根输入分布 μ 和 baseline 资源表固定。θ 可以改变真实输出、概率、指定噪声、scorer 输入和费用；不能任意提高 utility 网络偏置，把换评价尺度称为同目标改进。

学习固定目标 driver 的网络属于带误差证书的近似模型。原 NDU 中合法的 preference-control 应作为固定菜单的控制坐标，不能混同于重新训练评价网络。快过程更新 w；慢过程提出 θ′、χ′，证书全部通过后才提交整个 bundle。

## 2. 冻结 epoch 的完整有限模型

状态包含充分公开历史或已证商状态、合法记忆/cache、rank、剩余 path budget、条件资源承诺。隐藏不可区分后继不能分配不同控制。failure、abstain、Emit/local seal/reset 与全部费用均进入 law。非终止后继 rank 严格下降。

沿 [F]，完整正 atoms 满足 p_i>0、Σp_i=1、E_p m=0，并有 covariance 下界：
\[
z_\theta(y)=\Sigma_\theta^{-1}E_{p_\theta}[m_\theta y],\quad
A^\theta_{sa}(y)=\Pi_sE_{p_\theta}[y_i+h f^\vartheta(x^\theta_i,y_i,z_\theta(y))].
\tag{1}
\]
无指定噪声时只能按声明的零维 profile 取 z=0。forward law 不能依赖本次正在求的 y,z。terminal gθ 来自固定 scorer 对真实 decoder/费用的评价。Z、Z_F、正交残差和投影项都保留；这不是路径 Q32 反折。

比较性须覆盖整个 continuation 盒；可检查的偏导是
\[
p_j[1+h f_{j,y}+h(E_p f_{i,z})^\top\Sigma^{-1}m_j]\ge0 .
\]
ReLU 断点覆盖相邻斜率。Lipschitz 不能代替此门。θ′ 后完整 law、回归、driver 输入、比较范围须重新核。

跨 epoch 的局部证明要求公共历史/状态对齐、同菜单时序与单位。新增正支在支持并集上有真实 continuation 和逐支资源证据；旧零概率输出不能伪填。旧 π 必须能合法提升到新相关增广状态并满足所需承诺。相同动作名/编码不是证明。无法提升时只能另付费取得两完整可行 policy 的独立根区间，不能套局部 drift。

## 3. 快 critic 的有限 DAG 收缩

固定 θ、π，完整 policy-evaluation 算子 Tθπ 有唯一有限 DAG 反折值 Vθπ。设每个 action 的 continuation Lipschitz 常数≤Lbar，取 κ∈(0,1)、Lplus=max(1,Lbar)，定义
\[
a_s=(Lplus/\kappa)^{rank(s)},\quad \|v\|_a=\max_s|v_s|/a_s.
\]
固定 terminal 行为常值。

**定理1。** 在不变盒上，||Tθπ v−Tθπ u||_a≤κ||v−u||_a。

**证明。** 每个后继 e 的 a_e/a_s≤κ/Lplus。因此当前差/a_s≤Lbar max_e(a_e/a_s)||v−u||_a≤κ||v−u||_a；无后继行差为零。取最大即得。□

这不改变真实 NDU 的折扣语义。原单位误差仍乘 a_s，根权重可能随 horizon 很大。Lbar 和公共域必须有证据。

理想停止目标更新为
\[
\bar v^+=\Pi_{\cal B}[(1-\alpha)v+\alpha\widehat T_{\theta,\pi}v],\quad0<\alpha\le1.
\]
若 ||v^+−bar v^+||_a≤ξ，完整 backup 缺陷 ||T_hat v−T v||_a≤η，则
\[
e^+\le[1-\alpha(1-\kappa)]e+\alpha\eta+\xi. \tag{2}
\]
证明：V 是 T 的固定点且在盒内，投影不增距离；插入 Tv，再用凸组合、定理1与三角不等式。□

tabular/one-hot 半平方停止目标梯度步实现理想更新。一般 NN 的 SGD 不必实现它，ξ须覆盖全部声明状态；minibatch loss 不提供 ξ，clip 后也须重核 residual。

固定 α、η、ξ，c=1−α(1−κ)，K 步满足
\[
e_K\le c^Ke_0+(\alpha\eta+\xi)(1-c^K)/(1-c). \tag{3}
\]
直接归纳展开。误差地板为(η+ξ/α)/(1−κ)；低于该地板的目标不保证有限步成功。有界有理递推即可检查，无需 log。e0来自已证旧误差加目标漂移，或完整盒直径，不默认 warm start 精确。

## 4. 两时间尺度的真正条件

目标改变时令 Δ_n=||V^{π_{n+1}}_{θ_{n+1}}−V^{π_n}_{θ_n}||_a。同一公共域/权重/统一κ下，
\[
e_{n+1}\le[1-\alpha_n(1-\kappa)]e_n+\alpha_n\eta_n+\xi_n+\Delta_n. \tag{4}
\]

**定理2。** 若 Σα_n=∞、η_n→0、(ξ_n+Δ_n)/α_n→0，且前述条件持续有效，则 e_n→0。

**证明。** 令 c0=1−κ，b_n=η_n+(ξ_n+Δ_n)/α_n→0。任意ε>0，尾部b_n≤c0ε，故(e_{n+1}−ε)_+≤(1−c0α_n)(e_n−ε)_+。乘积因Σα=∞趋零，limsup e≤ε，令ε↓0。□

这是确定性有界误差结论，不是任意 martingale SGD 的收敛定理。只有另证 Δ≤Cθβ+Cχβ，β/α→0才够处理漂移。硬 argmax可突然切换，不能自动归为O(β)；预算可行集变化也不由此控制。

最小实现采用分块：fast block冻结θ′、incumbent π、可行目录；最多Kmax更新并完整验收。actor/生成器在block末联合提交。下一block重新绑定target，不依赖未经核实的asymptotic直觉。

## 5. 生成器漂移和有符号增益

对已合法提升的π，在共同盒上假设
|A^{θ′}_{sπ}(y)−A^θ_{sπ}(y)|≤δ_s，terminal差≤δ_T。
用新算子的L计算
\[
D_T=\delta_T,\qquad D_s=\delta_s+L^{\theta'}_{s\pi_s}\max_eD_e. \tag{5}
\]
则|V^{π}_{θ′}(s)−V^{π}_θ(s)|≤D_s。证明按rank插入A^{θ′}(V^π_θ)，分别界operator drift和child差。□

δ须含law、输出/scorer、指定噪声、回归、全部费用及机器误差。已对齐atoms可计算TV、rhs与covariance差。以下使用Euclidean向量范数及其诱导矩阵范数；b=E_p[my]，e_b≥||b′−b||，eΣ≥||Σ′−Σ||，||m_i||≤M、|y_i|≤Y，故||b||≤MY。若旧Σ最小特征值≥κΣ>0、eΣ<κΣ，
\[
\|z'-z\|\le e_b/(\kappa_\Sigma-e_\Sigma)
 +e_\Sigma MY/[\kappa_\Sigma(\kappa_\Sigma-e_\Sigma)].
\]
再按[A §5]加入driver、完整atom跨度、clip/h变更及评估误差。未知库函数/encoder/费用界不填0；几个ULP、dtype或库名不是全域界。

更有用的有符号下界来自相同固定根μ的两份完整值区间：
\[
S_\mu=L_{\theta',\pi,\mu}-U_{\theta,\pi,\mu}
\le J_{\theta',\pi,\mu}-J_{\theta,\pi,\mu}. \tag{6}
\]
S可正可负；绝对drift只能给较保守S=−D_root。不同目标、μ、费用协议的数值不能这样相减。

若另证完整参数段光滑、固定π目标gradient误差≤e_g、Hessian界L_g，则
S≥β(g_hat·d−e_g||d||)−L_gβ²||d||²/2。
Q52阶梯、ReLU/clip断点、支持变化或实际字格未获该光滑证明时不用此式，采用完整根区间。未知L_g或machine误差不补0。

## 6. 一次联合改进与迭代不变式

新epoch内，对同一已认证条件预算目录及合法incumbent continuation，用[A]完整residual/argmax/模型界取得
J_{θ′,σ,μ}−J_{θ′,π,μ}≥G_μ。

**定理3。** 有(6)时，
\[
J_{\theta',\sigma,\mu}-J_{\theta,\pi,\mu}\ge G_\mu+S_\mu. \tag{7}
\]
加减同一个J_{θ′,π,μ}即证。取S=−D得到G−D。□

最小联合接受要求：
- 新信息、完整law、同单位/数值身份、比较性均通过；
- σ的全部新条件资源与每条正支预算通过；
- 完整同一菜单的actor gap不超过预定上界，G证书有效；
- G≥0且G+S>τ≥0；
- fixedϑ、根μ、baseline资源与评价时序相同。

G=0而S>τ允许generator有证改进、actor暂不变。G>D只是充分条件，不是必要条件。也可用两完整候选根区间直接比较，不能以局部CE替代根J。

若每个accepted bundle都满足(7)及资源不变式，同一J单调增长。若J≤Jmax、固定τ>0，则接受次数不超过 floor((Jmax−J0)/τ)。它不说明最后拒绝点是神经局部/全局最优。τ递减时值可收敛，参数/策略未必收敛。

## 7. 正支资源和固定根μ

资源使用[B]另一条递推：
\[
C^{\sigma}_{\theta',s}
=\sum_i p'_i[c'_i+T'_i C^\sigma_{\theta',e(i)}],\quad T'_i\ge0.
\]
每个完整动作及child承诺必须证明
\[
\widehat K_{\theta',sa}(b_e)+\zeta_{\theta',sa}\le b_s
\]
并对每条真实正支核κ′_i≤β_s、后继预算=β_s−κ′_i。终端/failure/selector/加载/encoder/cache/decoder均按实际发生收费。新正概率再小也不能豁免超帽路径；TV或期望成本小不够。

证明：child真实资源≤b_e，非负T逐atom保序；完整真实概率求和，再用ζ上界得父承诺。path budget逐正支与rank另行归纳，不取期望。终端真实输出和费用是基例。□

θ′后旧资源表、旧input-common cost抵消和旧baseline可行性不自动成立。原四门的moment、负quality、pixel、完整cost必须重绑真实law/scorer；一般NDU目标与moment资源分开。初始baseline固定，不在每次更新时偷偷重置成当前incumbent。

固定root μ不受当前minibatch或结果影响。same-μ硬门可运输为固定terminal marks和全部4|C|顶点承诺，不能局部重选μ。若根不确定集W非矩形，对每个μ的同一个policy都有(7)，可在根取inf保留统一下界；不能逐history独立inf。资源对μ线性，不证明一般递归J_μ对μ线性，所以资源顶点检查不自动覆盖robust utility全W。

若根是额外NDU节点，其operator/噪声也属于模型与drift；只有明确目标为μ平均条件值时才能直接求对应加权bounds。root entropic和一般nested driver不能换成mean conditional CE。clip平台会使局部严格收益到根只剩非严格。

## 8. 可直接实施的有限闭环

每次保留不可变accepted bundle：
(θ,χ,w,critic_target,ϑ,μ,baseline,law,information,cost,numeric_profile)。
预定Kmax、slow proposal数、菜单/资源/算术/执行帽和τ。所有训练、完整验证与失败开销均计费。

1. staging中提出θ′=θ+βd。d可以来自完整NDU梯度、surrogate或有限搜索，但只是提案。
2. 构造新完整law/输出/scorer/cost；核公共对齐、π合法提升、新比较门、全部正支。未知则拒绝，不覆盖旧bundle。
3. 重建固定根门的条件预算目录C′，保存被拒动作。标签/target仅用于合法评分，不成为actor新信息。
4. 冻结θ′、π、C′，做至多Kmax个critic更新；完整状态复核η、ξ、ρ和端点误差。loss下降不是停止门。
5. 对C′全菜单重算backup/max、ρ与α。若actor由NN蒸馏，核真正执行的χ′，不能沿用教师argmax。
6. 计算G与有符号S，核新σ的条件资源和全部path caps，执行第6节联合门。包括完整law/评分/exp/搜索/证书成本。
7. 全通过才原子提交(θ′,χ′,w′,全部身份)。否则保留旧完整bundle和本次失败/费用；不是只在θ′上换回旧actor。
8. 若w′拟合π而actor改为σ，target binding已旧：标记stale-for-current-policy。下一fast block重核e0与target，或另付费给σ拟合。π critic精确不等于σ critic精确。
9. 预算耗尽、无法提升、空可行目录、未知误差或无严格证书时停止。不能许诺有限尝试必成功。

固定policy可导时，真正生成器梯度还需包括概率、奖励/driver输入和回归：
\[
\partial z=\Sigma^{-1}(\partial b-(\partial\Sigma)z),\quad b=\sum_i p_im_iy_i,
\]
\[
\partial b=\sum_i[(\partial p_i)m_iy_i+p_i(\partial m_i)y_i+p_im_i\partial y_i],
\]
\[
\partial\Sigma=\sum_i[(\partial p_i)m_im_i^\top+
p_i((\partial m_i)m_i^\top+m_i(\partial m_i)^\top)].
\]
h固定时，raw backup还含Σ(∂p_i)(y_i+h f_i)和Σp_i[(1+h f_y)∂y_i+h f_zᵀ∂z+h∂θ f_i]。若另一个合法profile让h随θ变化，还须加(∂h)Σp_i f_i。固定leaf cost仍经概率路径影响期望费用。量化/投影不可导点的surrogate不是真整数物理law导数；提案最后按实际可执行字值验收。

## 9. 一个非平凡 bootstrap 反例及三个固定对照

同一合成有限模型有状态(L,R,root)，rank=(0,0,1)，根μ是单输入单位质量。L、R只有确定Emit，终端值gθ=1−θ、成本1、资源(1,0,1/4,1)。root的incumbent是Refine，p=(1/2,1/2)、m=(−1,1)、每支即时成本1，固定driver
\[
f(y,z)=1/2-y/2+z/8,\quad h=1,\quad clip=[0,2].
\]
另一个root动作是确定Emit，终端31/32、成本2、资源(1,0,1/4,2)。path预算(L,R,root)=(1,1,2)。风险常数1不是该一般递归目标的η5矩，标记均为合成定义，非生产scorer断言。

Refine比较括号=(3/8,5/8)，L=1/2、Σ=1。若两个child均v，z=0，root值v/2+1/2。生成器改变真实terminal值，评价driver保持不变。
旧θ=0、π=(Emit,Emit,Refine)，真值和critic初值都是(1,1,1)。

**负漂移反例。** 固定slow提案θ=1/8，真实π值变为(7/8,7/8,15/16)。
- 第1次同步停止目标为(7/8,7/8,1)，lr1使该批半平方loss从1/64到0，critic变成(7/8,7/8,1)。根仍不是新Bellman固定点。
- 第2次完整π目标为(7/8,7/8,15/16)，root旧residual为1/16；第2次loss从1/512到0后才精确。
- 新完整菜单选root Emit31/32，α=0，域内增益G=1/32；π跨epoch S=−1/16，联合根损失1/32。

全law/比较性/critic/argmax/资源门都合法，联合门仍应拒绝。仅把旧actor留在新生成器上得15/16，不能恢复旧根1。对任意小正θ且将固定竞争动作设为1−θ/4，同样有域内增益θ/4、跨epoch净损失θ/4；新源码只用预定1/8，不改参数挑收益。

**正向对照。** θ=−1/8，两个同步target分别为(9/8,9/8,1)及(9/8,9/8,17/16)，相同两次loss序列。新π仍是root最优，G=0、S=1/16，联合门接受。绝对drift规则G−D=−1/16会保守拒绝，paired有符号证书可接受。

**合法lift否例。** 固定第三提案仅将L的Emit实际成本由1改2，root即时cost仍1、root路径预算仍2。正概率1/2的root→L路径成本3，且L只有预算1。旧π不能合法提升；不计算/伪填该非法continuation效用，不能用旧critic和成本表放行。

**重新分配否例。** 固定第四提案的两个child实际pixel都为3/8。给child承诺(3/8,1/8)时，父分配均值1/4通过原root pixel预算；但R唯一动作实际3/8超过承诺1/8，没有child witness。真实root pixel是3/8，也违规。仅核父均值而省child可行性会错收。

四个提案都预先固定、各自对同一old checkpoint比较。负面不被覆盖。初始完整菜单4次step；两个可计算提案各两轮3次π目标加4次完整菜单，共24次step、31atoms、0ReLU、4次critic参数更新。两个资源否例在数值更新前由完整有限资源表拒绝，效用留null，不补算非法模型。

fast范数取κ=1/2、Lbar=1、a=(1,1,2)。两可计算提案的初始weighted error都是1/8，首轮真实error1/32，二轮0；(3)给两轮上界1/16、1/32。后验error依据已付费全菜单及完整DAG验证取得，不当作额外免费model eval。

## 10. 实现边界

加权收缩不证明encoder充分性，不解决forward依赖待求Y/Z的全耦合问题，也不证明神经generator全局最优、continuous FBSDE或生产η5已闭合。

零资源裕量不能吸收未知正误差。更小slow步不能消除常数machine/scorer/费用界或新增超帽正支。需要真实slack、可证明paired cancellation或完整资源证书，不能由旧两输入/LP/资格补出。

two_scale_bounds.js只归约给定证书：tracking不签发κ/η/ξ/Δ，joint不认证传入布尔身份或资源前提。固定fixture用完整有理模型和原step建立其有限前提。生产caller必须提供全部证书和来源。

## 固定来源

[F] FINITE_RECURSIVE_NDU_ZH.md，blob97445b8e5bf430b83ab6fe966c68ff7f89651e66，本轮全文读。
[B] CONDITIONAL_BUDGET_DP_ZH.md，blob1ae6f0c09df6af5d8196b511666b96aefee5d2fd，本轮全文读。
[A] 近似改进证明blob1feb5b41d093161c56342078df817dc962b15a2b，本轮全文读；本文扩展其§8跨epoch条件。
[C] critic/actor索引626447105c8480d7e8045d947a584c31b9006250。Root已报告CRITIC_ACTOR_FIXED133一次98/98，RESULT106864B、SHA3b0d4e88051cf11acd412718c8388396aeacf2b2cb80d7ea0bfe9c8287b83952；本包不重跑，也不冒称独立读取该actual。fit helper原字复用。
