# 完整策略根混合与逐步条件控制：固定 η、有限 horizon 的精确边界

## 1. 已接受实际结论与本稿范围

本稿接已冻结的 canonical single-path law、真实六组 reward 折叠和三策略区间 LP，不改变旧训练、30条路径严格8/30结果、原阈值或任何已有源码。实际输入仍只有已观察训练 identity 1059、205；标签0、2只用于离线打分，不能作为策略选择信息。

Root 正常 ref 1275bee8aa594036ef01b129553135500b8c92c4 的 ROOT_REVIEW.json 记录：新12例全部预期，真实一次 solve 与一次 fresh verify 完成；完整三列的唯一最优权重为(initial_baseline,mean600,full_root600)=(0,1,0)。独立原始 moment160 比较严格分离 mean600 与另两列，mean600 的八条保守 hard 行全部非正。相对 mean600 的新增混合收益为0。full_root600 对baseline改善moment、却不满足quality/pixel门的原负例保留。[S1]

本稿没有新求解、模型、抽样、训练、H、宿主或 ref 操作。所有新反例是明示的有限数学模型，不宣称来自当前网络；全部新证明只适用于以下固定合同。原目录的 raw linear-MAC 不是完整物理成本，decoder、root/internal票实现与全P1078/C512仍未认证。[S1–S3]

## 2. 完整轨迹、历史和根承诺

固定有限horizon、初始公开输入x、参数/buffer/runtime epoch及η>0。终末完整轨迹ω至少记录实际动作、已观察输出、失败/停止/Emit、路径资源支出及支付。所有概率均指同一物理joint law；不以指数倾斜概率计算物理费用。

三条或一般有限条完整策略记为P_a。它们包括全部条件动作、内部随机规则、合法终止、输出和成本；不是单个head值、参数点之间的插值或局部CE。根先抽A，概率π_a；当前实际LP要求π对两输入恒定。票须条件于已有信息独立于未来物理噪声。随后整条执行P_A。

令H_t=h为保留全部有关公开动作/观察的历史，L_a(h)=P_a(H_t=h|x)。对L_π(h)=Σ_aπ_aL_a(h)>0，
\[
 P_\pi(A=a,H_t=h|x)=\pi_aL_a(h),\qquad
 w_a(h)=P_\pi(A=a|H_t=h,x)=\frac{\pi_aL_a(h)}{L_\pi(h)}.       \tag{1}
\]
零质量历史不除法；其任意数学延拓不能被当成已认证、可动态选用的续行。

实际controller若保留了已抽A，则自己的完整信息包含A，其后验就是δ_A。式(1)是擦除私人计划标签A后的观察者/压缩表示；它不授予运行中更换policy的权限。若A/model ID本身是必须保留的公开owner事件，它就必须进入h，不能用下面的边际等价删除该记录。正确保留A通常比重新推断它更直接。

## 3. 命题一：何时逐步行为核与根混合完全等价

假设每个h有相同合法action菜单，所有有关私人状态都已进入h或有已认证的条件分布；给定(h,u)，下一观察、资源、支付、终止标志的joint kernel K(dy|h,u)不再依赖隐藏policy标签。策略a在h的动作核为α_a(u|h)。定义
\[
 \bar\alpha(u|h)=\sum_aw_a(h)\alpha_a(u|h).                    \tag{2}
\]
若这个行为核可在同一真实计算/费用合同中实现，则它和根承诺混合有相同的完整物理/公开轨迹边际law。这里不包括被明确擦除的私人计划标签A；要声称联合(A,trajectory)也相同，须另外保留该标签及其耦合。

证明：假设到h的质量已相同。行为实现的下一联合质量是
\[
 L_\pi(h)\bar\alpha(u|h)K(dy|h,u)
 =\sum_a\pi_aL_a(h)\alpha_a(u|h)K(dy|h,u).
\]
右端正是根混合对(h,u,y)的质量。由有限horizon归纳到终末；所有该轨迹law可测的reward、cost、failure和指标分布随之相同。费用若仅事后认为“大概相同”，此证明不成立；为计算行为核额外调用多个网络也必须计入，不能借数学等价说它免费。

