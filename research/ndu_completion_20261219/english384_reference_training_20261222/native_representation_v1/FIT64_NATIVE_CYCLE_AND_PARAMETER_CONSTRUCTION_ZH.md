# FIT64 原 native 类：跨侧有向环、四禁选分支覆盖与同成本参数证书

## 0. 状态与范围

本文是源代码语义和有限图上的可复用推导，未执行新的 oracle、fit、模型调用或 rollout。固定原 common-clock 图、同一 64-world law、800 个 Q24 输入、4 个 slot、原 C、原三次 RNE、共同 clip 与 tie→3。只改 CRITIC 参数时，原任务头、P-table、动作费用和服务语义沿用已验 profile。实际四点负证据已由 Root 发布到 normal ref f6e8d38781d1ec2f810749827ded89f4dd0aee17 的 native_representation_v1/；本文不重新声称读取了其实际输入文件。

当前已接受有限表最优 witness 的四个初始公开 key 是 [223,222,233,232]，目标 [1,2,2,1]。Root 与 runtime 已完整核出左 packet 等价类 {0,1}/{2,3}、右 packet 等价类 {0,2}/{1,3}、相同 32 controls 与全部合法的 4 slots；每 key 质量 2/64，前面只有共同 prefix 和强制 paid router，没有此前策略 choice。四个 packet 组合产生 native 不可能证书，因此原目标的 200-step fit 已停止，未执行 H。它不排除另一个同值表，也不排除原 native 类中有正增益策略。

## 1. 原 native 的准确加性结构

Q=2^24，整数 clip 阈值 C0=Q/16。对动作 a，原算序可写成：

m_a(l,r,c)=H^L_a(l)+H^R_a(r)+U_a(c)，
s_a=2^14 clip_{[-C0,C0]}(m_a)。

H^L、H^R 已各自包含原 head 的全部单侧运算与 RNE；U 包含 controls 与 bias 的一次整体 RNE。它们都取整数值。证明不把单侧 head 误当成无舍入的线性函数，只使用“同一左 packet 必给同一个左项、右侧同理、同 controls 必给同一个 U”。

对 native 返回的非 3 动作 t，每个其他合法 b 都必须满足 s_t>s_b，因为最高分并列返回 3。共同单调 clip 与正比例缩放于是给出必要条件 m_t−m_b≥1。进一步，对整数 m，严格 clip 排序的充要条件是：

m_t−m_b≥1，m_t≥−C0+1，m_b≤C0−1。

这些条件逐对适用。目标 3 是“3 唯一最大”或“存在任何最高分并列”的析取，后者的并列集合可以不含 3。因此不能把目标 3 一律改写成 m_3 严格压过其他列，也不能从目标 3 推出某个固定动作对的反向严格排序。

## 2. 任意长度的二部有向环

先固定两个非 3 动作 a,b∈{0,1,2}，以及完全相同的一组 controls 和 physical legal mask。只保留目标为 a 或 b、且两动作均合法的 required rows。每个不同左 packet 是左顶点，每个不同右 packet 是右顶点；它们是实际公开 packet 的精确整数向量等价类，不是 episode、gid 或审计编号。

设 A(l)=H^L_a(l)−H^L_b(l)，B(r)=H^R_a(r)−H^R_b(r)，C=U_a(c)−U_b(c)，并定义势：

Φ(L_l)=A(l)+C，Φ(R_r)=−B(r)。

若 row 的目标为 a，画 R_r→L_l；若目标为 b，画 L_l→R_r。每条边 u→v 都要求 Φ(v)−Φ(u)≥1。沿任一有向闭环求和，左边望远镜消为 0，右边至少是正的环长，矛盾。因此任何这样的有向环都是原 native 类的不可实现证书。它不依赖 C 的大小、训练算法、连续拟合是否收敛或原参数初值；单侧 RNE 已被完整吸收入 H。

原 2×2 checkerboard 是长度 4 的特例。长度 6 的例子无需任何完整 2×2 矩形：目标 a 放在 (L1,R1)、(L2,R2)、(L3,R3)，目标 b 放在 (L2,R1)、(L3,R2)、(L1,R3)。对应环 L1→R3→L3→R2→L2→R1→L1 已产生矛盾。仅扫描四角矩形会漏掉这一类。

