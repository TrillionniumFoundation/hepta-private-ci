# 全模态输出控制的条件架构桥

本稿接COMMON_CLOCK_RICCATI_ZH.md（abeb1a0134a5b9902b507aaa9970406b8bf6d163，21087 B / 769b75080d3c6c0195397ba4897e393b775f82cf132ab8ad595577142fa0bd4e）的(C1)–(C15)、共同值盒[-4,0]、regular filtration/真鞅、同mu和全费用条件。编号从§12开始，不改已封clock稿、原子Phi或真实200步实验。

q为联合law，w为资源/动作配置，P为主体偏好，C为风险资本。固定scalar J评价联合已交付输出/失败，不默认按输出独立求和；任务权重是预先标定的J，actor不能事后改尺度。本文无新模型、fit、H、宿主、PEN/UJI/CAL/TEST读取；所有数值例仅解析说明，不执行资格。


## 12. 从 encoder 初值到全模态充分状态：条件桥接

这里的“全模态”是一个待实例化的受控生成过程接口；不把当前两个分类输出改称已实现的全模态系统。主体仍是规范中的System/Domain/Agent/Episode层级。多路输出、一个neuron或DecisionCell是主体过程的组成部分，不各自另设一套NDU效用主体。

encoder调用在τ_enc完成并付清原费用后产生z0=E_theta(O0)。这只初始化表示，不自动给Markov状态，也不等于偏好P0。适当的状态接口如下：

| 字段 | 用途 | 压缩/精确要求 |
|---|---|---|
| root task/context、encoder模型身份与z0 | 条件生成起点 | 可学习压缩，但需同控制joint operator充分性或有界缺陷 |
| 各输出的生成prefix、token游标、latent、KV/neuron H | 后续实际生成动力学 | 可在证明下压缩；不能仅以同末logits替代 |
| 可见完整history或belief pi_t | 未知task/latent/偏好的条件law | Bayes或过滤更新须同root law与实际观察；零证据事件不可硬猜 |
| true P、P_hat、版本、年龄 | forward preference与已付估计 | 不同变量；driver用注册true P，actor只能读允许字段 |
| physical clock、busy phase、pending command | 正时长工作和可中断边界 | 精确保留；未完成服务不暴露返回值 |
| active/paid/completed/delivered masks | token/output完成和是否重复收费 | 必须精确；success与只完成内存计算不同 |
| balance/held/spent及期限 | 物理资源可行集 | 必须精确，逐坐标守恒；不能由高效用抵偿 |
| C_j、有限law密度L^k及对应资本 | 输出风险约束 | 同root law的条件资本；不是critic自报风险 |
| 权重/utility/decoder/task epoch | 固定目标与策略身份 | 必须绑定；改J或驱动系数的标定是新目标epoch |

所有encoder、belief更新、critic、估计P、控制器求解、decoder和可能的预计算都有实际动作/费用。sigma-代数适应性仅排除未来随机信息，不会阻止已知完整输入下的免费计算；可执行程序接口还必须限制可读字段和真正发生的算术/服务。

精确充分性命题（有限停止目录）：设两历史h,h'映到同S，其exact执行字段相同，合法动作有双向费用保持lift；对每个动作，完整过滤segment、时长、true-P路径、资源/失败/输出、下一充分状态具有相同条件joint law，且注册driver、J和终端映射一致。目录有限、拼接合法、所有停止算子单调且闭于共同盒。这里“完整过滤相同”要求规范观察路径空间上同一个usual增广过滤及同一非预见driver泛函；不得另带未记录的提前信号，仅端点/时长联合分布不够。则任一可lift策略的值及逐输出风险由S决定，Bellman最优值在该目录内也由S决定。

证明：终端由同一映射给相同值/风险。反向一步，相同的完整segment意味着同一个stopped算子；下一状态的归纳continuation相同，故每动作值和普通风险期望相同。动作双向lift使两个sup在同一可行集取值，得到该节点相同。有限次归纳完成。只单向lift时，只能保证被覆盖策略类的值，不能给所有真实动作的最优性上界。连续动作/无限拼接另需可测选择、强Markov与DPP前件，不能由此有限归纳自动推出。