若各模型的下一kernel为K_a而不能由同一(h,u)表达，联合式必须保留Σ_aw_aα_aK_a；只平均α并接任意一个K不等价。把模型ID加入真实action/状态可以描述差别，但其准备、encoder、handover和资源费用也必须进入joint kernel，不能只改标签。

每步重用原π而非w，一般改变law。它相等的精确局部条件是对每个正质量h、每个下一联合事件E，
\[
 \sum_a(\pi_a-w_a(h))K_a^{P}(E|h)=0.                         \tag{3}
\]
w=π或全部续行kernel相同是充分条件，不是默认事实；核线性相关时也可能偶合，必须证明。

### 反例A：忘记根票后重新抽签

两阶段各选bit，最后Emit；完整策略分别固定00、11，根各1/2。所有路径费用相同且预算足够。支付为两bit相等的指示。根混合支付恒1；若第二步忘记第一步/根票并再各1/2抽策略，支付仅以1/2为1。

在固定η>0下，前者moment=e^(−η)，后者moment=(1+e^(−η))/2，严格更差。第一bit为0时正确posterior是w=(1,0)，不是原(1/2,1/2)。同一确定公共费用只给两个moment乘同一正因子，不改变此反例；路径帽仍要计费。

## 4. 命题二：全history策略类的混合关系，不等于当前三列闭包

在同一有限完备history树、非空的合法决策菜单、perfect recall和同一外生kernel下，一个本身在每个正质量支合法且终止的行为策略也能表示成完整确定计划的根混合：对每个决策history h在根预抽动作a_h，计划b=(a_h)_h的权重为∏_hα(a_h|h)。预抽变量独立于未来外生随机量。

对一条终末路径，求和所有未经过节点的预抽动作，各因子和为1；经过节点留下相同的动作概率乘积。因此轨迹law与行为策略完全相同。只有非终末决策节点需要预抽；零概率/不可达处的延拓仍不得被后继新策略当成已认证续行。这是有限乘积展开，不需要把未发生观察提前泄露给策略。

这个构造的目录是全部可行完整contingent plans；一般远大于给定的三条神经策略。任意逐步拼接不必落在conv{P_0,P_1,P_2}。固定共享NN参数类也一般不对逐history拼接封闭。故：
- 在完整history可拼接类中，根随机化与可实现的行为随机化可有相同表达能力；
- 在当前固定三列目录中，root π最优不等于全部动态策略最优；
- 在擦除必要历史的encoder类中，上述等价还可能失败；
- 若新实现成本改变，连“原策略类是新类子集”都要重新核对。

## 5. 命题三：固定η的时间一致性与隐藏累计风险

对正且有限的条件moment，定义
\[
 \rho_t(Z)=-\eta^{-1}\log E[e^{-\eta Z}\mid\mathcal F_t].
\]
同一filtration和同一η下，
\[
 \rho_t(\rho_{t+1}(Z))=\rho_t(Z),\qquad
 \rho_t(c+Z)=c+\rho_t(Z)\quad(c\text{为 }\mathcal F_t\text{可测}). \tag{4}
\]
证明第一式只需 e^(−ηρ_{t+1}(Z))=E[e^(−ηZ)|F_{t+1}]和条件期望tower；第二式提取已知正因子e^(−ηc)。随机未观察费用不能这样提出。

若R_past在h已知，D_h=e^(−ηR_past)，a的剩余条件moment为m_a^+(h)，则
\[
 E[e^{-\eta R_{\rm total}}\mid h]
       =D_h\sum_aw_a(h)m_a^+(h).                             \tag{5}
\]
这里平均的是moment，不能平均CE。两个确定支付0、1各半的CE是−log((1+e^(−η))/2)/η，严格小于1/2。

