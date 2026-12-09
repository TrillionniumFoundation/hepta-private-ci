# 条件联合输出律与 harmonic NDU：有限控制闭合、可执行证书和真实前缀估计接口

## 1. 这次补上的内容和已有结论的边界

这套代码在独立目录中实现有限有理数控制，不修改旧冻结实验。已有 `harmonic-empirical/PROOF.zh-CN.md` 已证明可实现三元组递推，并给出提前揭示彩票改变递归效用的反例；已有 `finite-history-solver` 对 MMD、期望成本及 KL 的加性目标给出通用求解器。本次不把这些结论重记成新发现。

新增的是通用 harmonic 控制的可执行状态与求解接口：向前保留完整历史分布和递归偏好的拉回函数，向后按承诺的联合输出律及费用保存最优逆值；全部概率与效用算术为有理数。它给出有限 action-row 家族中的全局最优证书，另将连续动作网格误差、约束余量、粒子偏差和实际神经前缀条件估计分开处理。

两组实际复算已经完成。组件模型的 1,875 个完整策略经独立 literal-tree 枚举，与 339 个 frontier 条目及最优证书完全一致；全部 339 个条目又经另一种向前 law/preference 状态传播匹配。严格 410 个旧冻结 32-atom law 的全部媒体核经 224-bit 向外区间重算，在相同输出律、相同 MMD 下，仅改变 atom 彩票揭示时点就使 410/410 条目的每个相邻 NDU 逆值严格改变。这是目标语义审计，不能作为新质量或推理性能收益。

## 2. 冻结一个完整有限问题

固定公开输入 x、编码器、生成参数、观察规则、资源账本、偏好 profile、外部目标 Q_x，以及输出核 k。不同版本不能共用一个最优性证书。

一个终端 atom 是完整的 Y=(文字、声音、图片、视频)，包括全部模态的联合关系。有限终端字母表可以包含解码器对完整媒体的离散化；若使用离散化，原模型到该字母表的误差需另证。四个边缘输出的乘积不能代替这个联合字母表。

令 h 是完整可观察历史。初态包含 E_phi(x)、模态掩码、共同生成状态、偏好状态、剩余预算和时钟。只有在证明合法动作、聚合器、后继条件核和终值均被保留后，才可以把不同历史合并成一个 latent state。`Model` 默认禁止合并历史，也禁止在零概率枝上省略合法 continuation 的定义。

每个非终端历史 h 有有限动作 A_h。动作带五维非负资源份额（四模态及 shared），总和不超过 1，并带显式非负成本向量。对每条真实后继，剩余路径预算严格等于原预算减动作成本。STOP 可以直接终止；向前 law 状态把它保留为零收入、单位折现的吸收坐标。这里的资源 simplex 是调度额度，不是宣称媒体可以按市值交易。