最小alias反例：两可见历史hL/hR的encoder均输出z0=0，预算、paid/completed和时钟完全相同。两同费用动作L/R在hL给终值(-1,-2)，在hR给(-2,-1)。任何a≥0的本稿flow严格保序，所以各历史最优动作相反。只读z0的确定策略至少在一历史损失F_E(-1)−F_E(-2)>0；再多同状态样本不能恢复被删除的信息。保留history标识或更新belief可消除此特定alias，仍不证明一般模型充分。

若状态中未知变量为Theta，belief pi_t=Law_mu(Theta|可见history_t)。一次操作o的新观察Y返回时，更新使用同一个联合似然K_o(dY,dTheta'|Theta,S)，而非分别拟合各模态边际再相乘。动作选择所导致的观察/缺失机制也在K_o中。一般belief是无限维；使用有限latent逼近时，表示缺陷必须进入§15的算子误差。 若true-P/Theta对公共观察G隐藏，而效用BSDE定义在更大的F上，普通posterior的Bayes更新不自动给同一个G-递归NDU；必须额外证明分离后stopped算子保持原目标。不能悄悄把driver换成条件均值。否则full-state HJB至多给受限G-policy的上界，其依赖隐藏状态的selector不能作为可执行最优策略。公共常P的最小profile避免了这个缺口。

## 13. Hepta first-passage/reset、生成跳跃与共同噪声

可实现接口把每个neuron/latent的当前状态H、阈值函数g、预测工作模式、clock和reset计数纳入S。声明的理想first passage可写
tau_hit=inf{t>=sigma:g(S_t)>=0}∧tau_fail∧deadline。
须先保证它是该regular filtration下的停止时刻。命中时应用固定状态reset R_hit及utility边界J_hit；有overshoot、同时命中或多输出完成时，必须给一个共同事件kernel或固定优先序，不能默认独立逐路重置。

本稿不把已核的机器步进/remainder、F32 first-hit或有限trace直接认成连续ODE/SDE真实首次穿越。这样的桥接另需同运算/舍入、插值或区间误差、停止规则和费用的原实现证明。reset次数须有显式上限，或由正refractory time/资源消耗给非爆炸界；零时间零成本无限reset不在验证命题内。

多模态可有：(i) latent持续演化；(ii) 付费token采样/符号追加；(iii) image/audio块完成；(iv) paid Emit/readout；(v) failure/deadline/reset。只有实际声明了生成采样或外部噪声才放入随机驱动。固定输入与固定权重的确定性算术可取sigma_H=0，未计算的后缀不是新Brownian信息。随机服务尚未完成也可能揭示survival信息；随机时长不能盲套固定duration的(C6)。

固定一个mu和mode，令连续部分S^c含X/H/P/预算连续坐标/资本，并使用同一个d维W：
dS^c=b^u dt+Sigma^u dW+sum_r k_r^u dN^r。                  (C16)
所有跨模态、P、资本与任务的交叉项保留在Sigma Sigma^T。活动输出数、token数、模式、paid/completed等离散坐标由事件kernel更新，不对mask求导。局部有限mark通道无共同跳；若实际有共同事件，必须改用一个联合mark，不能用多通道对角补偿冒充。

本文已证明的y-only profile仍是dU=-a(P)U(U+4)dt+dM。即使W是向量，y-only并不要求driver依赖Z。若过滤具有所需表示，
dM=Z dW+sum_r K_r(dN^r-lambda_rdt)+dM_perp；
没有表示完备性时M_perp不能删。经典Markov光滑v的Z=Sigma^T Dv只是验证关系，不是用一个Z网络自动证明未知共同噪声已被建模。

若明确提出新driver f(t,S,y,z,k)，则是扩展而非当前NF/y-only实证。这里U仍为主体标量效用；多维backward utility不自动享有相同标量comparison。以下给一个足够的条件比较/验证扩展：f在y,z及有限k上Lipschitz；对所比两解可写差为a_t DeltaY+b_t·DeltaZ+sum lambda_r gamma_rt DeltaK_r+delta_t，其中a,b,gamma是线性化系数而非原物理率，均有界，gamma_r>=-1+epsilon，epsilon>0；lambda有界且总强度可积；无共同跳；解存在，乘积的局部鞅项满足UI，M_perp与驱动强正交。定义
dGamma=Gamma_- [a dt+b·dW+sum_r gamma_r(dN^r-lambda_rdt)]，Gamma_sigma=1。    (C17)
每跳乘1+gamma_r>0，连续Dolean指数为正；有界系数/有限时域下再明确要求相应随机指数为真鞅。Ito乘积中的b·DeltaZ及lambda gamma DeltaK协变项消去driver同项，故
DeltaU_sigma=E_sigma[Gamma_tau DeltaG+int_sigma^tau Gamma_t delta_t dt]。 (C18)
这就是扩展比较。与§9相同的有界terminal、合法边界和pasting归纳给验证上界；最优selector若不可执行或需未付费信息，不能取等号。这里只给条件命题，不声称所有quadratic-z、任意跳聚合或一般BSDE均满足前件。 新driver还须另证共同值盒不变，或声明新的有界取值域；不能自动继承a(P)y(y+4)的端点不变性。

该扩展的HJB把(C13)最后一项替为
f(t,S,v,Sigma^T Dv,{v(R_rS)-v(S)}_r)。                       (C19)
非线性自然utility跳J_r必须另推完整transformed driver，不能把K_r随意写成J_r(v_next)-v同时仍沿原比较。受控正时长生成/head仍使用(C14)，含完整内部过滤；即时token/reset若收费，应在ledger或正确J中计一次，不能默认“v减费用”。

固定非矩形root U时，先对每个同mu评价同一共享policy。风险资本可按§8用共同参考law；递归utility的每mu算子须使用各自正确条件law/密度变换。不能在每节点独立min_mu以产生另一个Bellman，再称原root问题。只有另行给条件矩形集合及稳定pasting，才可讨论相应局部稳健HJB；该更保守问题不是自动等价。

## 14. 严格受限的 Merton 式局部配置

Merton原研究通过财富预算、联合扩散和效用建立动态规划；其最优条件仍依赖未知价值函数导数，不能直接给出本项目NN权重的闭式解。这里仅使用先推Hamiltonian、再核曲率与约束的方法。

固定mode/active集合及状态s。只有执行器真实允许连续配置率w，才定义非空凸紧集
K(s)={w>=0,1^T w=1,A_res w<=b_res,w_i=0 if inactive}。
inactive约束也写为A_res中的w_i<=0行，再结合w>=0；(C21)因而覆盖所有约束。原子Refine/Emit目录不自动等于simplex；计算w的critic/QP/router也必须付费。

设b(w)=b0+Σ_i w_i B_i，Sigma(w)=Sigma0+Σ_i w_i S_i。此显示公式限jump、driver及其他项对w独立；若另有仿射/二次项须逐项加进g/A再核曲率。展开共同协方差得到
H(w)=const+g^T w−(1/2)w^T A w，                              (C20)
g_i=B_i·Dv+tr(S_i Sigma0^T D²v)，
A_ij=−tr(S_i S_j^T D²v)。
D²v对称使A对称，跨模态项不能删。一般z-driver会另生w依赖，不保证(C20)或凹性。

若A在可行方向非负半定，H在K上凹。可行w*若满足
Aw*−g+nu·1+A_res^T lambda−zeta=0，
lambda,zeta>=0，lambda_l(A_res w*−b_res)_l=0，zeta_i w*_i=0，   (C21)
就是全局QP最优。证明：凹性给H(w)−H(w*)≤(g−Aw*)·(w−w*)，代入等式及互补约束得≤0。严格曲率给非退化方向唯一性。必要性须相应约束资格/多面体正常锥条件；它不是一般非凸NN问题的最优性定理。

仅A=kappa I+c11^T、kappa>0且1^Tw=1时，完成平方给
w*=EuclideanProjection_K(g/kappa)。                          (C22)
只有K为完整simplex才是普通simplex投影。仅切空间曲率标量还不够：A=I+1u^T+u1^T把有效线性项改为g−u。Q52四格q投影修正联合概率表示，未给g/A或证明资源w满足(C20)；同投影代码不等于同优化命题。

跨mode、付费head、失败、风险与资源边界仍需QVI/完整程序控制。局部QP不解出未知全局v，continuation凸性也不推出D²_s v负定。

一级来源[4]：Merton(1971), Optimum Consumption and Portfolio Rules in a Continuous-Time Model, Journal of Economic Theory3,373–413。
https://www.sfu.ca/~kkasa/Merton_71.pdf
本轮读§3式(14)、§4式(19)–(21)及(25)–(28)对价值导数的依赖。MIT存档是1970 working paper58，不混同年份：
https://dspace.mit.edu/entities/publication/45b93de3-551e-475d-9d42-4724ecd84484
(C20)–(22)在本稿新约束下直接证明，不借原文声明全模态/神经全局解析最优。

## 15. 训练/推理接口与可检查误差

| 模块 | 可训练对象 | 必要边界 |
|---|---|---|
| encoder | observation→context/belief | 充分性或representation/joint-operator缺陷，不能由预测准确率推出Markov |
| forward/neuron/decoder | 合法动作下状态和联合生成law | actual算序、first passage、reset、数值、clock与费用 |
| true-P动力学 | 独立偏好数据识别或固定可控机制 | 不可自由调参消除driver惩罚；策略沿同一动力学控制 |
| J/utility标定 | 外部任务/偏好校准 | 先固定尺度、driver、费用和failure payoff；更改是新目标epoch |
| continuation critic | 同一完整stopped B的Q/V | 表示、采样、数值、量化与BSDE残差分开 |
| actor | 已付可见状态→下一动作/完整程序 | selector gap、求解费用、风险、资源；禁止label/未来head |
| 风险估计器 | 各输出error与joint outcome | 点估计不是上界，资本/接受门另外核 |

最小训练记录是同world/root-law的完整segment：父history/状态、合法动作、开始/返回clock、内部揭示、true-P/估计器版本、paid/completed/held/spent、联合next-state/失败及固定J epoch。只有零散stop logits不足。没有覆盖/同源反事实前件，一条on-policy轨迹不能识别未选动作Q。label只离线造target/评分。

固定时长late-reveal下，冻结suffix值v后target是F_E(Σp_j v_j)，不是Σp_j F_E(v_j)。随机completion、途中first passage、survival信息须用完整stopped算子；仅(duration,next-state)的joint law仍可能不够。先永久冻结suffix，再由同suffix生成上游target；重新训练suffix后旧root target不自动一致。

有限节点误差命题：终端误差e_h有界；真实B_h^a与近似Bhat_h^a在共同盒上统一相差≤d_h，真实B为L_h-Lipschitz；所有动作双向lift到同一物理/信息可行集。定义
Delta_h=e_h (terminal)，
Delta_h=d_h+L_h max_{a,c∈structural support} Delta_c (otherwise)。 (C23)
则|V*_h−Vhat*_h|≤Delta_h。证明：终端显然；其余节点用|max A−max B|≤max|A−B|，先换算子付d_h，再传播归纳continuation差，按拓扑排序完成。跨rank DAG也正确。仅单向coverage则只覆盖相应真实策略子类。

d_h可经明确合法中间算子分解representation/filtration、joint law、clock/failure、数值和terminal缺陷；每项需对完整continuation盒统一，未知不能填0。固定duration after-E核的law TV≤epsilon时，d_kernel≤L_flow·span(v)·epsilon；这不替代未知内部过滤的算子证明。零频率可能分支仍须满足硬预算。

若实际Qhat对真实Q*统一误差≤epsilon_Q，实际合法选择a_pi有alpha=maxlegal Qhat−Qhat(a_pi)，则
0≤V*−Q*(a_pi)≤2epsilon_Q+alpha。                             (C24)
证明是在真实最优/所选动作两端各加减一次Qhat，再用alpha。真实单调递推进一步给
D_h≤2epsilon_Q,h+alpha_h+L_h max_c D_c。                      (C25)
旧secant核给原子profile的更细准确运输；未经joint/clock绑定，不能搬用其数值系数。

一个固定不良策略可有完全正确的policy critic、BSDE残差为0，但另一个合法动作价值更高。故critic一致性不等于策略最优。受限ridge/NN参数族不一定闭于逐节点pasting；oracle最优不等于该参数族可实现。只能验证冻结完整策略或给诚实上界。

最终adoption分开核：可执行资源/clock/paid；同目标逐同mu效用差；每输出资本/风险上界；实际交付/失败定义。有限已暴露fit law、独立校准统计与population结论不能互相替代。当前接口没有运行全模态连续生成求解器，没有新的模型/teacher/fit或科学资格；它给出了该目标成立的明确数学和实现前件。

## 16. 已存精确 regret 的回溯界与下一损失

固定原同mu、同oracle V*、同候选π和同共同付费baselineβ，记D=V*−Vπ、G=Vπ−Vβ。令U_L以真实局部regret r作源、原L作传播：
U_L(h)=r(h)+Σ_child p L_h U_L(child)，terminal无child。        (C26)
真实D用正κ代替L，D=r+ΣpκDchild。若L>=κ、Dchild>=0，则拓扑归纳给U_L>=D，且
U_L−D=Σp[L(U_Lchild−Dchild)+(L−κ)Dchild]。                   (C27)
因此
G >= (V*−Vβ)−U_L = G−(U_L−D)。                              (C28)
右端正时是有效的同law回溯下界。它使用保存teacher的真实局部r，不是从未知数据预测出的prospective保证。原2δ+α粗下界仍保留；两者不同不矛盾。当前Root报告的exact_local_L、D和Lipschitz slack可按(C27)逐原有理字段核；本稿未重跑分析，不把摘要小数当精确输入，也不把此界换成cheap或总体结论。

令同状态误差e_a=Qhat_a−Q*_a，m为合法动作数，bar e为合法均值。恒等式
Σ_(a,b)(e_a−e_b)^2 = 2m Σ_a(e_a−bar e)^2                    (C29)
由展开两平方和直接得出。共同偏移不会影响未被额外处理破坏的argmax，而span(e)而非2max|e|控制动作误差。这支持一个预先固定的advantage/pairwise loss，但不保证未来动作改善。

可以保持原4个绝对Q输出而拟合
L_adv=Σ_h omega_h Σ_(a,b合法)[(Qhat_a−Qhat_b)−(Q*_a−Q*_b)]²，
并另加预定绝对value/anchor loss。L_adv耦合动作列；原独立列稳定fitter的Lbar/投影/下降结论不能未经新Hessian推导直接继承。另一参数化是合法固定reference b(h)：Qhat_a=Vhat_ref+Ahat_a，Ahat_b=0；目标分别为Q*_b与Q*_a−Q*_b。只有明确的权重域/量化/实际算序，才能声称与原输出能力或成本相同。

Phi(y+c)−Phi(y)=c[1+a(2y+c+4)]。                            (C30)
所以状态wise gauge不具递归平移不变性。绝对V必须在child backup前重构；不能把每child中心化后的advantage直接当U。全局offset小、policy排序好、Bellman值一致是三件事。若要做change-of-variable，须连driver、terminal和边界一起变换。

共同offset对argmax的不变性还依赖实际pipeline：饱和clip、Q24/Q32舍入、溢出拒绝和tie→Abstain可改变所选动作，故alpha始终按实际合法读出/选择核。新advantage不能通过偷偷去掉旧费用、clip或tie产生伪改进。

绝对值输入仍须包含充分history或有诚实representation缺陷。相同actor输入可有不同的共同value offset但同一最优动作；这会使uniform Q误差下界大而policy regret为0。反过来，共同输入下最优动作冲突不能由改loss消除。finite alias桶只能给其限定目录内的结论。

下一设计应在fit来源预先固定loss/特征/约束、阶段冻结和完整程序菜单。原cheap零query/P独立保留；非零driver中须按同clock/true-P重新评价，不能由共同付费根值减5/4096。逐输出风险仍是独立接受条件，utility或advantage上升不保证两风险不劣。此处只给新方法的数学接口，不调本轮CAL/TEST、不改旧weights、不新增科学资格。

## 17. 未截断 affine 的耦合训练与部署误差

以下是独立下一训练 profile 的数学合同；当前已实跑 stable、非零 critic 的函数、权重、200步及输出均不改。令有限 fit 行 i=1..n，已付可见特征 z_i∈R^d 含末尾bias常数1；当前800维输入对应d=801，但一般公式不依赖这个数。动作数m固定，A_i是原合法动作集合且非空。原始utility尺度常数c=64，准确监督t_ia=Q*_ia/c。Θ∈R^(d×m)给未截断预测s_i=Θ^Tz_i，e_i=s_i−t_i；不在loss内调用clip、round或tie。所有z、mask、target、root law、stage/suffix及时间费用身份在训练前冻结。

令ω_i>=0、τ_i>=0、β_i>=0和λ>=0预先固定，R=diag(1,...,1,0)只罚slopes。用每个无序合法动作对一次，定义
F(Θ)=1/2 Σ_i ω_i[τ_i Σ_(a∈A_i)e_ia²+β_i Σ_(a<b,a,b∈A_i)(e_ia−e_ib)²]+λ/2 tr(Θ^T R Θ)。 (C31)
这里的1/2、无序pairs与归一化是新profile的明确常数。不能把旧有序pair式或旧无1/2 ridge的步长直接搬入。

令v_i为合法指示列，m_i=|A_i|，D_i=diag(v_i)，L_i=m_iD_i−v_iv_i^T，K_i=τ_iD_i+β_iL_i。对任意e，e^TL_ie=Σ_(a<b合法)(e_a−e_b)²>=0。于是
∇F=Σ_i ω_i z_i(K_i e_i)^T+λRΘ，
H[Δ]=Σ_i ω_i z_i z_i^T Δ K_i+λRΔ。                         (C32)
H不依赖Θ，并且<Δ,HΔ>=Σω_i||K_i^(1/2)Δ^Tz_i||²+λ||R^(1/2)Δ||_F²>=0，故F凸。m_i>=2时K_i在合法common方向的特征值为τ_i，在合法zero-sum方向为τ_i+β_i m_i，非法方向为0；m_i=1时唯一非零可能值为τ_i。

因此一个无需求谱的可计算全列上界是
Lbar=Σ_i ω_i||z_i||²(τ_i+β_i m_i)+λ||R||_op。              (C33)
||HΔ||_F<=Lbar||Δ||_F由||z z^T||=||z||²及矩阵乘积范数直接得到。若使用任意固定无向加权pair图，只需以该图Laplacian的经证上界替代β_i m_i。当前拟议完全图不额外估谱。Q24特征和有理权重可使(C33)为精确有理上界；F64实现向上包围不能反向舍入。

设训练可行集K闭凸且非空，Θ_0∈K，并且最小值在K取得。对Lbar>0，预先固定二进制步长0<η<=1/Lbar，使用整矩阵同一旧Θ算梯度，再作真实Euclidean projection：
Θ_+=Π_K(Θ−η∇F(Θ))。                                      (C34)
投影最优性给<∇F,Θ_+−Θ><=−||Θ_+−Θ||²/η。光滑性于是给
F(Θ_+)<=F(Θ)−(1/η−Lbar/2)||Θ_+−Θ||²
          <=F(Θ)−||Θ_+−Θ||²/(2η)。                         (C35)
这些结论是未截断凸二次目标上的理想实数步；不是对实际F64代码的未经验证声明。Lbar=0应进入常量目标分支，不除零。

对任一最优Θ*，凸性与投影三点不等式进一步给
F(Θ_+)−F(Θ*)<=[||Θ−Θ*||²−||Θ_+−Θ*||²]/(2η)。
求和并用(C35)的单调性，T>=1时
F(Θ_T)−F(Θ*)<=||Θ_0−Θ*||²/(2ηT)。                         (C36)
这里只得有限凸训练目标率，不得把它换成actor全局最优或真实NDU增益。未罚bias加纯pairwise loss可留下共同gauge零方向；λ>0也不自动给全参数强凸性。绝对anchor/observability以及所需曲率下界必须另证。

实际更新若只有F64梯度、向内可行的L2缩放或近似L1投影，不能直接使用(C34)的Euclidean三点性质。可以继续用同一冻结二次目标的精确有理事后下降门保留“本步未增”；这本身不给(C36)。要恢复有界近似率，须另证对所有v∈K的投影残差
<∇F(Θ_t),Θ_(t+1)−v> <=[||Θ_t−v||²−||Θ_(t+1)−v||²−||Θ_(t+1)−Θ_t||²]/(2η)+ζ_t。
同一证明给平均目标gap <=||Θ_0−Θ*||²/(2ηT)+Σζ_t/T；若同时实际目标逐步不增，末步也有该界。精确投影于带误差梯度时，可取ζ_t<=diam(K)||gradient_error_t||；其他投影误差另外加入。未知ζ不能写0。若监督先舍入F64，下降门需明确它评的是舍入目标还是准确有理Q*/64，二者差另外记录。

耦合梯度必须基于同一旧整矩阵；不能沿旧逐独立列更新原样调用后冒称(C34)。K若为列的Cartesian product，投影可分列，但梯度仍相互耦合。若实际采用依次block-coordinate更新，须另给每块目标/步长/下降证明。参数布局可保持原4输出，但新训练算术、输出序列化和实际typed readout仍需独立绑定；这里没有实现或执行新fitter。

当所有绝对anchor权重τ_i=0时pairwise目标对每行共同偏移不敏感。令v_i^pair=Σ_(a<b合法)(e_ia−e_ib)²。完全图恒等式给v_i^pair=m_iΣ(e_ia−bar e_i)²，故m_i>=2时
span_(A_i)(e_i)<=sqrt(2v_i^pair/m_i)。                       (C37)
m_i=1时span=0。证明对最大/最小两个centered误差用(x−y)²<=2(x²+y²)。这给当前有限行的动作差误差；不是未见状态的统一界。若只知F值、ω_iβ_i>0，则v_i^pair<=2F/(ω_iβ_i)可代入，通常更松。该式也说明平均loss不能自动给未覆盖行或零权行的保证。绝对anchor仍用于真实continuation；pairwise优良不会消除历史混叠或teacher目标误差。

clip后的MSE一般非凸。例如C=clip[-1,1]，loss(θ)=C(θ)²，loss(1)=1> [loss(0)+loss(2)]/2=1/2。故本节不对clip/round/tie后的函数主张凸性或(C36)。若另加所有固定fit行的未截断输出位于clip盒内的线性约束，那是新凸可行集，需要真的投影/验证；它仍不保证未见状态不饱和。

部署分解必须绑定实际相同feature words、layout、master与export。以同一真实Q24输入z为基准，定义raw J单位的理想实数master affine u_a=c Θ_a^Tz，理想实数export affine bar u_a；令实际整数/Q32 readout的最后未clip值为u_a^int，最终Qdep_a=C(u_a^int)。这里只在真实pipeline确实允许这个分解时使用；任何中间round/clip必须计入u^int与bar u的差。C取已冻结的实际区间，本例[-4,4]包含Q*∈[-4,0]。

若逐动作有已核的
b_export,a >= |C(bar u_a)−C(u_a)|，
b_int,a >= |C(u_a^int)−C(bar u_a)|，
则clip的1-Lipschitz性质给
|Qdep_a−Q*_a| <= |u_a−Q*_a|+b_export,a+b_int,a。             (C38)
旧25728/Q24是其原前件下的通用ideal master/export界，不是teacher误差，也不覆盖F64求值或所有integer readout的舍入。实际范数/系数误差界只有在同inputs/pins/函数/量纲的前件成立时才能与它取min；不是在前件缺失时取较小数字。

若训练报告的master预测来自F64实际求值，须再记录b_eval,a>=|u_a^F64−u_a|，从而|u_a−Q*_a|<=|u_a^F64−Q*_a|+b_eval,a。如果直接用F64字代表的准确dyadic系数做有理affine核算，则可直接评ideal u，无须经过这个额外近似步骤；这不是声称硬件求值误差为0。target rational→F64误差也另列。只有已证明仅一次final round-to-nearest-even至Q32时，才能用1/(2Q32)包围该单次舍入；多个中间舍入、截断、溢出拒绝或不同算序不能套这个单步常数。

绝对界以外，令raw master误差e_a^raw=u_a−Q*_a，clip修正h_a=C(u_a)−u_a，部署差d_a=Qdep_a−C(u_a)，实际selected动作j∈A以及alpha=max_(a∈A)Qdep_a−Qdep_j。加减两端真实Q给
r=V*−Q*_j <= span(e^raw)+span(h)+span(d)+alpha
          <= span(e^raw)+span(h)+2 max_a(b_export,a+b_int,a)+alpha。 (C39)
(C37)控制的是span(e^raw)=c span(e_i)，而不是整个(C39)。若所有未clip master分数在实际clip盒内，h=0；否则饱和可以制造平局，即使e^raw是共同偏移也不能删除span(h)。例如所有u同时饱和为同一上界，原排序信息已被删除。

如果pairwise loss使用舍入监督tilde t，则真实span(e_i)<=span(s_i−tilde t_i)+span(tilde t_i−t_i)；不能把第二项省去。另一可用界由(C38)直接给r<=2 max_a(|u_a−Q*_a|+b_export,a+b_int,a)+alpha。两界只有都已核全部前件时可取min。实际tie→Abstain可能选到非最大分数，alpha必须按真正选择计算；即便最终恰是最大分数而alpha=0，也不代表true Q regret=0。拒绝非法动作/溢出/未完成的路径必须按固定失败合同处理，不能在成功数据上补成零误差。

一个可实施但尚未运行的训练记录至少包括：fit row/history/root-law和suffix身份、800实际Q24词与合法mask、准确Q*/64及其舍入证据、ω/τ/β/λ与R、完整Θ、固定K及投影profile、Lbar有理上包与二进制η、每次整矩阵更新/目标门/失败前缀；部署记录另含master/export byte pins、理想实数比较方式、实际Q32词、clip修正、selector alpha和各类数值界。绝对与pairwise target均仅由固定fit原件产生。所有训练/推理工作与原动作控制费用分开记录。

当使用合法reference动作的advantage参数化时，reference必须在该状态的A_i内。原cheap完整程序属于不同的根程序选择，不能假装在已经付费critic/P的子状态仍可无损调用cheap根值。全局比较仍以同一完整程序clock/true-P/law评价；utility改善、risk资本可行、费用/实际交付四门各自验证。

本稿仅确认可计算的凸子问题和误差接口，不把新loss当作已经改善的候选。当前secant回溯数据说明原粗误差包络松，不证明某个新loss一定改善真实策略；绝对表示、同历史目标、实际selector和两输出风险仍需验证。无新fit、teacher、模型或资格执行。