若累计D未被h观察，且保留状态足以使未来kernel与更早D条件独立，则改用
\[
 \sigma_t(a,z)=E[D_t1_{\{A=a,Z_t=z\}}\mid H_t],\quad
 \pi_t(a,z)=P(A=a,Z_t=z\mid H_t),\quad
 E[e^{-\eta R_{\rm total}}\mid H_t]=\sum_{a,z}\sigma_t(a,z)m_{a,z}^+.
                                                                    \tag{6}
\]
物理未来费用用π，不用σ归一后的权重。条件独立闭合不成立时，继续增广状态或保留完整history，不能凭期望乘积分离。

有限反例：两个隐藏标签各半，D=(1,2)，未来moment=(2,1)。真实总moment=2，而E[D]E[m]=9/4。若未来物理费用=(0,2)，真实费用=1；用σ归一权重(1/3,2/3)会错算4/3。这是概率/风险权重混淆，不是浮点误差。

对固定联合核，令P_o为转移及观察o的概率矩阵，Q_o为同一联合核乘风险因子q=e^(−ηr)后的矩阵。则
\[
 \ell_o=\pi P_o1,\quad \pi'=\pi P_o/\ell_o,\quad
 \sigma'=\sigma Q_o/\ell_o.                                 \tag{7}
\]
设d=σ1、ρ=σ/d、ξ=λ/d，r_o=ρQ_o1，则d'=dr_o/ell_o、ξ'=ξ ell_o/r_o。严格正q与条件矩有限保证正物理支可除；零质量支跳过。r_o不是物理观察概率。这沿已接受的信息状态合同，未证明实际encoder满足它。[S4]

## 6. Bellman、hard门与可拼接性