若此二部图无有向环，任意实数的单侧查表势函数松弛确实可行：按拓扑顺序取最长路整数层级，每条边提升至少 1，再令 A(l)=Φ(L_l)、B(r)=−Φ(R_r)、C=0。有限点集上可统一缩放与平移，使两列的实数分数严格落入 clip 区间；其他列可放得更低。但这只是“任意单侧查表函数”的二分类松弛充分性。实际 H 必须由同一套原 384 维共享参数和规定 RNE 产生，所有 controls 的 U 也共享参数，且仍受原 C 与输出格式约束。因此无环不等于原 native 可实现；不能把拓扑势表直接写成新增 lookup head 而继续宣称原模型/成本。

对不同 controls，不能直接合并成同一无权二部图：C 会改变。安全的首版检测器按完整 controls 和 legal mask 分组。跨组也可给更强的平衡证书：把每条严格比较写成 σ_e[A(l_e)+B(r_e)+C(c_e)]≥1，其中 σ_e 为 +1 或 −1。若存在非负整数权重 n_e，不全为 0，使每个左 packet、右 packet和 control 类的带符号系数全部为 0，则加权求和仍得 0≥Σn_e>0。该整数消去证书允许多段环组合，但不能省略 control 项的精确抵消。

## 3. 多动作耦合与更强的必要条件

对每个非 3 目标 t 和每个其他合法 b，建立独立未知整数 H^L_a(l)、H^R_a(r)、U_a(c) 后的线性严格间隔条件 m_t−m_b≥1，并可加入上述 clip headroom 条件。这给出原 native 的松弛：同一个 packet/action 变量在全部 rows 中共享，但暂允许它任意取值。一个可核的不可行证书是比较约束的非负有理（或清分母后的整数）组合，所有共享变量系数消为 0，而右端严格为正。

逐动作对无环仅检验了其中一部分约束，不保证所有动作对的差值可以同时来自同一组四列 H，也不保证实际 384/384/32 参数可实现。目标 3 的精确 tie 析取仍须保留；把它预先固定为 unique-max 3 可以产生一个保守的充分构造问题，失败不得升级为 native 不可能。

检测器应输出有限的 rows/方向/packet 等号证书，验证者只需读被引用的公开输入、核同 controls/mask、核每条边方向和闭合，再把整数 gap 求和。证书搜索本身无须调用 flow、teacher 或模型。没有找到这种证书时应报告 no_pair_cycle_found，不能报告 feasible。

## 4. 四个“禁止原目标”分支确实覆盖原 native 类

令 T 为已准入 queried program 下的完整确定性公开 key 表类，风险预算为整数质量 (10,11)，价值均从同一个 I0、同一个双 prefix 与同一个 law 计算。N⊆T 表示由原 native 参数产生的策略。记四个必达 key 为 k_i，原不可实现目标为 t=(1,2,2,1)，定义

T_i={π∈T : π(k_i)≠t_i}。

各分支保留该 key 的所有其他原合法动作，包括 0 与 3。原 native 不可能同时实现四个 t_i，故 N⊆∪_{i=1}^4 T_i。施加同一个双风险可行条件仍保持这个包含关系。因此：

sup_{π∈N, risk≤B} V(π) ≤ max_i sup_{π∈T_i, risk≤B} V(π) ≤ max_i U_i。

这里 U_i 必须是该分支有效的最优价值上界。分支可以重叠；最大值运算是集合并的上界，不是把四次输出相加、平均，或免费按 I0 动态选分支。各分支的 lower 只证明有一个有限表可行，未得到原参数证书前不构成 native lower。证明也不把约束最优表的 lower 自动当作“最佳原 native 策略”。

