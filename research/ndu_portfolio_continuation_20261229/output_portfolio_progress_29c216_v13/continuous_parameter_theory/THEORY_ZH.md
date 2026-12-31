# 连续参数 cell：局部值域、风险权重和完整覆盖上界

**状态：条件解析定理与后继实现合同，未执行 cell、候选或数学程序。** 本文不改冻结源，不把有限13点实验称为连续参数优化完成。

## 0. 精确对象与新增内容

父稿为 readset/PARENT_THEORY.original.md，5700 B，SHA256 `233c506445b03badd880f3fa6dd1bbfbb29b7ac99ee802ea08f6024efc009831`；独立同行原文为 readset/PARENT_PEER.original.md，SHA256 `3038abdc3173278779148166fd6417f9a24018b6529857c14678d75d9fbb5851`。两者和全文读取的 physical_model、dc_control、jp_directions 原件均完整保留，见 READSET.json。

固定目标为 `ndu.q4.Gplus.duration-compute.gamma1.fixed-mu.v1`：Θ=[−1,1]³，外部请求权重 μ=(1/2,1/2)，h=1/4、β=1/2、γ=1、计算单价 P=1/2000、时间单价 C_T=1/1000。物理原语中的旧 γ=4/5 仅是原身份字段，不进入效用。这是明确的四坐标参考问题，不能转称真实硬件校准或 foundation 模型资格。

父稿已证明共同 Lipschitz 常数

\[
L^{old}=(8334409/163840000,\;3214409/81920000,\;12974409/163840000)
\]

及中心值加半径上界、覆盖和父 cell 保留规则。本次新增：按 cell 的物理/最优值区间与完整 q 概率约束计算局部常数；以四维有理 LP 保留归一化；利用全 cell 动作支配和可能最优路径；给出动作切换、真实残差、有限精度及覆盖事务的证明。并不重复声称父稿的统一界是新发现。

## 1. 精确 Bellman 对象与值域

节点 s 是完整历史，保留 n、fuel k、剩余资源 b、clock、origin、动态 z 和已生成 raw。图与合法动作在整个 Θ 内固定。Flow 降 n，Reset 严格降 k，rank=2n+k 严降。每条历史最多两次 Flow、一次 Reset，所有 Stop 前 b≥1。

按 e0,e1,e2,e3 原顺序记 r_i=(1,1,1,2)。

\[
\begin{aligned}
Q_s^{Stop}(\theta)&=g_s(\theta)-P,\\
Q_s^{Reset}(\theta)&=V^*_{R(s)}(\theta)-P,\\
Q_s^a(\theta)&=-P-hC_T+G^+_{h,\beta}\left(p_s^a(\theta),
 (V^*_{c_i(s,a)}(\theta)-r_iP)_{i=0}^3\right),\ a\in\{A,B\},\\
V_s^*(\theta)&=\max_{a\in A_s}Q_s^a(\theta),\qquad
J^*(\theta)=\tfrac12 V^*_{x0/root}(\theta)+\tfrac12 V^*_{x1/root}(\theta).
\end{aligned}\tag{1}
\]

Reset 不返还资源、不恢复 Flow 次数、不推进 clock；它把 z 设为同 θ 的 origin，保留 raw。随机 r_iP 在 G+ 内，确定 hC_T 在外。过去费用不再从 continuation 扣一次。固定完整策略 π 的 own 值用同式选定 π(s)，所有 operands 引用本策略的 own children。

有限降 rank 保证递推存在、唯一，并由完整历史反馈表取得最优；不需 γ<1 或在 max 并列点求普通导数。对所有完整策略和最优值，G+ 的单调及常数保持给出

\[
-1-bP-nhC_T\le V_s\le0.\tag{2}
\]

证明：Stop 用 b≥1；Reset child 的 b 减1后再付 P；Flow child 的 b 减1+r_i、n 减1，再扣 r_iP，净 child 下界统一为 −1−(b−1)P−(n−1)hC_T。G+ 位于最小和最大净 child 之间，再扣 P+hC_T 恰回(2)。这没有用均值下界忽略累计风险。

所有 Flow 净 child 跨度不超过 W=1+7P+hC_T=803/800，原 law 有 p_i≥23/128，故全域内

\[
G^+(p,y)=m-h\beta(S-1),\quad m=\sum p_i y_i,
\quad S=\sqrt{1+\operatorname{Var}_p(y)/h},\quad
q_i=p_i[1-\beta(y_i-m)/S],\quad q_i/p_i\ge797/1600>0.\tag{3}
\]

