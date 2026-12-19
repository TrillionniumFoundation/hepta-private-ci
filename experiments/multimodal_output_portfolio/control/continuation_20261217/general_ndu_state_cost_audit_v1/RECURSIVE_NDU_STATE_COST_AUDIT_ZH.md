# 一般递归 NDU、Neuron 状态与固定 CE：有界源码审计

## 结论与本轮边界

研究固定源 b45ee9b0ecba603a79ba7d3fd363c953b6dd802b，root tree 81e6c19889a2e4fbfd276effc777d647d97b7a81；比较基线为此前全量 inventory 的 main45f4d808197b04a6a68ba4b2ac3d6f0c80944573，root tree 4a1d67ec7de0c76cc397ceb4a740cfb01ff53fd8。本轮没有把这两个固定源替换成后来 HEAD，也没有重新观察当前 main ref。[R0]

仓内“aggregator”至少有四种不能互换的含义：一般条件递归风险/效用算子；零噪声 Q32 路径递推；跨 organ 的逐轴聚合及 Pareto/scalarization；本轮固定 η 的有限树 entropic CE。已读实际源码存在后三者的具体核和若干 shadow 子类，但不能据它们声称一般 g 的生产 FBSDE/HJB 求解器已经完成。[S1–S8,M1,F1–F4]

本轮新增完整语义阅读只有两个生产文件：shadow_system2.rs 404 行、sngr_graph_shadow.rs 371 行，合计 775 行/26,684 B。21 账 catalogue 对二者只有 lexical 记录；后续 plan/product 两账未新增其 full 记录。它们在两固定 ref 的 blob 完全相同。该结论限具名账，不宣称任何其他人从未读过。[R1–R4,S1,S2]
既有 recursive/model/affine/continuous_time/lib 和规范按旧全文记录复核，不重复增加新覆盖数。一般 g 数学使用已有独审 b87c3a 与 ROOT 的 Brownian 表示域修订；本轮重新核当前 309 行正文，不重新冒领其引文论文全文。[M1,M2]
没有 AST/import、候选求值、模型、编译、测试、H、tree/commit/ref；没有改门、实验结果或 canonical 状态文档。

## 1. 一般递归 NDU 的精确定义

### 1.1 算子与 driver

工程规范把增强状态写为 S=(X,H,P,B,theta)：任务状态、cell 记忆、偏好、剩余资源、有效参数；合法控制 u=(a,v) 区分实际动作与有界候选参数更新。离散写法为
\[
S_{k+1}=F(S_k,a_k,v_k,\xi_{k+1}),\qquad
U_N=G_J(S_N,Y_N),\qquad
U_k=\mathcal R_J(S_k,u_k,\operatorname{Law}(U_{k+1}\mid\mathcal F_k)).
\]
这里的 R_J 是所注册的条件聚合语义，不能只从名字补成期望、CE 或折扣。目标 J、实际 outcome 标准、合法动作与权限不是可优化参数 v。部署中 selected theta 在 run 内不可替换；v 只改变另行准入的 candidate。[S7 §§3,5]

当前一般 scalar Brownian 扩展的明确形式是
\[
dX_t=b(t,X_t,a_t;\omega)dt+\sigma(t,X_t,a_t;\omega)dW_t,\quad X_0=E_\omega(O_0),
\]
\[
dY_t=-g(t,X_t,Y_t,Z_t,a_t;\omega)dt+Z_t^\top dW_t,\quad
Y_T=G(X_T;\omega),\quad J(\omega,a)=E[Y_0].
\]
固定策略后，相应区间算子由同一个 BSDE 的解定义：
\[
\mathcal E^g_{t,s}[\zeta]=Y_t,\quad
Y_t=E_t[\zeta+\int_t^s g(r,X_r,Y_r,Z_r,a_r)\,dr].
\]
最后一式是含未知 Y,Z 的隐式关系，不是把某条普通 reward 表直接作平均。forward 本稿不依赖未知 Y,Z；任意 fully coupled FBSDE 的存在唯一性不在此条件包内。[M1 §§2–3]

本稿要求适应性、所需可积性与可预测表示。标量全局 Lipschitz g 的分支与 quadratic entropic 分支分开；扩大的滤过若含额外创新须补对应鞅项，不能把未解释残差塞入 Z。Z 是效用对创新的敏感系数，不是 encoder embedding、普通 uncertainty 数，也不是参数梯度。[M1 §§2,4,6;S7 §§3,5]

