# 从有限搜索到受保护编辑：全局 NDU 的误差分解与 planner 停止规则

状态：新数学推导与算术接口设计，未运行任何数值、求解器、模型、H、SDK、VM 或 native。本文沿用已经审定的双标量表示、L2/W2 连续性和矩域极值；不把这些已知结果重新命名为新算法。新增的是把不同来源的界放进同一可执行停止逻辑，并明确缺项时哪些结论仍成立。

## 1. 固定目标、两个模型和两个策略类

固定 beta>0、Delta>0，完整收益 G_pi 的定义、初始信息、可用动作、期限、折扣、交易/执行/观察费、停止和 Reset 规则。G 包含所有费用，单位固定。令

J(G)=E G-beta Delta(sqrt(1+Var(G)/Delta)-1)。

beta 的单位是收益的倒数，Delta 是收益平方。beta=0 时单独使用期望控制；本稿双标量接口不把该退化分支塞进 lambda>0 公式。以下有界搜索假设全部相关真实和代理完整收益都在同一已知 [L,U]，R=U-L>0；R=0 时 J 恒为 L。样本最大、最小值不能充当这个统一支持界。

P_F 是在完整信息状态下、满足真实局部及跨时点约束的全部非预知反馈策略。P_Theta 是当前允许的、以原 parent 为锚并通过保护/字节/资源约束的实际参数族产生的策略，且 P_Theta⊆P_F。可行性的含义包括实际 F32 存储、实际前向/动作规则，不只是理想实数参数。

带波浪号的收益与值表示代理环境。比较两个模型前，要建立同一可执行策略在两者中的对应关系；不能让代理 Bellman 使用真实控制器看不到的信息或额外可行动作。共享参数跨历史的约束通常不具备条件拼接闭合性。

定义 J_C^*=sup_{pi∈P_C}J(G_pi)，C∈{F,Theta}；代理值记为 Jtilde_C^*。最优策略可以不取得，所有结论仍用 supremum。所有概率界都针对固定目标，不在评估之后重新选择 beta、Delta、费用或收益定义。

## 2. 外层参数盒误差

对 theta=(lambda,b)，定义

F_pi(theta)=E[(1+2lambda b)G_pi-lambda G_pi^2]
             -lambda b^2-Delta lambda-beta^2 Delta/(4lambda)+beta Delta。

沿用逐策略精确恒等式 J(G_pi)=max_theta F_pi(theta)。对任一策略类 C，取
V_C(theta)=sup_{pi∈P_C}F_pi(theta)，有 J_C^*=max_{theta∈D}V_C(theta)，其中

D=[beta/(2sqrt(1+R^2/(4Delta))), beta/2]×[L,U]。

