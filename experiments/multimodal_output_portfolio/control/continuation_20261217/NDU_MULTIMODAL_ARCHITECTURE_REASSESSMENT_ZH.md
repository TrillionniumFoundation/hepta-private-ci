# Hepta 多模态 NDU 控制：当前架构判断与实现落点

## 1. 判断

用户提出的 encoder → forward output 初值 → 递归 NDU → 动态 output portfolio，在数学上可以形成一个明确的随机控制问题。组合中的可控对象包括各模态的生成进度、继续细化的计算量、跨模态交换、停止与最终交付；训练再优化 encoder、共享神经元动力学、解码器和控制器参数。要得到可核验的最优性，必须同时指定状态、可观察信息、动作、物理转移、递归目标、质量约束和允许的策略族。

当前工作的实质进展是：固定的真实小模型已执行完整条件策略列；三个递归目标在冻结的一列/两列策略族中已有代数最优性证明和独立保存数据复核。全模态基础模型、端到端训练加速、共享神经网络参数空间的最优性及自然数据总体提升仍需单独建立。有限训练实例上的严格数学结论不会自动跨越这些边界。

本报告以研究分支已发布提交 13a6e8d7c19be912ff43b0033f10a48dd31031e7 为基线，并纳入本批 A/B/C 实际原件和 Colab 私有往返的正常终态。主仓另以 bbe2f802c42748a3fbc53ad04937058f0dc459d9 为本轮已读固定版本；分支正在由其他工作推进，不能把二者称为同一个已合并产品版本。

## 2. 从 Merton 类比到实际生成状态

令输入 x 含文字、声音、图像和视频，初态写作 s0 = I_phi(E_phi(x), request, budget)。仅有一个 embedding 通常不足以保证 Markov 性；当前输出、记忆、剩余预算、时间、随机环境信念以及当前质量承诺也要纳入状态。若两个不同历史得到同一状态但未来收益/转移不同，就需要扩充记忆或显式 belief，而不能仅把旧历史换名为初值。

动作 a_t 可以同时包含模态计算份额 u_t、神经元/电路路由 r_t、局部更新参数及 STOP。物理生成先发生，随后得到可公开反馈，再更新状态。最终输出 y_m = D_theta,m(s_T)；终端质量来自固定外部评价 Q_m(x,y)。训练目标与推理中的局部回报必须使用同一目标版本及成本口径。

金融 Merton 模型的财富过程、自融资条件和可交易资产，不能直接当成文本/图像混合的物理规则。可继承的是动态规划和随机控制的结构。文献基础分别是 Merton 1969 的连续时间组合选择，以及 Duffie–Epstein 1992 的随机微分递归效用。后者在适当光滑 Markov 条件下连接广义 HJB；这不是任意给定神经过程都已有解析解。[1][2]

一个可实施的 Markov 表示为

    dS = b_theta(S,a) dt + Sigma_theta(S,a) dW,
    dU = -f(S,a,U,Z) dt + Z dW,
    U_T = Phi(x, y_text, y_audio, y_image, y_video).

在适当存在性、可积性、比较性和验证条件下，候选 V 满足

    0 = V_t + sup_a { b·grad V + 1/2 tr(Sigma Sigma^T Hess V)
                      + f(s,a,V,Sigma^T grad V) }.

这条表达式定义了目标和控制问题；还需要状态充分性、真实转移/成本估计、终端评价及数值误差界，才成为可用推理方法。存在不可由当前 Brownian 驱动表示的随机性时，后向表示还需相应正交 martingale 项，不能省略信息结构。

### 两模态局部解析子问题

在已冻结的完整 critic 及特殊受控时钟模型 dX_i = u_i mu_i dt + sqrt(u_i) sigma_i·dW 下，令 v_i=sqrt(u_i)，u_i≥0、sum u_i≤1。若递归生成元的风险项为 -(gamma/2)|Z|²，局部受控 Hamiltonian 可写为 v^T M v，其中

    M_ij = 1/2 (sigma_i·sigma_j)(V_ij - gamma V_i V_j)
           + 1{i=j}(mu_i V_i - c_i).