转移 K_h(h'|a) 是冻结的有限概率核。实际实现应把 Hepta voltage、adaptation、事件、decoder 状态及 actor memory 所需条件保留在 h 中。单次观测轨迹不等于识别了这个核。

在 h 决策前已知 i_h>=0、beta_h>0。给定未来正效用，harmonic profile 为

\[
U_h=i_h+\beta_h\left(E[1/U_{h'}\mid h]\right)^{-1},\qquad
W_h=1/U_h=F_h(E[W_{h'}\mid h]),\quad
F_h(z)=\frac{z}{i_hz+\beta_h}. \tag{1}
\]

F_h 严格递增、凹，F'_h=beta_h/(i_h z+beta_h)^2，F''_h=-2 i_h beta_h/(i_h z+beta_h)^3。终端 G(h,y,t)>0，目标 t 按固定外部 Q_x 独立取样。若 t 直到终局才揭示，可在终端精确计算 w_h=E_Q[1/G(h,y,t)]。这个期望的顺序不可以改成 1/E_Q[G]。

动作随机化的时间由树本身定义。代码中先在当前信息下抽动作与环境后继，然后对二者共同取期望，再应用该节点 F_h。若 i、beta 依赖已经揭示的 action，应插入零收入、单位折现的动作揭示节点，再进入各 action 自己的聚合器节点。这避免用一个表达式偷偷交换信息顺序。

所有 sigma 代数在有限完整历史树上就是相应历史分割，因此可测性是显式的；有限深度、有限正终值、i>=0、beta>0 给出正且有限的全部 W。模型不包括无限次事件爆发、未定义的数值失败或越预算后回滚重采样。

## 3. 同时保留 proper 联合风险与递归效用

固定策略 pi 的联合输出律为 p_x^pi。约束为

\[
R_x(\pi)=(p_x^\pi-Q_x)^T K_x(p_x^\pi-Q_x)\le\kappa_x,
\qquad C_x^\pi\le b_x,\qquad \min_\pi W_x^\pi. \tag{2}
\]

K_x 是完整联合输出核的 Gram 矩阵。PSD 保证非负风险；只有 characteristic kernel 或该有限字母表上的严格正定性才能推出零风险识别整个 law。当前媒体核是完整文本标签 Hamming 距离及各媒体整数平方距离的 Gaussian 混合，不是四个独立评估对象的任意平均。

多输入人口 rho_x>0 时，可以定义全局 U=1/(sum_x rho_x W_x)、全局风险 sum_x rho_x R_x，或逐输入 cap；二者不是同一约束。所有结果必须注明使用哪一种。加权条件风险可用完整标签 (x,y) 和块核

\[
\bar K((x,y),(x',y'))=\mathbf1\{x=x'\}\,K_x(y,y')/\rho_x
\]

作用于 joint mass rho_x p_x 来表达。它恰等于 sum_x rho_x R_x；直接比较不带 x 的总体输出混合会丢掉条件校准。该块核的上界不再自动为 1，不能把单输入有界核样本界原封不动套过来。

选择单条实现的最大分数，是随机输出 law 的另一个问题。即使一个单轨迹动作提高 terminal payoff，也可能破坏 (2) 的整体校准。NDU 自身也不保证 properness，故风险必须作为独立目标或明示约束存在。

## 4. 向前闭合的 Bellman 状态：完整历史分布与偏好拉回的显式表示

给定已经决定的前 t 层策略，令 nu_t 是时刻 t 的完整历史分布。局部控制表 alpha_t 在每个历史上选择合法 action row。普通占用流仍满足

\[
\nu_{t+1}(h')=\sum_{h,a}\nu_t(h)\alpha_t(a|h)K_h(h'|a). \tag{3}
\]

如果只存被压缩的当前物理状态边际，上式一般不保留过去不确定性如何揭示。若 nu_t 确实是完整历史的分布，且整棵树、时序和偏好已固定，则正质量历史的过去条件概率可由 prefix 质量比恢复，已足以恢复递归偏好。本实现额外显式保存偏好拉回函数，便于核验和更新；不声称它在完整 history law 之外是不可消去的独立信息。定义正 continuation 向量 v 上的算子

\[
(T_{\alpha_t}v)(h)=F_h\!\left(\sum_{a,h'}\alpha_t(a|h)K_h(h'|a)v(h')\right).
\]

再维护一个函数 Psi_t，把当前 continuation 向量拉回初始根逆值。初始 Psi_0(v)=v(h_0)，多个公开输入的初始人口可以用 Psi_0(v)=sum_x rho_x v(h_0(x))。更新为

\[
\Psi_{t+1}=\Psi_t\circ T_{\alpha_t}. \tag{4}
\]

因此一个闭合的确定性控制状态是 (nu_t,Psi_t,c_t)，其中 c_t 是累计期望成本。实际路径预算已在历史状态中；c_t 不能代替它。终局根逆值正是 Psi_T(w_T)。`law_state.py` 用变量、线性加权和、F 三种表达式节点精确保存 Psi，不通过浮点拟合它。

终端 Bellman 边界为

\[
V_T(\nu,\Psi,c)=\begin{cases}
\Psi(w_T),&R(D\nu,Q)\le\kappa,\ c\le b,\\
+\infty,&\text{否则。}
\end{cases}
\]

此前各层递推

\[
V_t(\nu,\Psi,c)=\min_{\alpha_t}
 V_{t+1}(\Phi_t(\nu,\alpha_t),\Psi\circ T_{\alpha_t},c+C_t(\nu,\alpha_t)). \tag{5}
\]

**有限 Bellman 证明。** 一张可行首层表唯一决定三个新坐标。任何完整策略限制在余下树上均属于右侧的续策类；反之每个合法首层表与每个合法续策都可拼接。终局定义与真实 law、费用和 NDU 相同。逆向归纳即得 (5)。action-row 家族有限时取最小；允许连续 simplex 时，有限树上可行表的乘积紧，正分母给出连续性，对闭约束的非空可行域仍取得最优。后者是存在性，不能冒充有限程序已解完连续问题。

Psi 是完整偏好历史的一种可计算表示，不是低维、通用、可训练的神经 sufficient statistic。完整历史分布和这类表达式都可能指数增长。对完整 history law，Psi 可重建，存储是冗余的但闭合的；对丢失揭示历史的压缩 state law，不能不作证明就删掉这项记账。对加性成本和末端 MMD 的旧问题可用加性记账；正 running income 的 harmonic 值则是历史流的非线性函数，即使完整 occupation flow 已足够识别它，也不能沿用旧凸二次最优性结论。

重新观测一个历史后，不能每次把根风险 cap 当作一个新独立 cap 无条件重新优化。需要执行冻结的全局表，或同时更新整个 law/preference 状态；下面的承诺-law 递推提供另一个等价接口。否则改变的是承诺的总体政策，NDU 的局部时间一致性也不会自动修复非矩形的全局 law 约束。

## 5. 向后更易实现的承诺-law 递推及精确剪枝

对节点 h、承诺的终端联合 law p 和期望费用 c，记

\[
v_h(p,c)=\min\{W_h^\pi:p_h^\pi=p,\ C_h^\pi=c\},
\]

不可实现时为正无穷。终端只保存 (delta_y,0,w_h)。对每个合法有限 action row r，以及每个正权后继可实现的 (p_{ah'},c_{ah'},w_{ah'})，写 eta_{ah'}=r_a K_h(h'|a)，计算

\[
p=\sum_{a,h'}\eta_{ah'}p_{ah'},\qquad
c=\sum_a r_a c(h,a)+\sum_{a,h'}\eta_{ah'}c_{ah'},\qquad
w=F_h\!\left(\sum_{a,h'}\eta_{ah'}w_{ah'}\right). \tag{6}
\]

所有组合的并集就是精确可实现集。相同 (p,c) 只保留最小 w：替换它不改变任何父层的 law 或成本，F 的单调性保证任意祖先逆值均不增加。因此该剪枝保持根最优值。这正是 `harmonic_grid.frontier` 的实现。不能只按“该子树 w 更小”剪枝不同 p 的条目，否则会删除为全局校准所需的子策略。

每个历史有 M_h 条有理控制 row，完整因果表数为 product_h M_h。算法覆盖这些完整表，包括未被当前政策访问的历史。零质量历史按固定首条合法 row 补齐，不把它们当作未来可任意获得 oracle 信息的漏洞。共享神经参数、跨子树耦合随机化或 actor 压缩都可能缩小可行类，必须另入模型；目前证书不证明这些受限参数类能达到 frontier。

对根所有保留条目精确算风险并施加 cap、期望预算，最小 w 同时是有限族上界和下界，gap=0。若核或 payoff 仅有区间，合法候选需满足 risk upper<=cap；全局 lower 必须把所有未排除的候选纳入，不能只保留浮点“看似可行”的成员。当前通用组件证书用精确有理 Gram；真实媒体另由 224-bit 区间读者审计，没有把舍入 Gram 假定为 PSD。

组件结果：1,875 个完整表、339 个精确 (law,cost) frontier、3 个可行 frontier；最优联合 law=(3/4,0,0,1/4)，成本 5/4，风险 0，逆值 11824/19433。这个模型用于验证算法与预算/信息结构，是 0 神经执行的资格组件。

## 6. 有限网格和连续策略之间差多少

若节点有 A_h 个动作，将任一连续 row 用最大余数法量化到分母 M，则 TV 误差不超过 min(1,A_h/(2M))。令各深度统一上界为 epsilon_t。对同一个冻结 kernel，以最大耦合逐层推进，完整路径和终端 law 的 TV 不超过 delta=min(1,sum_t epsilon_t)。对 0<=k<=1，固定 Q 的风险差不超过 4 delta。

取所有续值的共同范围 [m_t,M_t]，m_t>0。各层 F 的共同 Lipschitz 上界记 L_t；可以取 max_h beta_h/(i_h m_{t+1}+beta_h)^2。定义 E_T=0，

\[
E_t=L_t\{E_{t+1}+\epsilon_t(M_{t+1}-m_{t+1})\}. \tag{7}
\]

对同一连续策略和其量化表，|W_0-W^grid_0|<=E_0。证明是先控制子值误差，再用同范围函数的 TV 期望界，最后应用 F 的 Lipschitz 性。最大余数概率可能使原零概率的合法动作变正，因此全部合法历史仍必须有定义；硬预算因合法动作和状态已精确保留而不受破坏。

对无约束加权目标 J=W+lambda R，连续最优向网格的近似误差最多 E_0+4 lambda delta。因此精确网格最优相对连续最优也最多这个量；这是对同一固定模型及所有行均覆盖的网格而言。若额外有总期望费用惩罚，可加入完整路径费用范围乘 delta 的误差项。

对严格风险 cap，不能直接给相同结论。只有原比较最优留有至少 4 delta 的风险余量、并为期望预算留出相应费用余量时，其量化后仍可行；这时才可给上述最优值差。一般只能写

\[
v_{cont}(\kappa)\le v_{grid}(\kappa),\qquad
v_{grid}(\kappa)\le v_{cont}(\kappa-4\delta)+E_0
\]

（右边要求对应的费用余量及非空内缩可行域）。q=1/3、两点输出、网格只有 p=0 或 1、cap=0，就是连续问题可行而网格完全不可行的反例。不得把“候选合法”当作“它接近整个连续可行类最优”的证明。

## 7. 粒子近似的两种不同偏差

对固定输入、固定政策，完整输出粒子必须相互条件独立。一个输出内的四模态可以共享语义和随机因子；两个不同学生粒子共享 stochastic prefix 则改变 MMD 的估计对象。

假设 k(y,y)=1，Q 已积分，经验 law P_N 的 plug-in 风险满足

\[
E R(P_N,Q)=R(P,Q)+\frac{1-E_{P\otimes P}k}{N}. \tag{8}
\]

因此 V-statistic 有 0 到 1/N 的上偏。用非对角学生对的 U-statistic 可消去该偏差；共享随机政策索引或前缀则另加条件嵌入方差，不能靠删除对角解决。这个区别已有仓库 law-state 证明，本次组件独立核对了二元 N=2 的精确偏差 2/9。

harmonic 递推则有相反方向的 Jensen 偏差。对正有界 Z，独立样本均值 Zbar，i>0 时

\[
0\le F(EZ)-E F(\bar Z)
\le \frac{i\beta}{(im+\beta)^3}\,\frac{\operatorname{Var}(Z)}{N}, \tag{9}
\]

其中 Z>=m。它由二阶 Taylor 余项和 F'' 的统一界得到。逆值向下偏意味着用小样本 plug-in 会把效用看得偏高。多个层次还会传播偏差；只报告末端样本数和 bootstrap 不能证明已估计真实递归值。若在同一数据上选择策略，需覆盖全部候选的同时界或额外独立资格人口，不能沿用固定策略的单点界。

## 8. 为什么当前固定 3×shared 的神经终端样本不够

目前新训练实验的完整路径是三个 shared 随机转移再交付媒体。它的 9 个端点各 120 个确认 case 评估 proper risk，不自动给出

\[
W_0=F_0\left(E\left[F_1\left(E\left[F_2(E[z(Y)\mid\mathcal F_2])\mid\mathcal F_1\right]\right)\mid\mathcal F_0\right]\right). \tag{10}
\]

只知道 Y 的边际律不能识别 (10) 中的逐层条件期望；知道每条历史一份终值通常也没有足够重复估计每个条件 continuation。不能把 strict410 的“先揭示 atom，再获得三次正 bonus”公式 sum_j p_j F^3(z_j) 套到最终才随机形成 Y 的 Hepta 路径。

有一个明确特殊情况：所有 i_t=0、beta_t 是确定的时间常数时，由 tower property 得 W_0=E[z(Y)]/product_t beta_t，可由独立完整终值样本估计。但这改变了原正 running-income profile，不能悄悄作为原 NDU 的估计器。beta 依赖随机历史时至少还需轨迹上的折现权重，也不再仅由 Y 边际识别。

### 8.1 需要什么新的条件信息

一个实际 prefix branching adapter 应冻结 model、encoder、input、policy、kernel、Q 和 preference 的全部身份。保存真实完整状态后，每个 child 从同一 prefix 独立取下一创新，再克隆其真实后继；末层创新 bundle 包含完整 decoder emission。目标 Q 只能进入资格 payoff 计算，不能作为 policy 的未授权输入。所有前缀及失败必须保留。

branching=(n_0,n_1,n_2) 的完整输出数是 n_0 n_1 n_2，core 转移上界是 n_0+n_0 n_1+n_0 n_1 n_2。`nested_value.py` 是消费这类完整树的资格读者，不是已经接上线的神经 adapter，也没有生成新神经样本。重复创新地址或缺失 child 会使证书拒绝。唯一地址本身不证明 IID、真实状态克隆或模型核正确；这些必须由独立执行链保证。

### 8.2 两种可复核置信界

第一种是逐节点条件 Hoeffding。每个 child 的真实 continuation 在共同范围 [m_{t+1},M_{t+1}] 内；对各 child 的已证明区间取平均，扩张半径

\[
r_h=(M_{t+1}-m_{t+1})\sqrt{\log(2/\delta_h)/(2n_t)},
\]

截到已知范围后应用单调 F_t。每个节点的 Hoeffding 对其随机 prefix 条件成立，故对完整有限树做 union bound 无需除以某个稀有历史的观测次数。实现给节点界分配总 alpha/2。

第二种同时控制 nested plug-in 的向下偏差和全树波动。这里要求每层 i_t、beta_t 固定，对所有 prefix 使用共同正范围；单个模型/输入/反馈政策均冻结。令

\[
L_t=\frac{\beta_t}{(i_tm_{t+1}+\beta_t)^2},\quad
A_t=\frac{i_t\beta_t}{(i_tm_{t+1}+\beta_t)^3},\quad B_T=0,
\]

\[
B_t=L_t B_{t+1}+A_t\frac{(M_{t+1}-m_{t+1})^2}{4n_t}. \tag{11}
\]

对任意 prefix，0<=W_t-E[What_t]<=B_t。证明分两步：由于子树已向下偏，单调 F 传播误差至多 L_t B_{t+1}；相互条件独立子树的均值方差至多 range²/(4n_t)，凹函数的 Jensen 余项由 A_t 乘该方差控制。由终端归纳即得。

将每个树节点的创新表示为独立基础随机变量。改变深度 d 的一个创新，可以改变整棵后续子树，但该子树值始终在 [m_d,M_d]。根对这一子树的影响最多

\[
c_d=\frac{(\prod_{t<d}L_t)(M_d-m_d)}{N_d},\qquad
N_d=\prod_{t<d}n_t.
\]

该深度共有 N_d 个创新，所以平方敏感度和为

\[
S=\sum_{d=1}^T\frac{(\prod_{t<d}L_t)^2(M_d-m_d)^2}{N_d}. \tag{12}
\]

bounded-differences 不等式给出 P(|What_0-E What_0|>r)<=2 exp(-2r²/S)。给此界分配 alpha/2，可取 r=sqrt(S log(4/alpha)/2)。若理想 nested 样本值已由严格数值区间 [Lhat,Uhat] 包围，则

\[
W_0\in[Lhat-r,\ Uhat+r+B_0] \tag{13}
\]

的覆盖至少 1-alpha/2。与节点 union 界相交，整体覆盖至少 1-alpha。实现使用有理数、向上 dyadic 平方根和 ceil(log2 x)>=ln x，不通过 binary64 舍入缩窄置信区间。

完整 64 个独立有限创新世界的枚举已验证均值向下偏、偏差上界和整个 reader；本组件覆盖率恰为 1，声明下界为 9/10。它不是神经总体的统计实验。一般神经 kernel 还必须是定义完整且 payoff 有界的映射。只在成功 draw 上重采样或报告，会条件化目标。已知会数值拒绝的 kernel 必须先有声明过的失败终端语义，或真正的 totality 证明；一次完整 prefix tree 不能证明失败概率为零。当前接口将此明确列作假设，没有把 current v5 的未解决全域数值问题绕掉。

### 8.3 预算和可辨识精度

下面仅是 G in [1,2]、三个 income=1/16、beta=1、alpha=0.05 下的规划界。区间均按真实采样树成本计算，未执行神经采样。

|Branching|完整输出|core 转移上界|浓缩半径上界（逆值）|nested 偏差上界|
|---|---:|---:|---:|---:|
|(8,4,4)|128|168|0.301574|0.001807|
|(32,4,4)|512|672|0.150787|0.001572|
|(128,4,4)|2,048|2,688|0.075394|0.001514|
|(128,8,8)|8,192|9,344|0.069985|0.000767|
|(512,8,8)|32,768|37,376|0.034993|0.000752|

正的小内层 branching 偏差不会只靠增加根 branching 消失。因而 168 次 core 的资格树可以验证 clone、状态、kernel 和证据接口，但不能被包装成已区分万分级 NDU 收益。共享 prefix 的叶子也不能被拿来充当 128 个相互独立的 MMD 学生样本。

## 9. strict410 的实际复算及其含义

读者核对了原 manifest 全部 69 文件、9,939,680 字节；从 literal text、PNG、WAV、APNG 重建 64 个完整模板及 2,080 个对称 Gram 项。与原数组全部相等。旧 `learned_distribution` 的 410 条预测只读取原 48-bit counts，完全没有重新 FIT、DEV 选择或 TEST 政策选择。

每个 fold 的输出支持是其 32 个 FIT atoms。旧完整目标 Q_x 只在这个回溯目标语义审计中使用。410 个输入在原 560 条总体中的质量是 2617/6000；下面先在这 410 条内部按原输入质量重新归一化。不能把它叫作一个已证明能处理未知输入的单一部署模型。

设 z_j=E_Q[1/(1+k(j,T)+5/76)]，d 表示三次正收入中已经经过几次才揭示 atom。相同冻结 p 下

\[
W_d=F_{d/16}\!\left(\sum_jp_j F_{(3-d)/16}(z_j)\right),\quad d=0,1,2,3,
\quad F_c(z)=z/(1+cz). \tag{14}
\]

F_c 递增、凹且 F_a composed with F_b=F_{a+b}，故 W_0<=W_1<=W_2<=W_3。正概率支持上的 z 不全相同时，相邻顺序严格。实际 224-bit 区间显示 410 个输入的三个相邻比较全部严格，未留任何无法判定行。

|揭示前已经经过的收入层数|全局逆值 W|全局 NDU 1/W|相同条件联合 MMD|
|---:|---:|---:|---:|
|0|0.6178905149307861|1.618409695303409|0.6018335929287938|
|1|0.6183145562513065|1.617299786799071|0.6018335929287938|
|2|0.6187715549752555|1.616105316993749|0.6018335929287938|
|3|0.6192655807731077|1.614816051542172|0.6018335929287938|

表内是严格有理区间的十进制诊断显示，不以显示位数代替原区间。没有新媒体生成；140 credits 只是旧交付的原绑定，三个替代 reveal schedules 未被物理执行。NDU 差来自信息结构，媒体 law、支持和风险完全相同。这个结果正好阻止将“terminal marginal 有变化/无变化”简单翻译成另一 NDU profile 的变化。

## 10. 训练和推理如何真正接起来

固定 encoder、Hepta 和 decoder 后，可用经过识别或已知的有限条件核建立上述内部控制问题，在完整动作及预算范围内产生 policy table、law 证书和 continuation 目标。推理时每个请求执行自己的可观察历史表，并用自己的独立创新；不能为了改进样本 MMD 在几个学生之间共享随机 route。

训练新的神经参数会改变整个可达集和 kernel，因此本有限内层的全局证书不能证明神经全局最优。可将 exact table 用于 actor/critic 教师信号、测量压缩损失，或作为已冻结生成器上的控制基线；任何蒸馏和更新需要独立误差或新资格。用于生成质量的 proper risk 梯度、用于非线性 continuation 的 NDU 梯度和用于资源约束的 dual 更新应各有明示对象，不能因为其中一项训练成功就宣称全局 NDU 已训练完成。

如果自然任务的 Q_x 未知，FIT 可训练 target embedding/continuation 估计器，DEV 可选择控制价格，但未知输入上的真实 cap 需要独立证据或 uniform target/model error。当前 strict410 的已知外部有限 Q 是理论和算法资格条件，并不授权推理 actor 读取隐藏真值。

该工作闭合了有限固定模型中的状态、目标、信息顺序和求解证书接口，并提供实际数据上的语义核验。未闭合的是真实高维 Hepta 的全条件核、共享神经参数的全局最优、统一有限精度 totality、自然任务 generalization，以及可重复的动态调度/正 running NDU 学习收益。

## 参考依据

本文件的有限递推、误差界及具体代码给出自含推导；已有仓库成果的继承范围在第 1 节注明。相关原始文献是：

- Pham 与 Wei，离散时间 McKean–Vlasov 控制，以边缘分布恢复动态规划，并讨论均值方差组合问题：[原论文](https://arxiv.org/abs/1511.09273)。本文件的 Psi 增广和 harmonic 约束问题不是直接引用其结论当作已实现证据。
- Duffie 与 Epstein，*Stochastic Differential Utility*，Econometrica 60(2), 353–394, 1992：[作者公开全文](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)。递归偏好涉及不确定性揭示时间，其定义不能只由 terminal law 代替。
- Gretton 等，*A Kernel Two-Sample Test*，JMLR 13, 723–773, 2012：[原论文页面](https://www.jmlr.org/papers/v13/gretton12a.html)。
- McDiarmid，*On the method of bounded differences*，Surveys in Combinatorics 1989, 148–188：[出版社原件](https://doi.org/10.1017/CBO9781107359949.008)。本文件另行给出适用于 prefix 树的逐节点影响常数及 nested 偏差界。