### 1.2 状态与信息不能只靠摘要替代

规范的 P、O、COST、R、A、M、U、Z、Sigma/B 有具体类型/量纲界：偏好≤64维Q32，观测≤256维Q24，资源与风险各≤32维，效用≤8维，噪声驱动≤32维；duration 为1ms–3600s的整数微秒，数值核的时间单位另绑定。该表是规格，不能据此认定全字段已进真实模型。[S7 §2]

对 HJB，X 必须是控制器真正的充分信息态，策略类须可拼接并满足 selector/comparison 条件。预算、clock/age、已付费用、必要 committed/pending 前缀、可用输入和请求输出、decoder/context 与持久参数等，只要改变转移或选择，就必须进入实际状态或受证明的条件核；保一个 digest 并不提供这些数值给策略。[M1 §§2,7;S7 §3]

Neuron 的 HcsnClockCheckpointV1/HcsnIntervalPlanV1 已具体绑定 clock epoch、generation、writer epoch、model、前一状态摘要、sequence 和微秒区间。plan_hcsn_interval_v1 / plan_hcsn_batch_v1 真正拒绝非递增、过大 gap、错网格、超 substep 等；commit_hcsn_* 仍是验证后的纯 metadata 产生器。它自己不积分神经状态、不生成实际费用、不持久化张量，也不是 g aggregator。[S6]
现有 Cell/RouteA/journal 受控入口的存在不被否定；本轮没有重新读取其全链，也没有把上述纯核接口提升为新 owner 权限。

### 1.3 成本是什么

通用模型允许真实费用进入 net driver、累计资源状态或已声明的 terminal/event 算子，但同一工作只能记一次。训练、推理、评估、迁移和共享物理计算不得在多层各收费一次；缺失费用不是零。reserve 是可行性资源，不自动成为第二笔费用。[S7 §§3,5,8;M1 §§2,7]
若 g_y 非零或聚合非 cash-additive，“完成 continuation 减 fee”并非通用公式；须把费用的时间、单位、路径位置与完成 law 固定。STOP 若仍需生成/解码/写出，边界须来自真实完成过程，不是未生成输出的 proxy 值。仅每步费用>0也不自动排除无限事件，有限预算推出有限次数还需一致正下界或其他终止条件。[M1 §7]
因此仓内没有一个可从所有类型名自动推定的统一 COST 标量；必须逐 profile 区分声明的模型费用与实际 OS/owner 成本观察。

## 2. 当前生产核确实算了什么

| 实际接口 | 状态/数据 | 真正递推与费用 | 未实现的通用语义 |
|---|---|---|---|
| evaluate_recursive_utility | RecursiveUtilityPath：五个上下文digest、terminal、上下界、1..512个有序UtilityEvent；每事件instant和discount | U[n]=terminal；U[k]=clip(instant[k]+Q32_ties_even(discount[k]·U[k+1]))；discount∈[0,1]；记录全部U和projection_count | 没有条件分布/噪声/Z/任意g、实际成本类型或owner写入；instant已由上游正规化，费用如何净入须外部profile |
| evaluate_sngr_graph_shadow | Terminal、Decision、Chance DAG；根ID、共享节点ID、全局legal_actions | terminal=u；chance=Σp_i V_i；decision=max_a(task_reward−compute_cost+V_next)，同分取字典序最小action | 是完全信息加性有限DAG；没有η、g_y/g_z、公共history等价类、费用unknown、时钟/剩余资源数值状态 |
| suggest_ndu_shadow_v1 | digest绑定request，depth、remaining_budget_micros、value/risk/uncertainty；政策阈值和固定gain/decay | 最多一步deepen：扣声明step_cost、加声明value_gain、减risk/uncertainty；仍unsafe则abstain并保原数值；资源上限10,000,000μs、depth≤64 | 无learned critic、无期待值/风险算子、gain/decay不是实际运行后观测；建议不执行 |
| solve_sngr_affine_shadow | 有限duration、标量X、仿射terminal aX+b、tolerance | 零噪声 dX=Udt,dU=0；反推(a,b)/(1−aΔ)再前推，拒奇异/跨域 | 是特定fully-coupled特征线及多段边界匹配，不含一般g/随机innovation或训练 |
| evaluate_candidates_with_policy的类型契约 | UtilityContribution及EvaluationPolicyV1，utility/risk/resource/uncertainty逐轴规则 | Sum/Maximum/Minimum/RequireEqual、硬约束、Pareto/已注册scalarization | 跨organ的横向聚合不是时间递归R_J；有标量输出也不意味着CE或一般BSDE |