对两模态，如果交叉项为正，正象限最大特征方向给出混合份额；若交叉项非正，最优可在单模态端点或空闲点取得，须保留零/相等退化情况。这个计算只是给定 V 后的一步局部求解。若有未受控但相关的噪声，展开 Sigma 后会出现关于 v 的线性项和交叉 Hessian 项，不能继续套用纯二次形式。前期文档的完整推导和反例在本研究分支的 Merton 子问题交付中保存。

本批进一步推导[质量promise扩状态HJB](quality_promise_hjb_v1/THEORY_ZH.md)：若dB=K dW，Z还含K^T V_B，HJB出现状态/质量的交叉二阶项。固定K时局部Merton式通常变成v^T Mv+ell(K)^T v+C(K)，不能直接套纯特征向量规则。只有负定及真实可行条件都满足，才可按已给Schur补消去K。公开信息、终端质量可测性、初始条件和边界假设均明示，独立peer已核。

## 3. 当前实证链已经走到哪里

### 3.0 实际 encoder 输入与状态压缩

固定bank的64份forward原件及绑定源码已独立核对：图像pixel_values为1×630×768、音频input_features为1×99×128、视频pixel_values_videos为4×630×768，实际model(**moved)进入对应数值分支；塔调用总数为vision32/audio16/language64。这支持真实四模态数值输入路径，不能解释为全部先转成文字代理。

每个packet的四个模态分别做一次forward，经池化和L2归一化得到四个768维向量；下游各自affine+tanh压到4维，再拼为16维状态。原任务含部分caption和规范化损坏媒体，完整processor/hidden原词未保存，只有shape/dtype/hash。这仍不能证明模态的语义因果贡献、Markov充分性或总体泛化。详见 [encoder原件审阅](encoder_input_audit_v1/READOUT_ZH.md)。

### 3.1 三种递归评价与固定策略族最优性

冻结的生成器为完整 677ddee8…，质量底线独立绑定到原 95899eacd…；同一组真实输出和物理路径 law 支撑 mean、逐层 mean−Var/4、implicit cubic 三种递归目标。评价保留 hidden-J 与首次 continuation 揭示 J 两个明确的信息结构。

实际递归评价共 288 条记录、36 个总体汇总；独立保存数据复核完成 296727 项谓词检查。随后单调性证明的唯一实际核验完成 16 根、6 个双列根、56312 项检查；第二个独立 reader 完成 64350 项保存字节和有理数检查。谓词数包含格式与规范化核验，不是独立样本数。

六个双列根有相同的初始动作 law 与首个完整公开组 reach。对组内 A/B 混合概率 p，令 m(p)、s2(p) 为均值和二阶矩：

    F(p) = m(p) - alpha (s2(p)-m(p)^2),
    F'(p) = Delta m - alpha Delta s2 + 2 alpha Delta m m(p),
    F''(p) = 2 alpha (Delta m)^2 >= 0.

全部实际组满足 F'(1)≤0，且每根/profile 存在正 reach 的严格负组。外层递归的单调性条件成立，因而根值对 p 严格递减。原四质量线性约束给出 [L,1]，所以连续族最优为 p=L；u64 格点最优为 ceil(2^64 L)/2^64，恰好等于现有控制器，而不是重新选择更有利参数。

| 域 | 输入索引 | 原 L | 当前 u64 阈值 |
|---|---:|---|---:|
| public_history | 1 | 45791/49018 | 17232340321498920357 |
| public_history | 2 | 8163/13298 | 11323565338674317179 |
| public_history | 3 | 1193/9357 | 2351925369235384748 |
| actor_feature | 1 | 1786/2513 | 13110181024928475602 |
| actor_feature | 2 | 47049/53192 | 16316379566926618552 |
| actor_feature | 3 | 3511/4156 | 15583859105580903688 |

平均连续族最优至当前 dyadic 选择的差界约为 1.13e−23 至 2.10e−23；它量化的是固定两列族内的舍入差，不是对所有网络策略的近似误差。