这比固定四个单角 1↔2 反转强：固定反转漏掉角上选择 0/3 的 native；禁止原目标保留所有这些选项，形成真实 OR 覆盖。仍不允许偷偷扩大起点：这里的程序先完成原共同 prefix 与 paid router。免费 cheap fixed_LR_emit 是另一个程序，不是 queried 初始 slot 0；后者是 charged_compiled_LR。若另行允许采样前固定选择 cheap，整体上界再取 max(cheap_upper, max_i U_i)，那是外层完整程序选择的另一个已明确类。

三个实现边界必须保持：
1. 禁选是 oracle 的策略类限制，只删相应 choice 的可选 actions；原 800 输入、physical legal4、canonical public key、状态/费用/服务不得改。改变 mask 会改变模型输入，覆盖证明就不再针对原 native 类。
2. 同一 canonical key 的全部 occurrence 必须遵守同一禁选。不要仅按审计 gid 不一致地剪动作，再把改变后的信息结构称作同一模型。无此前 choice 且每四角质量 2/64 的事实保证它们对所有 queried 策略必达，也使这个证书直接约束实际路径。
3. 仅限当前有限 law 的确定性表类。不能把允许随机化且只约束混合风险的类也纳入此结论；随机化可能混合单独超预算的策略，所需优化类不同。

原 oracle188ea6… 的确切行为已从缓存逐字核过：_admit 337–374 仅从 synthetic root 沿保留 actions/forced edges 访问原 map；未访问的 raw nodes 可保留。397–418 只查已准入 choice 的 choice_keys，额外旧 key 项可保留。_seed 598–600 则拒绝 seed_by_gid 中任何不在新准入图的 gid，故复用旧完整 seed 时必须按新结构可达 choice 过滤。这里结构可达包含全部保留的反事实动作，不能只保留 seed 实际路径。

seed_by_gid=None 仍会选每个 shared key 的 sorted allowed 首项，并尝试评价一张完整表；它不表示跳过 seed。若该表在初始 key 选 0，原 charged-LR path 无后续 choice，正是已有可行起点。原全 0 初始选择保留在四个禁 1/2 分支中。严禁把 cheap 的 value 当成这个 paid seed 的 value。

分支结果的组合规则如下：
- optimal_value_exact / optimal_value_enclosed：取 constrained_value_enclosure 的上端。
- 已证明 infeasible_complete_policy_class 或 infeasible_for_requested_budgets：该分支在集合并中为空，可按 −∞ 处理，不能给它伪造一个可行 lower。
- work_limit 且已经 admission：原核返回注册 [-4,0] 盒给的合法 0 上界；如尚无 incumbent，其 lower 为 null，feasibility 为 unknown。上界仍可用于覆盖，不得称该分支 infeasible。
- work_limit 发生在 admission 完成前：原核不作价值上界断言，enclosure 为 null。不能静默跳过此分支或把 null 改成“本次已证明 0”。若外层另有已验证的原类 0 上界，可以明确记录那一独立来源。
- 外层材料化/观察/解析失败不是科学 infeasibility；不得当成空分支。

若四个 U_i 的最大值小于已验证 cheap 的 lower，可证明当前原 native queried 类无法击败 cheap；如果上界仍高于 cheap，就仍未决定。若某张返回表另通过原 native 参数/精确路径验证，才可用其 lower 减 cheap_upper 证明可执行正增益。四个受限表上界也可能与原有限表最优值重叠，因此原四点负证据本身不排除另一个同值最优表。

## 5. 保留原结构与原费用的共享参数充分证书

### 5.1 最小可执行 witness

对一张新的预算可行表 π，先沿它自己的全部 64 worlds 得到正质量可达 choice 闭包 Rπ，抽取原 query_input_q24、原 legal4、目标 slot 与 canonical key。只需在 Rπ 严格复现；未访问的 counterfactual 桶不应增加不必要约束。新表的 Rπ 不必仍为旧表的 88 choices，也不必仍只有原两种阶段。

一套可核参数证书包含同一组共享的 800×4 权重与 4 biases、原量化器生成的 8 个 CRITIC head exports、全部 Rπ 上原 reader/selector 的实际输出，以及原 C 的精确或充分向外验证。不能按 key 直接存一份新分数表冒充原共享参数。核所有 required aliases 同输入必同选择；mask 仍是原输入的一部分，不允许另外用审计编号打破冲突。