前四项都生成 authority-free/deny-all 的纯结果；digest 绑定输入字节，不认证其外部真实性。[S1–S5,S8]
Sngr graph 的共享节点 memoization 按输入 ID；“ID相同可只算一次”不是证明不同公共history具有相同未来 law。若 latent state 被赋不同 ID，允许不同决策的这个 API 可成为更有信息的放松，不能称其策略可由实际压缩 NN 实现。[S2,M1 §2]
graph 的概率和采用1e−10容差、原f64顺序累加；没有interval误差包。它不等于有限有理CE原子求值，也不提供 general-g 数值误差界。[S2]
已读模块明确写有“shadow”“not learned”“not nonlinear”等边界；本报告不把这些诚实限定改写成已完成产品能力，也不从缺少某个调用搜索命中推出全仓不存在。

## 3. 本轮有限 entropic CE specialization

以下是冻结 three-root worker c6eb/model51e8/treea7a/codec1e6/e51 的原语义，不替换后来双mask exporter 的独立科学身份。[F1–F5]

H=2，4模态+STOP动作；每公共节点合法行动计数和为16，合法项至少1，非法项0。每次refine的两chance innovation各1/2；canonical树仍保73叶。单context计数和1024，8个固定context混合计数和8192。实际CE原子只省去count=0，正概率failure保留。root混合是先合并原子后取CE，不是平均8个context的CE。[F1 build_tree/strict_batch]

每叶先从真实codec输出得到四个q_m∈[0,1]，再算
\[
Q=\frac18\sum_{m=1}^4 q_m+\frac12\min_m q_m,\quad
c(d)=\frac{8+5d+1+\mathbf1_{\{d<2\}}}{64},\quad d=0,1,2.
\]
所以声明费用为10/64、15/64、19/64。结构完成时R=Q−c(d)；未完成时net R固定为−1，不能另把该值称作真实失败成本的测量。R以ties-even变为Q32原子，再在η=1、continuation=0的冻结core中严格包围
\[
CE=-\log\sum_i p_i e^{-R_i}.
\]
R的Q32误差每原子≤2^-33；候选新CE下界−旧CE上界必须>2^-32，才给严格未量化改善下界。该比较限同一有限经验输入和固定目标。[F1 §§strict_batch/improvement;F2 §§joint_quality/fee/q32;F4]

独立完成/质量门还使用固定μ：8×73 canonical paths均匀，不跟policy counts变化。这不是部署law p，也不是全部合法集合必等于73正质量路径的证明。canonical探针与policy叶必须逐支持区分；换初值/生成器/mask后不能沿用旧support的零质量推论。[F1 content_summary;F3]
真实OS耗时、CPU、RSS、I/O/failed attempts另有原回执；上述1/64计费常数没有因此变成实测微秒/焦耳或总体消费模型。有限经验CE门通过也不意味着完整系统资源效益正向。[F2,F3,M1]

## 4. 哪些相同，哪些不能互推

### 4.1 严格可相容的子类

固定某一合法策略π及其同一law/filtration，η>0不变、所需指数可积/鞅验证成立；若
\[
g^\pi(t,y,z)=r_t^\pi-\frac\eta2|z|^2
\]
且给定π后r为已定义适应现金流而不依赖未知Y,Z，则
\[
Y_t^\pi=-\eta^{-1}\log E_t^\pi
 \exp\{-\eta(\xi^\pi+\int_t^T r_s^\pi ds)\}.
\]
r可通过已固定π依赖状态/动作；这不赋予任意控制下同一未说明law。令指数条件期望为M，Ito对−logM/η给dY=−r dt+(η/2)|Z|²dt+ZdW，符号与dY=−gdt+ZdW相合。有限树在同一条件law、费用和固定η下可作精确条件CE回代，并由tower性质合成根CE。[M1;此段为符号推导，未运行数值]
加性DAG只在风险中性/线性期望profile（或另证η→0极限）可与上述相容；已有graph没有实现该极限证明或η参数。确定零噪声、discount=1且无projection/舍入误差的路径递推可退化为净现金流加总；一般discount与clip不能自动同义。

### 4.2 必须保留的差别