对所有同支持策略，
|V_C(theta)-V_C(theta')|≤R^2|lambda-lambda'|+beta R|b-b'|。
这一界对 P_F、受保护共享参数族、有限策略库都成立，不要求它们可做 Bellman 递推。

设有限盒 B_i 覆盖完整 D，theta_i∈B_i，所有盒都在有效导数域内，且到代表点的坐标距离至多 h_lambda,i、h_b,i。令
rho_i=R^2 h_lambda,i+beta R h_b,i。
若 u_C,i 是点值 V_C(theta_i) 的有效上界，则

J_C^*≤max_i(u_C,i+rho_i).                 (2.1)

证明：任意 theta 属于至少一个盒，逐策略统一变化界给 V_C(theta)≤V_C(theta_i)+rho_i；再取上确界。没有把未求值的盒删除。

若 lambda_min 是无理数，有限有理外包盒可能伸出 D。此时必须证明外包域上的导数界，或以精确边界/向外区间正确裁切；不能仍无条件使用 D 内常数。未覆盖、未闭合或点值上界未知的任一盒，使该全局上界未知。只看已访问的最大值是下界，通常不是上界。

## 3. 近似 Continuation Q 的有限期误差

固定 theta，令 phi_theta(g)=(1+2lambda b)g-lambda g^2，常数项为 C_theta。以下 Bellman 任务针对同一个代理模型和 P_F。状态 X_t 包含足够的信息信念、累计收益、时钟、剩余预算和约束。终端支付为 phi_theta(G)；若累计收益未被观察，状态要保留相应联合信念，不能偷用真实 g。

设期限 T，T_t v(x)=sup_{a∈A_t(x)} E_t[v(X_{t+1})|x,a]，terminal V_T^*=phi_theta。假设有全可达状态上的统一界

|Vhat_T-phi_theta|≤delta_T，
|Vhat_t-T_t Vhat_(t+1)|≤delta_t， t<T。

令 E_B=Σ_(t=0)^T delta_t。Bellman 算子在 sup 范数下非扩张，因此逆推得到

||Vhat_t-V_t^*||∞≤Σ_(s=t)^T delta_s。      (3.1)

若初始期望的报告值 zhat_0 还含误差 eta_init，且最后常数/求值的向外误差为 eta_num，则点上界为

u_F(theta)=zhat_0+C_theta+E_B+eta_init+eta_num。 (3.2)

所有 delta 必须是对同一完整 Bellman 算子的界。只在训练样本上的小残差、遗漏累计状态的残差、或另一模型算子的残差，均不满足本假设。若用近似转移核，可另给
|(P-Ptilde)v|≤osc(v) TV(P,Ptilde)
等统一界再加入 delta；未知核差不能设为零。本文后面的 payoff-law 项用于另一层真实/代理模型转移，不允许无说明地重复或漏记同一误差。

另设近似动作值满足
|Qhat_t(x,a)-E[Vhat_(t+1)|x,a]|≤zeta_t，
实际所选动作 pi_t 满足
sup_a Qhat_t(x,a)-Qhat_t(x,pi_t(x))≤xi_t。
令 A_Q=Σ_(t<T)(2zeta_t+xi_t)。则

0≤V_0^*-V_0^pi≤2E_B+A_Q。               (3.3)

证明：Qhat 的两侧误差给
T_t Vhat_(t+1)-P_pi Vhat_(t+1)≤2zeta_t+xi_t。
故 Vhat_t-P_pi Vhat_(t+1)≤delta_t+2zeta_t+xi_t。
沿 pi 的真实代理转移望远镜求和，末端加 delta_T，得
Vhat_0-V_0^pi≤E_B+A_Q。
再与 (3.1) 相加即得 (3.3)。初始分布期望不改变该上界。没有额外乘 T，也没有要求所有轨迹误差独立。

在有限已知转移/奖励支持下，可以逐状态动作精确计算或向外包围 T_t Vhat 来取得 delta、zeta；这不要求神经训练。若用有限转移样本，则 Vhat 必须先固定或使用合法样本分割/统一函数类界。对总计M个预声明状态动作估计，且每个被估计的后继值范围长度≤B，相应独立样本数n时，可用 B sqrt(log(2M/delta_Q)/(2n)) 控制全部期望误差，再加入实际残差。这是独立条件样本情形；相关轨迹需按cluster或别的有效设计处理。只看到训练残差小不提供这种统一界。

若 sup 动作未取得，只要实际动作满足指定 xi 即可。若 Qhat 本身就是精确 P Vhat，则 zeta=0；若一个全局神经头无法实现所选动作，必须把实际头的贪心损失计入 xi 或下一节实现损失，不能沿用理想动作的 xi。

## 4. 松弛 gap 的方向，和参数可实现性

在每个 theta 定义
gamma(theta)=V_F(theta)-V_Theta(theta)≥0。
于是
0≤J_F^*-J_Theta^*≤sup_theta gamma(theta)。 (4.1)

证明：V_F≤V_Theta+sup gamma，再取外层最大。一般不是等号，且不能由单个 theta 的 gap 推出整个域的上界。因为 gamma 是两个具有同一统一变化界的值函数之差，它的变化界至多是两倍。因此若每个代表点有 gamma_upper,i，完整覆盖给 sup_D gamma≤max_i(gamma_upper,i+2rho_i)；不能漏掉这第二个网格误差。

一个 gamma 上界用于保证存在接近全反馈值的受保护策略；它不能从全反馈上界中扣掉以获得受保护上界。正确方向是：

V_Theta(theta)≤u_F(theta)-gamma_lower(theta)，
仅当 gamma_lower 是有效下界；
V_Theta(theta)≥l_F(theta)-gamma_upper(theta)，
仅当 gamma_upper 是有效上界。

后一个式子给 supremum 的存在性下界，不自动给已经物化的候选。gamma_lower=0 可以由集合包含关系证明，表示“不扣除松弛”；它不是断言实际 gap=0。gamma_upper 未知必须保持未知。

设近似 Bellman 返回 pi_i∈P_F，已经有点损失 e_i（例如 2E_B,i+A_Q,i）。若将其转成实际受保护参数 pi_wi 时另证明
F_(pi_i)(theta_i)-F_(pi_wi)(theta_i)≤chi_i，
则 V_F(theta_i)-F_(pi_wi)(theta_i)≤e_i+chi_i。
因此在代理环境，

Jtilde_F^*−max_i Jtilde(pi_wi)≤max_i(rho_i+e_i+chi_i)。 (4.2)

证明：将该点的可实现策略值代入每格上界；F_pi(theta_i)≤J(pi)，再对所有格取最大。无需最优策略取得。

如果直接在 P_Theta 中提供点内层误差 e_Theta,i，(4.2) 的目标改为 Jtilde_Theta^*，不需要 gamma 项。但普通全反馈 Bellman 不自动提供这个受限内层误差。

chi 不能仅由权重范数、logit距离、一次成功写入、训练拟合误差或原生 roundtrip 推出。保持原策略/收益法则不变时，修补价值头最多改善估计，不改变真实 J。


## 5. 可验证的实现损失：margin、动作分歧和 law 耦合

存在两条不同的实现路线。

**动作值路线。** 若一个实际头的每个动作输出与 Qhat 的误差全域≤e_t，且实现的 argmax 还有明确误差 xi_machine,t，则它相对于 Qhat 的贪心损失≤2e_t+xi_machine,t。把此量加入 (3.3) 即可。若最佳与次佳 Qhat 的严格差值大于两倍输出误差并覆盖 tie/舍入，动作完全一致。这里要求输出确实是同一 phi_theta 的动作条件 Q；原二元分类 margin 不具有这种语义。

**轨迹耦合路线。** 在相同环境随机性、完整支付与费用下比较 pi 与 pi_w。若匹配历史时两策略相同，且条件于此前未分歧，第 t 步分歧概率的一个非负上界为 pbar_t，先定义 p_t=min(1,pbar_t)∈[0,1]，再取乘积。于是
p_div≤1−Π_t(1−p_t)≤Σ_t p_t。
非负性必须先成立；不能把任意粗上界直接放入乘积。若原上界已经属于 [0,1]，此截断不改变它。
若未发生分歧时完整收益相同，且两者都在 [L,U]，则

||G_pi−G_piw||_2≤R sqrt(p_div)，
|J(pi)−J(pi_w)|≤kappa R sqrt(p_div)，
kappa=sqrt(1+beta^2 Delta)。             (5.1)

对 theta∈D，|phi'_theta(g)|=|1+2lambda(b−g)|≤1+beta R，故还可用更直接的点界

|F_pi(theta)−F_piw(theta)|≤(1+beta R)R p_div。 (5.2)

因此 (5.2) 可作为 chi_i。若只有一般 L2 距离 epsilon，实现的点损失可用 (1+beta R)epsilon，而 NDU 损失用 kappa epsilon。

这些结论需要初始法则、信息结构、动作可行性与费用都匹配。若两个模型即使采取相同动作也产生不同转移/收益，“无动作分歧则收益相同”不成立，应另给环境耦合项。若用保护行 margin 估计 p_t，必须另有这些行对实际访问历史的覆盖保证；354 条既有保护行不自动覆盖全部未来历史。

要用 (5.1) 证明整个类的松弛 gap，需对每个 pi∈P_F 找到受保护 pi_w 且同一个 p 上界统一成立；这常常过强。较可行的是只给外层有限代表点实际返回的 pi_i 建立实现界，使用 (4.2)。这仍需要覆盖各 pi_i 的完整占用历史，而非仅参数空间里的近邻。

## 6. 真实与代理完整收益的误差

已审 L2/W2 引理给：对于同一 beta、Delta，
|J(G)−J(H)|≤kappa ||G−H||_2；
对任意两边际 law，
|J(P)−J(Q)|≤kappa W2(P,Q)。

若两端方差都≤V，可把 kappa 换为
kappa_V=sqrt(1+beta^2 V/(1+V/Delta))。
每次比较的真实和代理 law 都必须有该方差界；父/子比较时是四个 law。不能仅检查代理方差。

为把代理全反馈上界用于真实全反馈最优性，必须有
sup_(pi∈P_F) W2(law(G_pi),law(Gtilde_pi))≤epsilon_F。
于是 J_F^*≤Jtilde_F^*+kappa epsilon_F。仅给已生成候选的 epsilon_j 不足以约束未搜索的最优策略。

若目标只是实际受保护族，则 uniform bound 只须覆盖 P_Theta：
J_Theta^*≤Jtilde_Theta^*+kappa epsilon_Theta
          ≤Jtilde_F^*+kappa epsilon_Theta。 (6.1)
这允许利用全反馈松弛上界而不假装 epsilon_F 已知；但必须把结论标为受保护族范围。

固定候选 j 的真实下界只需要该候选自身的 epsilon_j。若期限原本无限而本稿用了有限 T，遗漏尾部/强制停止费用必须进入 epsilon，或另有已证明的截断界。小权重距离、负 Brier、Q32折扣标量、receipt digest、准确校准或原生算术正确，均不提供 epsilon_F、epsilon_Theta 或 epsilon_j。

## 7. 有限样本 cluster 矩界与后选

对每个预先固定候选 j，将代理或真实完整收益正规化为
Y=(G−L)/R∈[0,1]。
第 r 个 cluster 内有预声明成员数 m_r，允许任意依赖/antithetic。令
A_rj=(1/m_r)Σ_l Y_rlj，
B_rj=(1/m_r)Σ_l Y_rlj^2。
cluster 彼此独立。取固定非随机非负权重 w_r、Σw_r=1；或条件于不依赖待评估结果的设计后使用同一条件假设。

估计 muhat_j=Σw_r A_rj、nuhat_j=Σw_r B_rj。对于 K 个预先固定候选、总失败预算 delta_stat，
t=sqrt[(Σw_r^2/2) log(4K/delta_stat)]。
由两侧 Hoeffding 与 union bound，至少 1−delta_stat 的同一事件上全部 K 个候选的均值和二阶矩分别落在估计±t，裁切到 [0,1]，并满足 mu^2≤nu≤mu。

目标 law 是这个固定 cluster 设计的加权混合：先按 w_r 选组，再在该组均匀选成员。等大小等权时才自然得到 uniform 成员；不等大小而希望全体成员等权，需要 w_r=m_r/Σm。不能用 A_rj^2 替代 B_rj，也不能把每组两成员直接当 2n 个独立样本。

原精确矩域极值模块把上述矩矩形与 mu^2≤nu≤mu 的交集映射为
elltilde_j≤J(Gtilde_j)≤utilde_j。
它保留可达矩域、空域和退化分支。若区间求值本身尚有未吸收的误差 eta_j≥0，再外扩；已经向外包含的误差不得重复扣减，也不能遗漏。

有限 K 的同一置信事件允许在这些候选中依据全部结果选择，父策略若也被选择也须在范围内。若候选由这批评估数据拟合生成、迭代增加或停止规则重复查看，则需条件独立保留集、对完整预声明类同时有效的界、或适当序贯方法。不能将固定 K 公式原样套给未预声明的无限搜索。各误差项若自身也是概率事件，还需共同保证；可分配失败预算后 union bound，无须假定这些事件相互独立。

## 8. 一份可以直接执行的上/下界账

在共同有效事件上，对每个已核可行候选 j 定义

L_j=elltilde_j−eta_j−kappa_bar epsilon_j，
U_j=utilde_j+eta_j+kappa_bar epsilon_j，      (8.1)

其中有理 kappa_bar≥kappa。若原矩区间直接针对真实完整收益，可显式令 epsilon_j=0，依据是收益 law 相同，不是“未提供所以为零”。

每格的代理全反馈上界来自 (3.2)。可另有受保护点上界 u_Theta,i，或 gamma_lower,i≥0。取

u_protected,i=min{u_Theta,i（若已知）,
                  u_F,i−gamma_lower,i（若已知）,
                  u_F,i}。                (8.2)

最后一项来自集合包含；即使 gamma 的上界未知，它仍有效，只是可能宽。未知上界不参与 min，所有可用上界都要有同一目标/参数点范围。若一个盒没有任何有效点上界，不能略去它。

真实上界为

U_F^*=max_i(u_F,i+rho_i)+kappa_bar epsilon_F，
U_Theta^*=max_i(u_protected,i+rho_i)+kappa_bar epsilon_Theta。 (8.3)

相应 uniform epsilon 未知时，从该代理结果转移得到的真实上界保持 UNKNOWN；不能偷换成真实上界。另有完全独立的简单界 J≤U（beta≥0及真实统一支持），可以与已知转移上界取min；转移未知时仅使用U，并明确标成SUPPORT_ONLY。这不是把未知epsilon填0，且不需要外层网格覆盖。取 L_best=max_(已核可行j)L_j，附带实际候选身份。则

0≤J_C^*−J(G_best)≤U_C^*−L_best， C=F或Theta。 (8.4)

式 (8.4) 是事后上下界停止规则：它不需要额外知道 gamma 的上界，因为全反馈上界和实际可行下界之间的距离已经保守地容纳了实现限制。若这个距离很大，不得把未知松弛 gap 设零来关闭差距。若得到 U_C^*<L_best，则至少有边界/范围不相容或共同事件未成立；应报告 BOUNDS_INCONSISTENT，不把负数截为零后宣布成功。

若选择的是最大报告点值而不是最大可信下界，且 |Jhat_j−Jtilde_j|≤eta_j 同时成立，则 (4.2) 给出先验界

J_F^*−J(G_(hatj))
≤max_i(rho_i+e_i+chi_i)
 +kappa(epsilon_F+epsilon_(hatj))+2 max_j eta_j。 (8.5)

每项都有不同职责。chi_i 或 epsilon_F 未知时，(8.5) 不能输出一个有限数。若直接在受保护族求点最优，将 e_i+chi_i 换为受限内层误差，epsilon_F 换为 epsilon_Theta。无需假设最优取得。

优化停止与编辑接受是两个独立判断：

- OPTIMIZATION_GAP_CLOSED：真实目标类的上界已知、共同保证有效、实际可行候选下界已知，且 U_C^*−L_best≤预声明 epsilon_opt。若上界仅用独立支持U，也可停止，但必须明确未使用代理模型或网格来证明该上界。
- STRICT_GAIN_SUFFICIENT：指定子候选 j 与原 parent 0 的 L_j−U_0>预声明 gain_margin。
- STOP_WITHOUT_EDIT：优化间隙已闭合，但没有指定编辑满足严格改善；保留 parent。
- NEED_MORE_BOUND：覆盖、Bellman误差、实现性、统计事件或收益法则误差缺项；指出缺项，不把 UNKNOWN 当0。

严格改善算式等价于
J_child−J_parent≥(elltilde_child−utilde_parent)
 −kappa_bar(epsilon_child+epsilon_parent)−eta_child−eta_parent。
它不授予生产/ACT/OMS/正向adopt权限；现有真实事务的 AlwaysRestore 仍保持。


## 9. 与真实 Hepta 48-feature 字段相接的有限子类

此处只使用已绑定源码事实，不运行原数据。固定 map 的原 commit 为 6b10376f5497738146388dbca5a7d4df130cf185。实际 consumer 是两行 F64 dot 后作 row1−row0；预先减权重再做一次 dot 并不位相同。每个主候选 posterior 假设 h 的物理四词是

W[0,+]=−t_h，W[0,−]=+t_h，
W[1,+]=+t_h，W[1,−]=−t_h，t_h≥0，
a_h=2 exact_value(t_h)。

旧24维对应两行48个物理词保持原字。固定 a_bar=(Σa_h)/12、u_h=a_h−a_bar，理想两参数族为
a'_h=gamma+alpha u_h。
(1,a_bar)是原系数；alpha=0使十二个有效系数相同，在精确读出中只依赖符号边际，不依赖假设关联。这里 alpha/gamma 与 NDU 外层 lambda/b 不是同一参数。

定义一个实际可执行的有限子类的方法是：在第一次数值前冻结有限有理参数集合 A×G，显式加入(1,a_bar)；逐点按原舍入规则形成同一 F32 半字 t'_h=RN32(a'_h/2)，去重完整96词身份，拒绝任何非有限/负系数或原guard失败的字段。不是要求 a_bar 本身能用某个另定 F32 参数网格精确表示。所有旧字及容器非目标字保持原字。