这是先证明支持合法后得到的等式，不是以一般 signed G0 代替 G+。新 cell 证据必须与(2)及对应净 child 共同域相交；空交拒绝。

## 2. 全 cell 的物理与值区间

取闭有理盒 C=∏[l_j,u_j]⊂Θ，中心 c，半宽 r_j=(u_j−l_j)/2。所需物理证书包括每个历史的 origin、z、raw 及三方向总导数区间；每个动作的 α、p、dp、原子顺序、费用和时钟。它们来自完整 C 上的包含算术，不能用13点、角点或中心 JVP 的有限极值冒充全盒界。

原局部式可直接传播：origin=raw0+θ1·sign/32，α 对 θ3 仿射，z′=(1−α)z+αe，raw′=z′，以及

\[
\partial_jz'=(1-\alpha)\partial_jz+(\partial_j\alpha)(e-z).\tag{4}
\]

Reset 分别保留 raw/draw、重置 z/dz。所有导数都是固定历史下对共享 θ 的总导数；后面不可再沿 physical parent 叠加一遍。忽略乘积相关性会扩大区间，不会失去包含；与已证明全盒界相交可收紧，空交必须拒绝。

该模型还保留精确 law 结构

\[
p=P_-+t\Delta,\quad \Delta=(1,-1,-1,1)/4,\quad
t=1/4+(z_r+z_s)/4+\theta_2/32,
\quad \partial_jp=\Delta\partial_jt.\tag{5}
\]

A 的坐标对为(0,2)，B 为(1,3)。这描述请求内部的条件生成律，外部 μ 不变。

### 2.1 一个可直接检查的值区间递推

按降 rank 的反序处理节点。已有每个 child 的最优值区间后，构造净区间 [a_i,b_i]=[V*_{child_i}]−r_iP，令 D=max b_i−min a_i≤W。固定中心名义律 p^c=p(c)，并保存整个 C 的 TV 半径上界

\[
\operatorname{TV}(p(\theta),p^c)=\tfrac12\|p(\theta)-p^c\|_1\le t_C.
\]

本模型由(5)可取 t_C=(1/2)sup_C|t(θ)−t(c)|，因为 Σ|Δ_i|=1。对宽度 D 内的任意固定 y，沿两个名义律的线段求导，有

\[
\psi_i=y_i-\frac{\beta(y_i-m)^2}{2S},\quad
\operatorname{span}\psi\le M(D):=D(1+\beta D/2),\quad
|G^+(p,y)-G^+(p^c,y)|\le M(D)t_C.\tag{6}
\]

证明沿父稿：固定 m,S 时 f(x)=x−β(x−m)²/(2S) 的导数至少1−βD>0；两端差不超过 M(D)。law 方向零和，故取 ψ 振幅一半乘 L1。连接 p 的路径仍为概率律，且 βD<1 保持全支持合法。此处不需要把 q 当作 law 导数。

利用 G+ 对 y 单调，可得全 cell 的 Flow 区间

\[
\{Q_s^a(\theta):\theta\in C\}\subseteq -P-hC_T+
\big[\underline G^+(p^c,a)-M(D)t_C,
      \overline G^+(p^c,b)+M(D)t_C\big].\tag{7}
\]

这里左式是全部真实值的集合；下划线/上划线是完整有理端点平方证书给出的 outward 值。两个端点均送入真正 G+ 核。D=0 时 M(D)=0，恒定净子值的 law 项为零。Stop 用质量区间减 P；Reset 用 child 区间减 P；最优节点区间为 [max_a lower(Q_a), max_a upper(Q_a)]。再与(2)相交。逐层归纳证明所有区间对全部 θ∈C 有效。

最优区间的 lower 是数学下界，chosen_action 仍可能只是 max-lower 展示标签。最终可实现 incumbent 必须另有完整策略和 own 求值，不能由展示标签直接冒认。

### 2.2 q、ψ 的区间与概率约束

由 p/y 区间给 m 的包含区间，并与[min a_i,max b_i]相交。方差可用

\[
\operatorname{Var}_p(y)=\sum_{i<j}p_ip_j(y_i-y_j)^2
\]

独立包含计算，再与[0,D²/4]相交。后一个上界来自 Var(Y)=E(Y−mid)²−(EY−mid)²≤D²/4。保存两个根端点的平方关系以包围 S，分母下界至少1。随后对(3)、(6)做有理区间运算，并与 q_i≥p_i(1−βD)、q_i≤p_i(1+βD)、0≤q_i≤1 相交。