| 不可互推项 | 精确原因 |
|---|---|
| 固定终值CE ⇒ 任意g求值 | g可依赖Y、Z、状态、时间和控制；这决定不同的条件算子，不由一个终值分布确定 |
| 一般g ⇒ cash-additive fee subtraction | 例如g=−ρY、确定终值x给Y0=e^(-ρT)x；给终值加c只增e^(-ρT)c，而固定η CE增c |
| 有限exact CE ⇒ 连续BSDE/HJB已解 | 还缺匹配的forward/joint innovation、solver、一致性、时间/统计/数值误差、STOP/reset边界 |
| scalar比较 ⇒ vector/Pareto比较 | 标量正权comparison与多维偏序不是同一定理；跨轴scalarization需独立完整profile |
| raw-history oracle最优 ⇒ NN最优/可达 | 原NN反馈只读15均值+valid并共享参数；完整原字history可更有信息，逐节点自由policy也更宽 |
| conditional Z regression ⇒ 神经参数梯度 | ZΣ=B是创新坐标回归；encoder/decoder/forward共享参数导数仍需全链及边界项 |
| 全部positive-mass叶正确 ⇒ 自然任务泛化 | 仍为固定8context、固定generator/decoder/目标/预算；改law、support或评价器需新命题 |
| runtime/clock metadata ⇒ 数学充分状态 | metadata确保身份和时间顺序，不证明压缩特征保留未来law或一般g所需信息 |
| 源代码中的HIA整数核 ⇒ 通用非线性聚合 | 本轮未核新HIA实现；不得把已有有界整数/有限profile验收提升成任意exp/log、FBSDE或模型执行 |

尤其，改写有限CE函数的标题或多加一个driver digest，不会产生g_y/g_z项、联合noise、真实费用、隐状态条件核或可实施控制器。[M1 §§6–10,S7]

## 5. 已确认的新实现问题与可实施修复

### 5.1 立即可做的小修：graph的独立菜单没有计数上限

SngrGraphShadowV1.legal_actions是独立BTreeSet<String>。validate_shape先限制nodes≤256，再逐个校验legal_actions；随后evaluate_sngr_graph_shadow又把全部legal_actions写入证据bytes。其数量没有被nodes≤256、edges≤1024或branch≤128约束，因为菜单允许包含未被任何edge引用的名称。[S2 16–21,44–48,103–115,317–325]
所以该函数的遍历与摘要分配还依赖一个未封上界的输入维度；不能从图拓扑界单独得出完全有界工作量。这是静态资源合同缺口，不是本轮运行失败或已演示攻击。

随包提供一份未应用纯文本候选：新增MAX_SNG_GRAPH_LEGAL_ACTIONS=MAX_SNG_GRAPH_EDGES，在validate_shape首个GraphSize门检查len≤1024，位置先于菜单全遍历/摘要。2处唯一替换，净+4行，统一diff +5/−1；score/概率容差/tie/遍历和digest格式/authority不改。旧菜单超过1024（包括多余未引用名）将拒绝，是明示准入收紧；caller构造BTreeSet本身的成本仍不由本函数回溯消除。[P1]
未读本轮graph测试292行，避免超775新源码范围；因此没有把测试写成已完成或gate-ready。后续只需先全文核该测试模块，加入1024边界值/旧receipt不变、1025拒绝及原chance/tie回归，走正常whole codex-hepta-ndu门；不能借旧CI通过这份新源。无需新public error variant、依赖、owner或HIA接口。

### 5.2 真正缩小目标差距的下一代码阶段

最有价值的数值接线是新版本的条件aggregator入口，而不是改变现有shadow语义：
1. 在现有NDU owner收到实际Prepared/attempt/readback后构造私有输入，绑定objective/profile、完整公共history与合法菜单、真实epoch/remaining budget、terminal/STOP/失败、已知或unknown费用；不由caller任意digest替代可信来源。
2. 先只允许明确的AdditiveExpected与FixedEtaEntropic两种operator，逐分支接受同joint law与已知数值域；一般driver保持Unsupported，不能默认落到CE。沿已有InformationCostKnowledgeV1与成本journal保unknown，不造一套第二账。
3. 若以后增加一般g，需实际传入(g,Y,Z,dt,conditional law)所需对象，并绑定monotone scheme/误差；先做一个有g_y或g_z的可解析小profile验证真正语义变化，再接训练。不能把任意函数指针配一份假“通用”receipt当完成。
4. 保持旧additive与Q32路径API；新比较只有得到同目标、同history、同单位/时刻的有效界后才交现有Group/owner门。unknown和无覆盖继续Hold，不回写已提交Cell。