如果每个 Rπ 的 selected slot 与 π 相同，则既有 same-slot 源码证明给出同操作状态、路径、held-P 服务段、任务 assessment、费用和 NDU/risk。原 score 日志可以不同；当前 P-table 固定、old_P_estimator_steps=0、TASK_HEAD 未改、仍为同一个离线 cached-table profile。这就保持了原费用，无需假设新增 interaction 运算免费。若一个 slot 不匹配，不能继承该表的整体风险或增益。

原初始全 0 的 charged-LR path 给出明确非空的 native 起点：所有权重为 0，列 0 bias=1/64，其他 bias=0。它严格在原 C 内，原 RNE/clip 产生唯一最大 0；四初始 legal slots 全开，随后原 charged_compiled_LR 没有新的 choice。它继承已保存 charged-LR 的风险 (10,11)/64，但相对免费 cheap 的额外 query/clock 仍付费。这个起点证明 native 可行集非空，不声称正增益。

### 5.2 连续 margin 到原整数 reader 的充分路径

令 c=1/16，f_a(x)=W_a·(x/Q)+b_a。前件为所有原 800 个输入坐标满足 |x_j|≤Q。若使用原 Q24 参数量化和三个 RNE，则从实数 f 到整数 reader 的归一化 preclip 误差不超过 ε=402/Q：801 个参数的逐项半 tick 误差至多 801/(2Q)，三次求和结果 RNE 另至多 3/(2Q)。clip 是 1-Lipschitz。

取 η=805/Q。对每个 required row 的目标 t≠3、每个其他合法 b，要求以下线性条件：

f_t−f_b≥η，f_t≥−c+η，f_b≤c−η。

它们保证连续 clip 后 gap≥η，实际原整数 clip 后 gap 至少 1 tick，故 native 返回 t。目标 3 可先用同一组 unique-max 3 约束求一个保守充分 witness；也可以允许参数求解器未达到此充分条件后，仍由原 reader 的真实 tie→3 检验接纳成功。unique-max 3 条件失败不证明真实目标 3 不可实现。

共享 C 按每列分别是：左 384 块 L2≤ρ/8、右 384 块 L2≤ρ/8、32 controls 的 L1≤ρ/2、|bias|≤ρ/8，ρ=65535/65536。因此线性 margin 加原 C 是一个有限凸可行性问题。实际实现可求高精度连续点，也可用有界 projected margin loss；这是参数复现问题，降低此 loss 自身并不证明新的 NDU/risk 收益。不要把原 scalar teacher 的平方误差下降作为表实现的替代证书。

为给最终参数完全整数可核的 C 证书，可选择一个充分子类：把量化后整数 p 作为实际 F64 参数 p/Q（这些有界二进制有理数可以精确表示）。每列须满足：

Σ p_L^2≤2097120^2，Σ p_R^2≤2097120^2，
Σ |p_controls|≤8388480，|p_bias|≤2097120。

原量化器对 p/Q 应返回相同 p，仍由原导出/reader 实际核一次。连续求解时可为每个 384 块保留 10/Q 的 L2 余量，为 controls 保留 16/Q 的 L1 余量，为 bias 保留 1/(2Q) 的余量，保证逐系数 RNE 后仍在 C；最终整数不等式仍是直接证书。此内缩子类只是充分选择，不是所有合法 F64 导出的完整必要描述，失败不得称原 C 无解。

先做精确输入冲突与 cycle 证书检查，可避免在已知原类不可能的表上浪费 margin fit。若无此类反证，再尝试上述共享参数构造。旧原目标已经有 cycle，不应再为它执行完整 200-step fit。

### 5.3 条件性的两阶段双二分类构造

若某张替代表的实际 Rπ 仍满足 h=2x[781]/Q∈{0,1}，h=0 只选 1/2、h=1 只选 0/3，可使用原 feature 中已存在的阶段门，不增加输入或网络。令 G=1/64，q=G−4G x[781]/Q，构造：