所得 l_i≤q_i≤u_i 还必须保留

\[
\mathfrak Q_{sa}(C)=\{q:\ l_i\le q_i\le u_i,\ \sum_iq_i=1\}.\tag{8}
\]

要求 Σl≤1≤Σu；空集合或空分量拒绝。真正 q 包含于该集合，但集合中的各 q 不必能由同一个 θ 同时实现；这是为上界而作的明确放松。

## 3. 两个很小的精确优化子问题

### 3.1 四原子概率盒的支撑函数

给定有理 x_i≥0，定义 H_Q(x)=max_{q∈Q}Σq_ix_i。令 q=l，R=1−Σl，按 x 从大到小（并列按原子索引）依次加 min(R,u_i−l_i)，直至 R=0。Σl≤1≤Σu 保证得到可行 q。若 x_i>x_j、q_i<u_i 且 q_j>l_j，把两者之间的小质量移向 i 会增大目标；故该构造最优。

独立保存消费者不必信任排序程序。保存有理 q 和 λ，并核约束及

\[
\sum_iq_ix_i=
\lambda+\sum_i\{u_i\max(x_i-\lambda,0)+l_i\min(x_i-\lambda,0)\}.\tag{9}
\]

右侧对每个 λ 都是所有可行 q 的上界；有相等证书即同时证明最优。λ 取最后分配处的 x，退化为 q=l、Σl=1 时可取 max x；q=u、Σu=1 时可取 min x。区间、并列及零容量均有精确有理证书，无需浮点 LP oracle。

这保留 Σq=1。例如四个 x 都为1时 H_Q=1；单独把四个分量上界相加可能得到大于1的伪质量总量。后者虽可能是更松的上界，却丢失本次要利用的结构。

### 3.2 law 直接项的中心化上界

对第 j 个参数，设 d_i=∂_jp_i，Σd_i=0，|d_i|≤D_ij，ψ_i∈[a_i,b_i]。任意实数 c 都给出

\[
|d\cdot\psi|\le\sum_iD_{ij}\max(|a_i-c|,|b_i-c|).
\]

写 m_i=(a_i+b_i)/2、r_i=(b_i−a_i)/2，右侧等于 ΣD_ij(r_i+|c−m_i|)。其最小值可在 m_i 的 D_ij 加权中位数取得：在不含 m_i 的区间上斜率为左侧权重减右侧权重，零跨越恰在中位数。D=0 项忽略；全为0时上界为0。

所以可把以下三个各自有效的上界取最小值，记为 B^law_sa,j：

\[
\begin{split}
&\tfrac12M(D)\sup_C\|\partial_jp\|_1;\\
&\min_c\sum_iD_{ij}(r_i+|c-m_i|);\\
&\sup_C|\partial_jt|\,
 \sup\left|\tfrac14(\psi_0-\psi_1-\psi_2+\psi_3)\right|.\tag{10}
\end{split}
\]

第三项只用于原精确结构(5)。所有 ψ 区间均须覆盖真实 optimal children，不能从某个 fixed-own 表搬来。中心化只利用零和恒等式，不额外引入 c 的导数。q 是子值权重；ψ 才是 law 余切。

## 4. 允许 Bellman 切换的局部 Lipschitz 定理

对 C 中的每个节点，先由第2节得到最优值包围。设 d^stop_s,j≥sup_C|∂_j(g_s−P)|。在本固定费用模型，Reset 和 Flow 直接费用导数为0；Flow 的直接项就是 B^law。按反拓扑顺序定义

\[
\begin{aligned}
L^{Stop}_{s,j}&=d^{stop}_{s,j},\\
L^{Reset}_{s,j}&=L_{R(s),j},\\
L^a_{s,j}&=B^{law}_{sa,j}+H_{\mathfrak Q_{sa}(C)}
                 ((L_{c_i(s,a),j})_{i=0}^3),\\
L_{s,j}&=\max_{a\in A_s}L^a_{s,j},\qquad
L_{J,j}=\tfrac12 L_{x0/root,j}+\tfrac12L_{x1/root,j}.
\end{aligned}\tag{11}
\]

**定理1。** 若各 primitive 在 C 沿每条坐标线绝对连续、上述区间及导数界覆盖全 C，则对任意 θ,η∈C，