在完整状态和可拼接策略类中，已观察确定阶段扣费c的递推为
\[
 V_t(h)=\max\{g(h),\max_u[-c(h,u)+\rho_t(V_{t+1}(H'))]\},
\quad
 M_t=\min\{e^{-\eta g},\min_u e^{\eta c(h,u)}E[M_{t+1}\mid h,u]\}.
                                                                    \tag{8}
\]
随机阶段支付必须位于同一joint kernel的E[e^(−ηr)M_next]内部。严格减少的horizon和所有正支的可终止性支持有限归纳；本仓原completion solver正是有限ExpectedValue/固定Entropic子类，仍是binary64数值而非实数误差证书。[S5]

式(4)只说明固定entropic评价的时间一致性，不说明任意新增root约束的可行集合对pasting封闭。当前Wε是根输入分布族，不能在每个内部节点重新任选一个μ并称目标未变；那是另一矩形化问题。

### 反例B：两个root可行策略的逐输入贪心拼接可违反hard门

两个公开输入等重，ε=1/512，顶点为(513,511)/1024及其交换。一个有界辅助指标的baseline为(1/2,1/2)。策略A的指标差为(1/8,−1/4)，B为(−1/4,1/8)。两者的root支持值均为−509/8192<0。

令baseline moment=(1,1)，A=(1/2,1)，B=(1,1/2)。逐输入选择更小moment会在输入0选A、输入1选B，得到moment=(1/2,1/2)，但指标差=(1/8,1/8)，支持值变为1/8>0。每列root可行、局部目标更好，不推出拼接后hard可行。此例的辅助指标与支付独立指定；不假称满足当前图像scorer的质量/像素关联。

要保持全局期望预算，一个可检查合同是携带条件预算承诺B_j(h)。选动作后为每个真实子支o分配B_j(h,o)，要求
\[
 \sum_oP(o\mid h,u)[c_j(h,u,o)+B_j(h,o)]\le B_j(h).           \tag{9}
\]
各子策略分别遵守承诺，tower归纳保证root约束。随机action可将action本身也列入子支，使用其真实joint质量。moment承诺K对应
\[
 \sum_oP(o\mid h,u)q(h,u,o)K(h,o)\le K(h).                   \tag{10}
\]
若q与隐藏后继相关，使用完整joint kernel，不能分别平均q和K。多输入/同μ约束先在root对各输入承诺做全部顶点接合，而不是给每个节点重置完整根预算。未定义这些承诺的局部LP不是原root问题的Bellman解。

固定全局Lagrange乘子λ可给另一条件化表示：若W(s,D;λ)最小化 E[D_terminal]+λ·E[physical features]，则按相同law递推，不能把physical特征改用风险权重。D已观察时写W=Dw、ξ=λ/D，可得
\[
 w(s,\xi)=\min_u E[q\,w(s',\xi/q)+\xi\cdot c_{\rm physical}].
                                                                    \tag{11}
\]
终端为e^(−ηg)+ξ·f_terminal。原hard约束、真实最优λ/强对偶和全菜单仍需独立证据；不能用有限λcap或有限训练步数宣称已满足hard门。式(11)不等于把λc直接塞入指数reward。

要把当前root同μ的八行dual接入条件问题，必须先按μ0=U2和正μ0(x)展开。moment行乘子λ_mk改变指数项系数，其他三指标行乘子改变physical feature系数：
\[
 a_\lambda(x)=1+\sum_k\lambda_{mk}\mu_k(x)/\mu_0(x),\qquad
 \beta_{\lambda j}(x)=\sum_k\lambda_{jk}\mu_k(x)/\mu_0(x).
                                                               \tag{11a}
\]
Lagrangian除固定baseline常数外为Σ_xμ0(x)[a_λ(x)E D_T+Σ_jβ_λj(x)E F_j]。这是逐项展开，物理指标j只取−Q、pixel、raw成本；不能把moment行也当物理cost。使用缩放状态D̃_t=a_λ(x)D_t（D̃_0=a_λ，而原D_0仍为1），以及λ=β_λ(x)、ξ=β_λ(x)/D̃_t，才得到对应的归一化递推；原输入x、全部系数和风险单位均须保留。此恒等式不宣称当前目录dual对扩大动态策略类仍最优。

## 7. 状态充分性、预算与Emit的可执行合同

可见encoder e=φ(h)可替代完整history的充分条件是：每个相同e类内合法动作/终端语义相同，且对每个动作，下一e、所有风险因子/支付、physical资源、失败/停止/Emit事件的joint kernel完全相同；所有未来决策能按e合法实现。若保留root承诺，A必须包含在状态或有充分后验表示。条件还必须覆盖真实可达的每个正支，而非仅两个观察输入。

可接入的状态至少区分：公开请求与模型/runtime身份；剩余horizon；真实剩余资源；已选完整policy及其有效内部cache；已观察token/image/modality/phase；必要的node概率/actor特征历史；累计已知支付D或(π,σ)；额外root约束的条件承诺。具体神经encoder能否压缩这些信息仍未知。只保留字段mask或content digest的相等/不同都不证明数值充分性。[S4–S6]

路径预算更新为b'=b−c_full，所有正支必须保留合法完成/Emit的资源；平均成本不能替代逐路径预算。decoder和终端序列化不能因“之后才做”从预算删去。reset/重启或forced transition也不得擦掉已付款、D、root承诺、约束承诺和已知历史；新的模型版本须重新准入。

Emit必须分清：
1. 封存已观察candidate：终止支付/完整输出必须绑定该实际candidate。
2. Emit触发新生成抽样：需要完整终端joint law；只用旧candidate head值不够。
3. 若为moment优化把新Emit law压成同η CE=g，还须另外保留每个hard指标和逐路径资源/失败支持。一个标量g不能同时证明这些门。

本仓main的recursive.rs是一次已给事件路径上的Q32 clip反向折叠；它没有构造条件law。上述tower/Bellman及线性moment目录不自动适用于该clip程序或一般learned recursive driver。只有已接受固定entropic特例条件才能使用本稿公式；一般driver仍须按原定义核对。[S4,S7]

## 8. 当前三列的严格结论与新收益必要条件

记各列均匀moment真实值为m_a，已保存正包络为[L_a,U_a]。Root独立原始比较给出U_mean<L_baseline且U_mean<L_full，且mean列真实可行。[S1] 令
\[
 \delta_0=L_0-U_1>0,\qquad\delta_2=L_2-U_1>0.
\]
对任意常数混合π，
\[
 m_\pi-m_1
 =\pi_0(m_0-m_1)+\pi_2(m_2-m_1)
 \ge\pi_0\delta_0+\pi_2\delta_2.                            \tag{12}
\]
故除π=(0,1,0)外都严格较差；加入原hard门不改变可行mean的唯一最优性。这个证明强于“上下边界LP恰好都选mean”，但只对已认证的三列、两输入和现有费用口径成立。混合不是必然收益来源。

若t=π0δ0+π2δ2>0，CE相对mean的损失还有无需新增log的下界
\[
 J_1-J_\pi=\eta^{-1}\log(m_\pi/m_1)
 \ge \frac{t}{\eta(U_1+t)}.                                \tag{13}
\]
它说明在同一目录内加入较差列不会产生隐藏目标增益；本稿不计算新的实际权重或小数。

要从新complete continuation列q取得严格收益，至少要有均匀moment低于当前mean的可行组合方向。对一个新增列，记当前hard值g_i^1≤0和方向d_i=g_i^q−g_i^1，完整law混合权重α满足
\[
 0<\alpha\le\alpha_{\max}
 =\min\{1,\min_{d_i>0}(-g_i^1/d_i)\}.                       \tag{14}
\]
并且m_q<m_1才给严格目标改善。任一active行g_i^1=0且d_i>0会使alpha_max=0；不能只缩小正步就保证恢复。对有严格余量的行，有限α可容忍部分不利方向，但必须核全部同μ顶点、路径预算及全部已计费成本。区间实现应用保守上端并完整回验，不把未知误差填0。

新增动态策略、可见分区或状态的价值在于可能提供真正不同的可执行续行列；它们也可能没有改善。仅多做一次选择、扩大encoder标签或取更多随机票，不保证产生满足(14)且目标更好的列。

## 9. 当前哪些重选可由旧数据支持，哪些需要新证据

| 操作 | 现有数据可支持的数学范围 | 还缺的证据 |
|---|---|---|
| 根处执行固定mean600 | 三列两输入目录唯一最优；点质量不需随机root票 | 内部Q52票、真实选择/加载和完整physical费用、decoder/交付及全P/C不能由目录替代 |
| 根据合法公开输入分区后选整条policy | 可建立新的条件目录问题；全policy矩/指标仍线性 | 冻结可见selector/信息合同、全部新增费用和重新核全部门；不能按label或事后有利ID挑选 |
| 固定A，在同一已达前缀继续原policy | 原canonical节点/叶law可用于同policy正质量条件化 | 要用完整LAW/逐叶REWARD而非六个root摘要；费用前缀/terminal/包络须接合 |
| 中途从A切到B | 当前六个root指标不能决定新law | B在A产生的实际token/image/cache历史上的真实node概率、输出和所有工作；旧B自身on-policy前缀通常不相同 |
| 擦除A后用posterior实现原混合 | 命题一仅在共同kernel/可恢复内部状态下成立 | posterior过滤与可执行handover证明；不能每步直接重抽原π |
| 每步取局部最小moment | 只对可拼接、同目标且合适约束状态的完整模型可用Bellman | root hard承诺/前沿、state充分性、真实conditional law和全部physical费用 |

不同冻结NN权重可能改变encoder、actor输入、输出字及后继kernel。要在混合历史上重新计算B，必须定义如何准备B的内部状态、原selected/confidence等特征、已用模态与spent量；若要重算encoder/head，计入真实前缀成本。把B在自己的图像上得到的表用于A的图像没有根据。一次性二状态LP或两个输入的节点一致也不证明一般encoder Markov性。

现有六个root摘要不能唯一确定内部conditional law：一个公平观察后，终端支付分别(0,1)或(1,0)的两模型有相同root moment，却在观察0处有不同continuation。完整逐叶law可区分这些on-policy情况，但不能凭它自动构造跨模型off-policy历史。

## 10. 新增公共成本的三层验收

若每输入有两策略共同的确定附加成本k(x)，且fee=κ，则m'_a(x)=exp(ηκk(x))m_a(x)，条件CE均平移−κk(x)。逐输入比较可抵消；均匀根比较变成新的权重μ^k(x)∝μ(x)exp(ηκk(x))，不能一般抵消。μ^k还可能离开原Wε。

继承原排序/门的充分条件包括：相同正因子在全部输入上恒定；或有覆盖所需点态/重加权分布的证书；或完整重折并重验。分支相关成本须在叶joint law内处理。绝对每路径资源帽始终包含这笔成本。[S4]

因此当前mean的linear-MAC相对余量，或更早约45 MAC/约2e−13 pixel余量，均不能直接支付未计量的root选择、Q52 sampler、非线性、encoder handover或decoder。输入与库函数只改变一点，也需符合原数值/费用合同，不能把word mismatch改称allclose通过。

## 11. 可审的最小后继，不启动新实验

先固定要保留的语义：根承诺继续原A，还是新增公开history条件策略。前者没有新的动态收益宣称；后者必须先列出新增真实action/continuation域和完整成本，不能从终端摘要反造。

最小局部原语可消费一个已认证完整信息态h的若干完整续行joint laws、正moment包络、physical指标、全部正支终止/预算条件和root分配的约束承诺；输出只是局部可行混合/原动作候选。父节点按physical branch质量及风险因子组合，重新核(9)–(10)，最终回到原root全部同μ门。证据不足返回unknown/不获证，不能把baseline保留当严格收益。

本稿没有为这个后继选择新输入、网络、收益阈值或策略权重；没有从两输入推全P/C或外部域。原实际mean最优与full_root不利结果共同保留。仅在真正的新law/费用/信息证据齐全后，才有新的可比较方法收益问题。

## 来源与验证说明

[S1] ROOT_REVIEW.json，ref1275bee8aa594036ef01b129553135500b8c92c4，canonical_three_policy_lp_v1/actual_v1；原blob b3037f73a276e4c12ffb74a86ba22b0c78db13a7，本次全文读取。
[S2] canonical reward完整外层 ROOT_REVIEW.json，ref08893881c38a8f4c2529129bf5fc7218fa95f589，blob af7a5bd2ff9f3fc216908c9dfecf72470ebe2cc0；本次全文读取。
[S3] THREE_POLICY_INTERVAL_LP_ZH.md，blob c48b140ae74084f495cf9b7fa991835e1f797566；六组原投影及固定数值输入身份见该包54ccab752276d59c3bc4950cf604c79e6a1ef284。原source-only状态不倒改成作者执行。
[S4] 已接受 recursive_ndu_method_relation revision_02 contract，正常ref e8730714c5499a9f621cc3be0172f0afa9cd1b13，Root lexical clarification blob3192790df5f1f6e770d614f82a4620f239f78a0e；本次全文读取。
[S5] 原 generation_completion.rs 1046258e8c2beb9de15554bda516b65133033b02 与 generation_control.rs a4d154242f5b9810ed4c3179b4b14d4c4bd9bb78；两核本次全文读取。
[S6] continuation输入最终 proof 3b596bc7f7270b8f17090710be92d26b06324ab3、入口910a7b2b51a5710ff63eb899839381a428f443d6；本次连同原session/evidence独审，无候选执行。
[S7] main recursive.rs e471d92e69c160f9f5c82727e1ce6b7a1be0ed2d 与 RECURSIVE_UTILITY.md 7d706fac79df55512ce6af6af6012c05e6d99a3b，本次全文读取。

纯数学证明不依赖旧模型“应该”产生某数值；actual数字只引用已接受来源。反例和(12)–(14)未形成新模型/资格/LP运行。既有包“220 determinant尝试”应读作110 vertex-pair加110 dual-pair访问；连Cramer的det()调用可到440，原integer_calls帽与已接受actual账不变。原qualification若未预期断言抛出，Root应保留该异常且不进入actual；不把未返回本地records说成完整失败报告。