在原完整来源条件 law 和原 evaluator filtration 下，错误率 epsilon(x)∈[0,1] 产生 p_eff=epsilon+(1−epsilon)p64，始终落在 [L,1]，由单调性夹在全 A 与成功端点之间。三个 profile 的总体保守提升下界均为正；public 分别约 .03447036、.03470434、.04702009，feature 分别约 .03445509、.03468847、.04700759。额外公开错误状态、票字或私有 J 会改变递归效用；相同终端分布不能替代相同 filtration。这一点也与递归效用的信息偏好文献一致。[3]

### 3.2 真实神经前向调用

唯一实际 science 任务 1a291f7459b-774e-b5fc 的正常运行时终态为 succeeded、exit0，完整 stdout 159 B、stderr 0，输出持久化与终态确认均为 true。完整56件45965732 B现已接收，22个graph的全原字身份已核，另完成53420项独立保存数据检查。

| 实际项目 | 观察值 |
|---|---:|
| 完整条件策略列 | 22 |
| generation head / decode | 各 1672 |
| reference policy | 198 |
| controller act | 990 |
| 输入/目标 decode | 64 |
| 根条件 law | 16 |
| 科学 CPU（verification 快照） | 32.6939137 s |
| 科学 wall（verification 快照） | 45.3281702 s |
| 科学 RSS 高水位 | 361742336 B |
| 科学 cgroup 内存上限 | 1 GiB；swap 0 |

process_receipt 的稍后快照为 CPU32.945928135 s、wall45.641730345 s，属于同一次运行的出版阶段，而非另一次实验。完整科学目录 38 件、45921394 B，加 carrier 18 件、44338 B，总56件45965732 B。真实生成后的媒体、状态、reference policy、质量/费用、Q32 reward 和原路径逐项比较由本次 driver 执行；完整保存数据的独立复核已正常exit0，核全部22图/56件、保存的动作与叶law、质量聚合及端点约束；并未重新评分原媒体。

实际控制直接使用固定整数 counts，原 NN policy 保留为对照。当前没有真实 entropy 调用、一般递归 evaluator 调用或 promise 值安装；没有更新权重或作部署采用。全部原始视频与 encoder 也没有在这一 science 重跑，输入是已有的固定训练 bank。不能把此表称为端到端基础模型训练。

### 3.3 权重级修改与开发下降

fixed55 一次实际修改了 110 个 F32 参数词，得到 583913b2…；完整 105 原件35181602 B 已接收和独立复核。训练2432000 PCM 样本逐项符合 C=A+z55，456个非音频 payload 保持，原32条质量下限通过。严格训练 CE 增益下界为正，但规模约1.85e−8，开发集观察为负。19个负 occurrence 与最小整数 SSE 差−1415790均保留。

这说明局部权重编辑的实现链已可核验，同时暴露了当前方向的泛化问题。已冻结并执行的纯保存数据分解用 A=旧输出、B=A+理想整数残差、C=实际新输出，逐发生计算

    D_ideal = 2 e·z - ||z||²,
    D_actual - D_ideal = 2(e-z)·epsilon - ||epsilon||²,
    e=target-A, epsilon=C-A-z.

它可以区分方向本身在开发集上失效与浮点实现偏差，不能据开发观察再挑选 z 并继续把同一数据称作独立验证。本次分解已经一次正常完成：16context、304发生、4864000个PCM对应，22原件390194B。开发原A-law下理想SSE改善为−3857543202/1024，实际为−3857552423/1024，净修正仅−9221/1024，law-shift为0；下降已经存在于理想方向。32个开发发生共有34个PCM词偏差1并改变feedback，保存h/head输入和policy计数仍同，不能将严格direct=false误读为h已改变。该结果没有选择新候选或采用部署。完整结果见 [A/B/C实际分解](shared_audio_fixed55_f32_v1/abc_saved_data/ROOT_REPORT_ZH.md)。

## 4. 主仓代码与研究线的关系