\[
|V_s^*(\theta)-V_s^*(\eta)|\le\sum_jL_{s,j}|\theta_j-\eta_j|,
\qquad |J^*(\theta)-J^*(\eta)|\le\sum_jL_{J,j}|\theta_j-\eta_j|.\tag{12}
\]

证明按 rank 归纳。Stop 成立；Reset 传递 child 的坐标线 AC 与界。Flow 的 child 函数已为 Lipschitz，故沿线 AC；(3)在正支持域为 C1，链式在几乎处处给

\[
\partial_jQ_s^a=\sum_iq_i\partial_jV^*_{c_i}+\sum_i\psi_i\partial_jp_i.\tag{13}
\]

其绝对值由(10)(11)控制。每个 action 因而沿线有同一相应 Lipschitz 界；有限个这样的函数取 max，Lipschitz 常数至多其最大值。沿坐标折线路径积分得到(12)。不要求 max 在切换点可微，不需要为每个点选同一个最优动作；有限 max 的 AC 性已够。盒边界使用可行单侧和区间内折线即可。

对一般另立的 γ_a≤1 目标，Flow 直接及 continuation 两项都须乘其正确系数，若 γ 自身可训练还需 Dγ；本文没有该改变。若费用可训练，还必须加入 pre/reset/stop 费用和 q 加权 post 费用的直接导数界。固定 h、β、μ 的范围也不能省略。

最后可取 L_J,j←min(L_J,j,L^old_j)，因为两者都在当前 C 有效。这保证所报上界不劣于父统一界，但不预言每个 cell 都严格收紧。

## 5. 可能最优动作、可达性与倾斜占用

若动作区间满足

\[
\overline Q_s^a(C)<\max_b\underline Q_s^b(C),\tag{14}
\]

则 a 在整个 C 都不可能最优。删除这些严格被支配动作，保留集合 A_s^C。它非空：取得最大 lower 的那个动作不会被删；它包含每个 θ 的全部最优动作。故(1)的值不变，(11)可仅在 A_s^C 取 max。原合法 mask 没有被修改；完整全动作区间和支配证书必须保留。非严格等号不按(14)删除，避免并列循环删光动作。

可能最优可达图从两个 root 出发，保留每个 A_s^C 中动作的全部合法边、每个 Flow 的全部四原子及 Reset。只在这个图上推进根 Lipschitz 界是合法的。固定 Q4 的28节点轨迹不能替代这个图；某节点不在某一 own-policy 轨迹上，不足以删除它。为证明被删动作上界而依赖的原节点证书也不得丢弃。

(11)还有一个辅助控制解释：Stop 给非负终端奖励 d_stop；Flow 给非负局部奖励 B_law，再由对手在 Q_sa(C) 内选一个概率向量；Reset 以单位权重传递。有限 rank 的 Bellman 值正是 L_s,j。它是上界辅助问题，不是同 θ 可实现的原策略，也不是训练出来的 actor。

固定这些辅助选择，令 ω 从外部 μ 出发，Flow 按 q 传播、Reset 按1传播、Stop 终止。共享 child 接收所有入边之和，重复 child 的不同原子仍各自计量。因为总概率保持且每条路径有限，

\[
\sum_{Stop}\omega_s=1,\qquad
\sum_{Flow}\omega_s\le2,\qquad
\sum_{Reset}\omega_s\le1.\tag{15}
\]

因此局部直接界按倾斜到达概率累计，不按104个 Flow 或564个节点直接相加。不同参数方向可使用不同辅助最优 q；这仍是三个合法标量上界，不声称存在同时取得三个上界的同一 θ。q 也不能替代原生成过程采样用的 p。

## 6. 中心真实 Bellman 残差与点求解误差

在固定中心 c，T 表示完整原 Bellman 算子。给定所有节点的近似数组 v，并有已验证的

\[
|T_sv-v_s|\le\varepsilon_s.\tag{16}
\]

这必须评价全部合法动作和同一数组的 children；相邻迭代的差、某个被选动作残差、根区间的宽度或梯度范数都不能替代(16)。用真正 G+ 的非扩张性，定义

\[
E_s=\varepsilon_s+\max(\{0\}\cup\{E_c:\text{某合法非Stop边 }s\to c\}).\tag{17}
\]

按 rank 归纳有 |V_s*−v_s|≤E_s。若所有 ε_s≤ε，则 E_root≤4ε，因为最长路径含两次 Flow、一次 Reset 和最终 Stop。不能沿用旧 γ=.8 的残差系数。