每个保留字段必须相对原 parent 检查

C_old+Σ_h(S_(24+2h)+S_(25+2h))·2 exact_value(t'_h)≤4，

以及原354保护条件、原训练角色/符号保护和已冻结数值误差门。不能在当前 primary 重新设预算锚。有限参数集合只给有限字字段/策略集合，不自动近似全部受保护参数或全部反馈类。

如果观察/奖励支持有限、期限有限、全部费用/停止可行性可在信息状态中计算，则全部可达历史有限。固定编码器在每个历史的特征也因此只取有限个值。对理想两参数读出，每个历史的二元动作比较是一个仿射式：
b_old(x)+gamma·Σ_h(q_h+−q_h−)+alpha·Σ_h u_h(q_h+−q_h−)。
有限条直线及保护半平面将平面划成有限面；每个面上包含 tie 规则的动作序列不变。可以在这个严格理想模型中枚举动作模式，并用模型完整支付计算有限策略 law。这给可实现性分析或松弛 oracle，而不是已经运行的求解器。

实际 F32 编码与两 dot 运算需要逐候选复核。若已对全部相关历史证明
|score_actual−score_ideal|≤e(x)，且理想严格 margin>|e(x)|，动作保持；若存在未覆盖历史或接近零的 margin，则需要第5节的访问概率/分歧界，不能由参数网格密度推出收益连续性。所有实际可行字的集合虽有限，其规模可极大；“有限”不是可在短预算内完全枚举的性能保证。

最关键的语义边界：现有48字段是终端二元分类 margin，不是金融 Call/Put/Continuation Q，也没有在该consumer中定义完整收益法则或 NDU。若另声明一个有限 HMM 的终端误判成本任务，可以在该新任务中使用上述方法；不能把它称为原金融任务已闭合。实际 checkpoint 是否包含全局控制需要的累计收益/预算信息，仍待独立接口与充分性论证。

若在真实可达信息历史中存在特征完全相同而最优动作不同的两点，任一只读这组特征的确定性头都不能同时实现两动作；增加权重算术精度或成功native写入不会消除这种别名。本文不声称已在当前实际64流中发现此类严格collision。

## 10. 有限解析反例：缺项会使哪一步失效

所有例子均为预先写下的合成有限 law，不是运行或实际收益样本。除另注明外 beta=Delta=1。

**G：删掉参数盒误差。** 两策略完整收益恒0或恒1，真实最优J=1。在点(lambda,b)=(1/2,0)，两个F分别0和1/2。把该点最大值当整个D的上界得到1/2<1。网格再精确求值也不能弥补缺掉的覆盖误差。

**B：删掉Bellman/Q误差。** 单步动作支付0或1，theta=(1/2,1/2)，两个phi值为0和1。若Qhat把两者都报告0并tie选支付0，实际贪心损失为1。只宣称“执行了argmax”不使zeta或xi为0；对应残差/动作误差若被省略，会把实际J=0当成接近J*=1。

**R：删掉参数可实现性。** 两个等概率、可观察的信息状态H∈{0,1}，选a=H得1，否则0。P_F可获得恒1。假设受保护编码器把两个状态映成完全相同特征，且头只能依据该特征选动作；其任意固定或独立随机化动作的完整收益都是Bernoulli(1/2)，J=3/2−sqrt(5)/2。不可实现gap为(sqrt(5)−1)/2>0。完整Bellman、无限密外层网格、无统计误差都不能把该gap消掉。这是一般别名反例，不是实际checkpoint的collision证据。

**S：删掉统计区间。** 子策略真实收益Bernoulli(1/2)，父策略恒3/4。一次子评估恰得1时，点估计会接受；但子真实J=3/2−sqrt(5)/2<3/4。该事件概率1/2。固定K个这类候选各进行一次彼此独立的评估并挑出现1者，至少一个假好观察的概率为1−2^(−K)，说明固定单候选误差不能直接用于未控制的后选。它不反驳正确的联合矩区间。

**C：删掉cluster依赖。** 每个cluster两成员完全相同Bernoulli。独立单元是n而非2n。已冻结的n=64、K=1、delta=1/1000解析诊断分别比较正确n和错误2n半径，其原字在统一83例包中；本文不重跑。另(0,1)成员对有真实成员方差1/4而cluster均值方差0，说明mean平方不能替代二阶矩。

**P：删掉完整收益耦合。** 代理子收益恒1，真实子收益恒0，父策略真实/代理均恒1/2。即使代理优化与统计完全精确，报告改善+1/2而真实改善−1/2。epsilon_child未知时不能通过digest或数值算术把它填0。

**W：以小logit距离代替payoff距离。** 两动作的完整收益恒+1或−1。argmax分数从(+epsilon,−epsilon)改为(−epsilon,+epsilon)，分数距离随epsilon→0，但确定性完整收益差始终2，J差也为2。要得连续性，必须有动作margin/访问概率/支付耦合，而非仅参数小改。

**A：把优化停止当作严格接受。** 父与子均恒1，整个可行类最优也是1。最优性gap可为0，但严格改善下界为0；不能据此授正向采用。

## 11. 源码接口、未知值和事实来源

source/planner_bounds.py 是纯有理账本接口：无I/O、模型、求解器、native或自动派发。它只在调用者提供具有相同绑定的数学前提时组合界；digest一致只是身份，不是前提真实性证明。输出明确conditional，production_adoption_admitted恒false。

接口分别保存：
- 固定objective/class/bound/evaluation-event身份；
- 每格cover半径、全反馈Bellman残差、初始期望/数值padding、受限点上界及gamma的上下界；
- uniform payoff epsilon_F与epsilon_Theta，不与候选epsilon_j混用；
- 候选是否属于已绑定受保护族、同时有效的矩值区间、numeric eta和自身payoff epsilon；
- 原parent与指定child身份，停止epsilon_opt和严格gain_margin。

UNKNOWN使用null，不能进入加法。某格未知不从max中丢失；一个候选未知不阻止使用另一个已知可行下界，但原parent未知会阻止接受比较。错误的上下界关系会阻止结论，不clip成好结果。gamma上界保持独立显示，不能用它反向扣除点上界。

有限精确源级病例另列为未来验证协议；当前没有运行这个接口、Fraction检查或反例。HIA可复用已有有理kappa上界/严格margin算术作为最终算术事实的一部分；新的max、长残差和多分母聚合需要独立位宽/溢出证明，不能未经证明沿用u512容量。任何数值PASS仍不发行真实收益误差，也不绕过原AlwaysRestore。

## 12. 原字来源与本稿范围

1. Root全局控制v2：CI blob24bda68ed7adf670b7bd3c90791a1b84711b02f0，11390B，SHAb0164652d1029fe15ae4fd5435d83189aa1c70e110a60481b06a7dd12030f8a3；数学review82592583bd188cbca53148530c6a94488535a78b。
2. 总体矩极值/cluster原稿：CI blob8ad52224b041cebb60e105692cc89363080bc82e，15889B，SHAa55fdc5bdcdffd30e176933883612f59bd246fd07d747f0d4d70f147313ce4f8；原矩参考76088a46e0a99fd72cf077dd15cf0a018e4f31a1保持不变。
3. L2/W2完整独审：CI blobc1d840478930ae8c6b913ba07ad0a7c5072f8804，7844B，SHAbf1f9db8ea189da5a97881b157bb238161690c5b9ebbf00abb8d4e04094a5599，绑定原e5547bcea8b32583f2d0c8aa194328e6a9bdd9a2数学源。
4. 实际48字段map：CI blob4527d4025beb49b40f1ca0a018e94b45387eea71，108278B，SHA146f61fea86e3d23e731c86a6374216029426b6ea37c68202223ff70199469ab。使用其readout_semantics、parameter_fields及语义界限，不读取数组或重新核资格。
5. 原受保护posterior族：CI blob10a608adb2f2b000070bd4bdc316bd36079b7c93，3306B，SHAb19b4ae1fd2af550b1409788aeab8ac3ad35643a46ed57a153cbe3fc1b3136bc。
6. 关联/两参数标准几何memo：CI blobbde35fffb8765ba89d95665a0ae340f5d32df169，6016B，SHA09dde8e597356374ac7ae48597f197c3d52885b7d33a7fc869e104965d6b1288。

实际48/负Brier/native成功记录仅能支持各自已声明范围，未被本稿升级为金融NDU收益证据。实际收益界、uniform模型误差、全域Bellman残差和可实现性gap当前均未代填；本稿没有新的科学执行。