f_1=q+g_R，f_2=q−g_R，f_0=−q+g_E，f_3=−q−g_E。

先把 g_R、g_E 量化为共享原参数，再用整数加减构造四列。gate 的 x[781] 整数系数为 −1048576，bias 为 262144；在两阶段 gate 值为 ±262144，是偶整数，故原 RNE 的奇对称与偶整数平移使 native 关系完全成立。若两路实际整数 preclip S_R、S_E 在全部 required rows 上均满足 |S|≤262144，则正确阶段两列的最大值≥262144，另一阶段最大值≤0，clip 不介入。

初始目标 1 要 S_R≥1，目标 2 要 S_R≤−1；后续目标 0 要 S_E≥1，目标 3 只需 S_E≤0，等于 0 时由原 tie→3 正确返回。两路参数采用每侧 head 平方和≤2097120^2、control L1≤7339904、|bias|≤1834976 即可为 gate 预留原 C 预算。全部最终四列仍直接核原 C 和原 reader。

这是一条实际可构造的充分路径，不是通用分解定理。禁止原目标的四分支允许初始 0/3，也可能产生不同后续状态；不满足上述前件时不能硬套双二分类。即使满足阶段前件，root 的双分类仍可能有长 cycle；必须先通过必要条件或求得真实参数 witness。原四点 XOR 已证明旧目标的 g_R 不存在。

## 6. 结果与停止条件

不同结论必须分开：
- 完全相同原 800+mask 输入要求不同 target：任何仅依此输入的确定性 reader 都无法复现。
- 经精确 packet/control 等号核过的 directed cycle 或平衡消去证书：原单侧加性 native 类不可能，放宽 C 或继续拟合不能修复。
- 连续 margin SOCP 的可靠不可行证书：仅排除该 margin、C 与选定 tie 分支的充分构造类；一般不排除 native 的舍入效应。只有结构性消去证书才给这里更强的原类反证。
- 连续/离散搜索 work cap、未找到参数、未知 solver status：unknown，不是 infeasible。
- 原 reader 在全部新 Rπ 上 exact selected-slot match 且参数/导出/C 接合通过：有限 profile 内可继承该表的 NDU/risk/cost；是否胜过 cheap 用实际有理区间下上端比较。
- 原充分误差证书已通过却出现 native mismatch：这是实现或输入/量化接合的矛盾，必须修正，不能忽略该 mismatch 后继续声称收益。

若原类最终无法给出需要的策略，增加跨侧交互会改变上述不变量。一个 checkerboard 的非零混合差可由 rank-one 乘积特征 u(L)v(R) 表示，但这只说明如何打破那一条代数障碍，不证明整个新目标可实现，也不证明新增运算免费。实际交互版本仍须独立核输入、量化、参数、deadline 和费用；不能直接套旧表实验的净增益。Root 已另给条件性 clock/cost 扰动预算，它不构成已执行交互 kernel 的证据。

## 7. 最小接口和复杂度

输入应绑定同一已接受图、law、原目标 table 的 immutable 身份，并给出完整 Rπ 闭包以及按 canonical(800Q24,legal4) 去重的 required rows。每行仅需 x_q24[800]、legal[4]、target、用于回溯证据的 row/key 审计编号；审计编号不进入势函数或参数。

先按完全相同的 32 controls 与 mask 分组，再对 (0,1)、(0,2)、(1,2) 建有向二部图。每个非 3 row 至多参加两个动作对，故 E≤2K；每图 DFS/Kahn 为 O(V+E)，并且所有图的总边数≤2K。精确 packet 等价类建表另外读取 O(800K) 个输入整数。K≤原 240 个公开桶；若先从最多 320 个 choice occurrences 提取，必须先完成全 Rπ 闭包和 aliases 一致性核验，不能只取样。

输出为 obstruction certificate 或 no_pair_cycle_found。证书含动作对、被引用 rows 的有序环及同 controls/mask 接合；验证只依赖所引用的原整数输入。它是必要条件筛选，0 flow、0新 teacher、0 rollout。没有新增资格或数据门槛；这是在既有缓存上可复用的数学检查接口。