若完整可行策略 π 满足 0≤T_sv−T_s^πv≤σ_s，则其 own 残差至多 ε_s+σ_s。以仅沿 π 边的同类递推得 E_s^π，有 |V_s^π−v_s|≤E_s^π。因此

\[
0\le J^*(c)-J^\pi(c)\le\sum_x\mu_x(E_{root(x)}+E^\pi_{root(x)})
\le4(2\varepsilon+\sigma)\tag{18}
\]

（最后一式用共同上界）。σ 必须是全部动作相对同一 v 的实际 gap 上界，不能把 max-lower 标签直接称为精确 greedy。

还可收紧(17)的 Flow max-child 为 H_Q(E_children)，但此时 Q 必须覆盖 true child 与 v_child 间整个线段的 q：应先对原最优区间和 v 取包含它们的区间，再扣真实 post fee。固定 p 下对值线段积分 q 即证明该加权误差界。只对原最优区间构造的旧 Q 不一定覆盖此段，不能无证明复用。当前实现合同可要求 v 位于(2)，以保持原全支持域；否则只能用具备全域资格的 G+ 算子。

真实中心残差只给该中心的点误差，不能单独宣布连续 Θ 的最优性。空间不确定性仍需下一节的半径项和覆盖证书。

## 7. 连续参数上界和可实现 lower

设中心有完整 Bellman 上界 U_c，以及某一完整可行反馈 π_c 经 own 求值所得 L_c≤J^{π_c}(c)。令 w_C=Σ_j r_j L_J,j(C)。有

\[
\sup_{\theta\in C}J^*(\theta)\le
U_C:=\min\{U_{parent},\ U_C^{interval},\ U_c+w_C\},\tag{19}
\]

只取实际存在且已验证的项。U_C^interval 来自第2节两个 root 的 μ 加权上端，不能取区间下端或某个 own upper。parent 界只有在 C⊆parent 且目标/来源完全相同时才能继承。

令完整叶覆盖为 F，已验证可行中心集合为 E。则

\[
L_{best}=\max_{c\in E}L_c\le\max_{\Theta}J^*
\le U_{global}=\max_{C\in F}U_C.\tag{20}
\]

lower 对应一个共享 θ 和一个完整 history policy，不允许把不同 θ 的逐节点最优动作/值拼成不存在的候选。若最终限制为某个共享神经 actor 类，则 full Bellman 仍可作其 upper；lower 必须额外提供该 actor 的可实现性和真实 own 值。它们之间可能有不可消除的表示 gap。

原语源码只接受有位数帽的 Fraction 中心；连续 Θ 的定义是同一明确多项式物理式及 G+ 的实参数延拓。理论连续域与有限中心输入类型分别登记。现 jp_suite 仅注册13点，不能把新中心静默塞入旧注册/旧实际；未来 cell adapter 必须另立来源和固定预算。

### 7.1 初始化与停止

当前参考模型有一个无需搜索的解析初始证书：取可行参数 θ=(0,0,0)，完整全 Stop 策略的两请求质量分别为 −3/4、−5/8，setup=0，各付一次 P，固定 μ 线性均值为 −11/16−P=−86/125。由(2)，全 Θ 上界0。因此可保存初始完整 cell Θ、解析区间[−86/125,0]及这张明确策略；这是解析证书，不是本次执行了 forward。若实现合同不采用此证书且还没有其他上下界，状态必须 NOT_INITIALIZED。

只有 U_global−L_best≤ε 才给连续参数 ε 结论。任何一份未来实现必须把数学 ε 检查与点数、时间、输出、字长等资源退出分开。资源到期时输出当前有效覆盖和真实 gap，标 BUDGET_HOLD；不能把覆盖未完或所有迭代差很小当成功。

中心 gap g_C:=U_c−L_c 同时保留策略差距和数值宽度。由(19)，

\[
U_C-L_{best}\le g_C+w_C.\tag{21}
\]

所以空间项小而 g_C 大时，应该收紧真实中心残差/求值或改进完整策略，而不是无限细分同一个差策略。只有中心方程残差和 σ 的验证才支持(18)；微小固定策略梯度不支持该结论。

### 7.2 父 cell 必须保留至双子闭合

细分一个闭盒时，以某轴中点分成两个闭子盒，其并精确等于父盒，交仅为中间面。PENDING 期间，父盒仍是活动覆盖叶；第一个子盒完成也不能删除父。两个子盒的完整 upper、来源、中心求值、根/LP/覆盖证书均经保存消费者验证后，才允许原子 COMMIT_SPLIT，以两子替换父。父原件永久保留。