固定bbe2f8的NDU 51个直接源码与5个bin已完成逐项全文审阅，连同明确Cell/Agentd/Intelligence/CI共94文件，详见[完整源码审阅](main_bbe2_ndu_source_audit_v1/REPORT_ZH.md)。其余清点条目仍为metadata-only，不称全仓语义闭合。已核真实Cell/native请求、Cell→Group observation、Agentd训练/发布/预测、portfolio/path-module bin与rollout evaluator的调用；已有系统能力与完整未来law仍有明确接口边界。Z坐标投影在研究分支已有窄修复，固定main尚有整合差距；本批不重复修补，不声称未执行的Rust测试通过。

| 源码/文档 | 实际职责 | 与本目标的距离 |
|---|---|---|
| recursive.rs | 1..512步、标量、确定性、Q32 的反向递推与投影 | 还不是随机递归效用或学习到的 FBSDE |
| covariance / 条件矩说明 | 同一条件层内中心化，解 Z Sigma=B，支持白化坐标到Q24 | 线性代数正确性还需要条件识别、系数与真实消费者 |
| modality_portfolio.rs | 固定8输入profile、最多2次refine，比较外部提供的5个动作值并核成本 | 自身不学习critic或求解全局Bellman；独立bin通过#[path]接入并运行其protocol；普通library未导出不等于不可达 |
| generation_rollout.rs | 已完成联合rollout的有界输入转接，测得总wall成本只计一次 | 事后评价接口，不执行encoder/生成器，不产生动态策略 |
| NDU_FBSDE_SPEC | 联合state/动作/参数、协方差约定和训练边界 | 明确需要状态充分性、非制造奖励、真实未来收益和实现证据 |

这批原生组件可以作为后续集成的基线，但应保留研究结果与产品消费者的具体对应关系。不同分支的源码、文档与运行原件不能用同一个版本号笼统代替。

## 5. 训练和推理的可执行结构

推理应围绕“真实生成一步—得到反馈—更新公开状态/belief—重新决定继续、细化或停止”构建。每个生成器实际 forward 的输出和动作上下文都必须进入事件图；费用记录一次，时间点明确。固定策略族先获得精确 law，再训练近似critic或policy，避免把保存的目标分数当作执行时可偷看的观察。

训练分三个有依赖的层次推进：

1. 冻结 encoder/decoder，学习或验证全局 continuation-value 与预算分配。必须与固定预算、固定顺序、普通门控和相同动作空间基线比较，控制模型容量与总计算量。
2. 联合更新共享 Hepta 动力学和模态输出头。可用有依据的展开梯度、隐式微分、adjoint或score-function估计；后向效用值 U 和 martingale 系数 Z 本身不等于参数梯度。直接权重编辑是可比较的更新算子，其质量/成本与泛化须独立验证。
3. 再放开 encoder 与共享stem，评估真正端到端的跨模态迁移、长时间依赖、模态缺失与停止行为。新数据、独立测试和扩规模证据不可由8个训练实例替代。

固定可微事件图上的[递归伴随模块](recursive_ndu_adjoint_v1/ROOT_REPORT_ZH.md)现已实现，包括终值、归一化law、logit及profile导数和共享节点累加。两项首次数值缺陷已修复；12个共享参数案例×2步长的最大保存差为2.98e−11，独立数学/静态peer完成。它还需真实模型Jacobian，不能直接作为硬counts/codec的精确梯度；原负历史保留。

为缩小连续policy到硬16票的执行量化，[新整数接口证明](unbiased_action_ticket_v1/THEORY_ZH.md)使用同一均匀64位字的60位舍入字段与4位动作票，构造每动作至少一票的随机数组；边际动作概率为(N+11w_i)/2^64，N=2^60。最大余数投影使TV误差至多33/(40N)，已一次正常完成585权重/68400输入字与B=60完整区间恒等式检查。该候选没有接入真实源或HIA，没有改变当前训练配方，也不把有限量化的参数导数称为连续导数。字段需每决策独立且不额外披露；复用或披露会改变路径law/递归信息语义。