此四项是具体下一实现合同，当前没有新增该caller或新数值profile；本轮只证明现有字段不足以直接承载它。单一近期修复建议仍先封5.1可验证的菜单边界，再在独立增量实现5.2。[S2,S7,M1;既有Group/RouteA范围按旧账继承]

## 6. 覆盖与交付索引

- 新全文：S1 404 + S2 371 = 775；各一份原件hash、两ref固定tree身份、旧账lexical去重记录。
- 复用全文：S3/S4/S5/S6/S8及规范S7/S9；数学M1/M2；旧science F1–F5只按本报告实际所引函数与既有完整审阅接续。
- 未做：两个新模块的tests、所有仓外调用、其余实验子目录的源码、全部论文、全仓每行语义、本轮性能/资源实测。
- 正常Git目录树只用于固定身份与选范围；不是新增语义覆盖。纯文本检查不证明Rust编译或求解正确性。
- READ_LEDGER.json逐项记录新增/复用/片段/metadata，OPERATOR_MATRIX.json列operator关系，STATIC_TEXT_CHECKS.json记录实际数据检查；P1是未应用candidate。
- 本轮发现没有改变既有科学source、normal CI、原失败、branch/ref或用户状态。

## 原件针

| 标签 | 路径/逻辑源 | Git blob |
|---|---|---|
| S1 | codex-rs/hepta-ndu/src/shadow_system2.rs | 745b6943c1b649d05848df60306d61fcf1aff540 |
| S2 | codex-rs/hepta-ndu/src/sngr_graph_shadow.rs | b6d10c1645f6d66546bfe89e3530a5bdb4132471 |
| S3 | codex-rs/hepta-ndu/src/recursive.rs | e471d92e69c160f9f5c82727e1ce6b7a1be0ed2d |
| S4 | codex-rs/hepta-ndu/src/sngr_affine_shadow.rs | 10100ae1139fa19d983398f7e0354be80de91335 |
| S5 | codex-rs/hepta-ndu/src/model.rs | aa09d1b00bd62f484f95a464f1523edb009fa9a2 |
| S6 | codex-rs/hepta-neuron/src/continuous_time.rs | 03b25e51dc4025824b7ad95ad2c66148bda1eb44 |
| S7 | docs/learning/NDU_FBSDE_SPEC.md | d7ecc62df03eb1cf9456787b5cc7d916c414b258 |
| S8 | codex-rs/hepta-ndu/src/lib.rs | d92e9dceb3aa0d92880aedec4530bdbd8f6a0009 |
| S9 | codex-rs/hepta-ndu/RECURSIVE_UTILITY.md | 7d706fac79df55512ce6af6af6012c05e6d99a3b |
| M1 | continuation_20261217/GENERAL_RECURSIVE_NDU_FORWARD_HJB_VARIATION_ZH.md | 36379dc312b6d3b3e73d632354f23522c8493995 |
| M2 | general_recursive_ndu_variation/INDEPENDENT_REVIEW_ZH.md；ROOT交付 | b87c3acd18b3aa6c7c341aa07428fe72fc5fff42；92b2359a199ecc3ac625d25a9134d065525b7b17 |
| F1 | frozen neural_media_tree.py | a7a224d1490d709f61f760cd1213bbcb05403793 |
| F2 | frozen neural_media_codecs.py | 1e6ede5207f0a41ab642e5d551460e025e1b5f97 |
| F3 | frozen neural_media_worker.py | c6eb7f94f5284e50afbe6b667897b784248da82c |
| F4 | frozen empirical_entropic_interval.py | e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40 |
| F5 | frozen neural_media_model.py | 51e8c4b80df465cacc44ff2edecbdcd6e32762f7 |
| R0 | 固定commit/tree正常Git响应 | NORMAL_GIT_OBSERVATIONS.json |
| R1 | 21账具名阅读catalogue | 15e1086d926cf0dd3dff239d85c64ea5f09ea69f |
| R2 | main430f源码阅读账 | 21515e30739bf39cbcc2142b0db9c3cb80c36c47 |
| R3 | 宽计划/实现阅读账 | 26215d059f0f274d110b9c58f922dbe9cc3c84bb |
| R4 | 后续product-chain阅读账 | d69c844c1afa7299096798bd09a46b289d806ece |
| P1 | 未应用sngr_graph_shadow.rs边界候选 | 8ce4645bcec18e2477d9ebba5a8018023bc47d44 |

所有链接均可由固定ref/path和上述blob在授权仓库普通Git读取核对；本报告不是外部发表、HIA执行或全仓无缺陷声明。