失败或 unknown 时保持旧覆盖。已有完整证据的子中心 lower 可提升全局 incumbent，但不因此使不完整 child 取得覆盖资格。剪枝条件 U_C≤L_best+ε 只让该 cell 休眠；它仍携带 upper 留在最终覆盖中。不能从 U_global 的证明来源里消失。

### 7.3 可检查的细分进度与有限精度边界

以最大 U_C 优先，按最大 r_j L_J,j 分轴。子 cell 的常数可再与父 cell 已验证常数逐坐标取 min，因为父界在子域上仍有效。于是若 w_C>0，一次对最大项二分后，每个子盒有

\[
w_{child}\le w_C-\tfrac12\max_j(r_jL_J,j)\le\tfrac56w_C.\tag{22}
\]

这是三个坐标的空间证书收缩，不是目标函数收缩或训练改善。某方向 L=0 可不细分；若 w_C=0，剩余障碍是中心 gap，不能用零宽度分割假装推进。

在允许足够精确有理中心、中心 g_C 可降至任意给定正容差、所有需要的细分均最终完成的理想条件下，(22)与有限分支给 ε 终止证明：选有限深度使每叶 w≤ε/2，并保证其 g≤ε/2，则(21)使全部叶满足目标。该证明不赋予现有硬帽实现无条件终止。

固定 Q96 会留下数值宽度下限；原 primitive 的64位参数帽也限制二分深度。新实现必须预先声明允许精度和深度，不能把无界理论外推到固定预算。若宽度地板或中心策略类阻断 ε，应保留 gap/HOLD，而非改阈值或隐藏未覆盖区域。

## 8. 可以直接证伪的错误替代

以下是纸面诊断，不是已执行测试。

1. **只取中心最优策略的导数。** 令 V*(θ)=max{−1/2,−5/8+θ/4}、C=[−1,1]。中心0唯一选择常数 Stop，其固定策略导数为0；但 V*(1)=−3/8>−1/2。即便中心有严格 action margin，也不能用该策略的零梯度给整个 cell 的上界。此例可由同类确定性 finite cash Bellman 行实现，不声称它是本564图的实际数值。
2. **以 q 代替 law 余切。** β=0、p=(1/2,1/2)、y=(−1,0)、d=(1,−1) 时，d·q=0，而真实 law 导数 d·ψ=−1。child 值不随参数变化，也不代表目标不变。
3. **先删父、只留一个子。** f(θ)=θ、Θ=[−1,1]，只保存左子[−1,0]的 upper0并删除父，会错误声称全局 upper0；右子仍有值1。无论左子算得多精确都不能修补覆盖空洞。
4. **把 own upper 当 optimal upper。** 一个恒定劣策略的精确值只给本策略 upper，不约束其它合法动作。第2节全动作表和(14)支配证书不能用 selected reachable 行替代。
5. **把数值不一致裁剪掉。** 若某 q 区间给 Σl>1 或某真实域交集为空，说明原件或推导已冲突。重新归一化 l、翻转端点、丢弃该动作或把差距置0都会破坏证明。

## 9. 实现接口与尚未闭合部分

ALGORITHM_AND_SAVED_CONTRACT_ZH.md 给出有限首版范围与逐件证书。要点是：先验有效区间→物理全cell区间→全部 Bellman 区间→q/ψ→四原子 LP→节点 L→中心 own lower/optimal upper→覆盖事务。所有源/目标/参数/时钟/费用/原子标签和外部 μ 必须全链一致。

独立 reader 计划从原 physical primitive 关系重建包含式，用 pairwise 方差和完整平方端点核根，用(9)的 primal/dual 等式核 LP，用独立分区树核覆盖。它不能导入 producer 的界生成器，不需新求根。此处只是协议，没有声称这份 reader 已实现、已审或已运行。

本次新增定理与父稿都属于固定参考模型、固定有限历史类。若图/合法 mask 随 θ 不连续变化、reset 增加 fuel/恢复时钟、h/β/μ/费用可训练、概率模型改变，必须另证相应界。当前全历史反馈不自动被共享5×9或foundation actor表示。nominal terminal quality、计算成本、时间成本、风险和总值仍应分别报告；总值改善本身不是质量改善结论。

有限程序只可报告已经完成的证书。没有新 cell 求解 actual，没有改动任何项目权重、没有连续参数全局最优实测，也没有给一般 PDE/BSDE 或硬 codec 全域光滑性承诺。