一个合理的动态质量状态是“承诺的剩余终端质量”。对固定受控 law，若 B0≥κ、E[B_{t+1}|F_t]≥B_t，且 B_T≤Q，就能通过塔式条件期望得到 E[Q|F_0]≥κ。这里是条件期望质量约束，不是每一条随机路径都达到κ。要通过Bellman局部优化，需要允许的策略族对分支拼接封闭；共享神经网络一般不自动具有这个性质。当前固定列族的最优性不能跳过这项集成条件。

近似critic扩规模的[误差递推与选择界](recursive_ndu_approximation_margins_v1/THEORY_ZH.md)已单独给出。当前implicit profile的继续值Lipschitz系数8/9、条件law-TV系数10/9；physical质量误差按系数1累积。2epsilon+xi的选择界要求同一个可行候选集，近似质量门改变菜单时另有inner/outer差。全部实际统一误差尚未测得，原饱和文字floor=1须保留精确支持或一侧质量证明。

### 新执行与连续尺度

[有限递归到连续NDU](finite_recursive_to_continuous_ndu_v1/FINITE_TO_CONTINUOUS_ZH.md)已补条件driver与STOP尺度推导：固定1/16停止底票在h趋零时导致瞬停，须另定hazard、自由停止或半Markov模型，并处理jump-risk、费用及数值精度缩放。H2结果保持原有限事件范围。事件promise桥的原canonical_rational失败已定位并按原producer的[4,64]字段格式窄修复。新实际运行完成hidden-J两catalog、44replay/5588事件/768aggregate，在35.0063 CPU秒触原预算，正常exit2、16件2825248B全收；完整4catalog/88replay仍待完成。[随后 prepared-reuse 实际](recursive_event_promise_bridge_prepared_reuse_v1/ROOT_REPORT_ZH.md)完成一次准备、两catalog、43replay/5461事件，在35.0061 CPU秒截停；15文件2160523B正常收齐，三个已完成bulk物理原字与前版相同。完整四catalog仍未完成，继续消除每replay重复构造controller。三次独立运行均保留。25原件47311025B私有包已在原资源限内完整生成2896152B并CRC/原字回读；此前CPU和尺寸失败保留。

共享115参数首次Colab在public/actor域错误等式处失败，0policy/梯度/Adam；修版分别核两域，保持数学、96步配方及32κ，ROOT本地admission-only 45380项通过。随后[独立本地参考训练](shared_policy_ndu_local_reference_v1/ROOT_REPORT_ZH.md)正常完成192次Adam与227cohort；八项方向导数最大差3.26e−12，mean与implicit目标均上升。但两组全部97个迭代均未过原质量门，参考F32/Hamilton候选均29/32。三条违反行的原baseline余量恰为零，任意正候选episode混合仍违约；随后range-normalized对照在同CPython3.12.16正常完成192更新，梯度最大差5.04e−12；两个目标各97个迭代仍无可行，reference整数通过21/32与24/32，保持未采用。[150785项独立保存核验](shared_policy_normalized_saved_audit_v1/ROOT_REPORT_ZH.md)已正常完成并确认负结果；normalized每profile2280个转换缺原Cn且95个L缺独立重算依据，报告明确保留。下一步区分严格余量门和共享参数类可行性，不能把优化未找到当作数学不可行。

[共享policy的gauge与公平对照](shared_policy_gauge_v1/THEORY_AND_FAIR_COMPARISON_ZH.md)给出全mask=1下每行动作18个有效仿射系数的结构上界，以及原box像|c|≤8、|d|≤24、|c+d|≤24。[精确秩和张成验证](continuous_policy_exact_span_v1/ROOT_REPORT_ZH.md)现正常完成：39个普通组秩18、例外组在其张成空间，独立程序验证全部18坐标。这证明当前共享仿射/tanh头不能精确表示该连续基线表，而非证明32质量约束对整个共享类无解。改成90参数普通Adam仍会改变gradient-cap、moment和projection几何。

## 6. HIA 的实际用处

HIA 最直接的落点是控制器与数值契约：整数动作票、固定点算术、可行集检查、状态转移、停止、预算与结果身份。它能把已验证规则变成小而可检查的原生执行路径。已有 U/Z 固定点对照与有限原生运行证据属于这一层；某个长期未取得正常终态的 HIA 作业仍保留 UNKNOWN，不从其他测试替它补成成功。

HIA 不会替代缺失的终端评价、状态充分性、随机控制假设或训练梯度。全原生实现还要补齐所需张量算子、数值误差、CPU/GPU/NPU后端、内存与批处理、反向或编辑算法，以及与真实生成器调用的实测。应先让同一冻结策略在参考实现和HIA上表达同样的动作分布与状态效果，再比较真实端到端时延/能耗；单个整数kernel通过不代表整体训练已加速。

## 7. 正在推进的具体缺口

* 22真实事件图/56原件全收及53420项独立保存复核已完成；继续完成完整两种可见性的promise消费与事件回放。
* 将递归NDU与质量承诺安装到实际事件执行接口，分别固定hidden-J和revealed-J信息语义。
* A/B/C分解已定位到理想修改方向的开发退化；接下来冻结训练内方向/条件表示修改与新的独立验证方案。
* Colab三入口已经正常切换，私有4096B同kernel往返已COLLECTED且所属runtime释放；正常输入/输出/资源原件全收。Torch/GPU与更大科学任务仍需实际验证，Kaggle通路仍按独立原状态处理。
* 建立实际计算成本、critic误差和状态/转移误差的测量，将有限族证明扩到明确的新策略族；充分标记每次扩大的假设。
* 使用独立自然任务评价与同预算强基线，扩大encoder/decoder/共享stem的联合训练，才检验基础模型方向的收益。

复制传输作业 b658 的历史启动结果仍为 UNKNOWN。正常运行时已对原身份发布 future-launch fence，未重放原请求；这与成功的科学作业b5fc是两个身份。科学原件已通过正常读取全收，传输异常不改写已有科学结果。

## 文献与固定源码

[1] Robert C. Merton (1969), Lifetime Portfolio Selection under Uncertainty: The Continuous-Time Case, Review of Economics and Statistics 51(3),247–257. DOI: https://doi.org/10.2307/1926560 。原论文公开副本：https://r.jordan.im/download/investing/merton1969.pdf 。

[2] Darrell Duffie and Larry G. Epstein (1992), Stochastic Differential Utility, Econometrica60(2),353–394. 原文：https://www.kellogg.northwestern.edu/faculty/skiadas/research/Papers/sdu_Econca92.pdf 。

[3] Ali Lazrak (2004), Generalized Stochastic Differential Utility and Preference for Information, Annals of Applied Probability14(4),2149–2175. DOI: https://doi.org/10.1214/105051604000000756 。

固定主仓源码：https://github.com/TrillionniumFoundation/hepta-private-ci/tree/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-ndu 。

已发布研究原件：https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4e766dbb77b9ec98efcc86e82bbca6c2cce31c1a/experiments/multimodal_output_portfolio/control/continuation_20261217 。

## 精确函数类与全仓覆盖更新

完整tree已按固定root复算1672个Git tree，清点12604文件；[覆盖库存](main_bbe2_remaining_source_audit_v1/inventory/INVENTORY_STATUS_ZH.md)明确区分元数据和语义阅读。[Neuron补充审阅](main_bbe2_remaining_source_audit_v1/batch_01_neuron_implementation/REPORT_ZH.md)新增37实现文件12622行，使Neuron实现50/50全文覆盖，51测试和4examples仍未读；累计131全文文件不代表全仓功能验证。实际Cell V1持久策略是one-hot，输入missing mask不代表requested outputs，下一步沿plasticity owner及worker消费者继续核对。

[连续策略外层约束](continuous_policy_feasibility_v1/THEORY_AND_METHOD_ZH.md)的360变量、232等式、1832固定不等式与24活跃质量行已经正常生成并验证，原κ基线占用见证有效；严格余量LP与共享参数构造仍待实际完成。
