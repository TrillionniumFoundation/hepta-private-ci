# 同一父模型上多节点提案的合并算法与输入合同

状态：SOURCE_ONLY；只供下一次受限实现、独立审阅与准入使用。没有运行本合同的伪码、矩阵求解、模型、策略计算、控制或部署。公式依据本包 MULTI_NODE_PROTECTED_EDIT_COMPOSITION_V1R1_ZH.md；不复制既有 owner/held 的实际代码，也不改变其接口或权限。

## 1. 输出所能表示的事实

实现应分开给出以下结果，不用一个 passed 布尔混合它们：

- context_binding：全部输入是否确实属于相同完整上下文与 generation。
- mathematical_feasibility：给定 α 的理想模型约束是否已建立；不成立和因界/资源不足未建立分开。
- stored_candidate：最终真实存储对象是否完整生成、绑定与可恢复。
- execution_validation：完整保护、目标、停止、原生误差及后身份的实际结果；未执行为 NOT_RUN。
- task_utility_validation：共同分布/费用/风险口径的结果；局部结果、充分下界、完整最终 J 分列。
- owner_commit：只有权威 owner 的真实整 bundle 提交结果可填写；本包一律 NOT_REQUESTED。
- whole_cost：按明确进程/网络/存储范围的实际费用，未知为 null，不用理论操作数冒充 CPU 观测。

数学成立只产生 ELIGIBLE_FOR_OWNER_REVIEW 或一个更早阶段的可审候选。不能据此写 adopted、deployed、production CAS passed 或 historical parameters recovered。

## 2. 共同上下文 Γ

所有必须字段使用完整原始字节身份或可无歧义重建的规范值。下一实现的 canonical JSON 应拒绝重复键、额外字段、非有限浮点、过深结构与超长输入；整数要求 type(x) is int，拒绝 bool；大整数采用有界规范字符串，不能通过双精度 JSON number 舍入。具体 parser 不在本包运行。

| 字段组 | 必须绑定的内容 |
|---|---|
| base | 完整权重、buffers、结构、generation、预期 owner tuple、scope ID |
| coordinates | 真实层/行/坐标映射、维数、共享/绑权关系、允许修改对象、factor 与 effective weight 的关系 |
| model semantics | body/hidden 条件、输入编码、状态/停止/路由规则、完整输出顺序 |
| protection | 全部所需输入与输出域、容差/字节要求、来源/覆盖规则；局部节点保护集合的并集 |
| targets | target 定义、完整合法竞争集合、margin/tie 规则、非编辑竞争输出 |
| metric and capacity | 参数范数、M、半径、rank/稀疏/路由容量、可用系数集合 C |
| numerical | 理想类型、实际存储、舍入、合并顺序、原生运行时/设备/图与误差门 |
| task | 根分布与权重、完整转移/停止/费用/风险定义、任务 N、最终目标单位 |
| ownership | 成员 roster、身份去重、顺序、世代持有、CAS 范围、恢复与终态证据要求 |
| limits | 每个维数/输入/输出/工作/位长/时间上限及失效处理；不得依赖隐含无限资源 |

跨文件身份一致不自动说明数据真实或权威。身份门只证明本次读取的对象就是冻结的对象；执行与权限还需要各自独立事实。

对于有限输入保护，完整域应可枚举并核清没有漏项；对于无限域，须输入可审的统一分析界和适用域，不能用有限样本通过冒充全域成立。

## 3. 每个提案必须交付什么

提案 i 应含：

1. 稳定 proposal ID 与 Γ 的精确身份；相同 ID 的不同内容必须拒绝。
2. 实际增量 v_i 或绝对权重 W_i，并声明二者哪一种。绝对权重须明确与共同 parent 的差；不能把多个 parent 相加。
3. 若采用低秩表示，完整 effective delta 的定义、factor 规范与容量。分别相加因子不是默认的合并运算。
4. 本节点已验证的保护域/目标域及其全部响应；哪些共同要求尚未覆盖必须显式列出。
5. 局部记录的真实状态：source-only、已执行、失败、UNKNOWN、旧 generation、原生/理想/存储类型。失败不能在合并时改成成功。
6. 数学路径所需的范围事实：共同域、统一 Lipschitz/方向界、误差预算，或完整线性算子响应。
7. 来源与所有原始输出身份。没有取得的完整向量不允许由摘要或布尔量补造。

本合同允许协调方重新核查提案，但不允许因为某节点有“局部通过”就省略共同域、交叉目标或共同风险门。

## 4. 三条可选择的数学路径

### 4.1 精确固定特征 / 仿射路径

输入 A、B、M_target、V、完整 α，以及共同结构/域/预算条件。目标等式 r 已扣除父输出；给定绝对 margin 阈值 b_abs 和父 margin 向量 m(θ)，明确先形成 b_res=b_abs−m(θ)。核：

A V α=0 或声明的容差；
B V α=r；
M_target V α≥b_res；
α∈C；
θ+Vα∈D；
α^T C_metric α≤ρ²；
真实 rank/结构/容量符合所声明实现。

这里 M_target 是目标不等式算子，C_metric 是预算 Gram，避免与度量 M 混名。

若直接输入各列 A v_i / B v_i，应同时提供它们与真实 A、B、v_i 的可信推导或独立验证范围；仅有未经核对的列摘要不能作为实际可行性结果。若 A 很大而只能分片核查，分片必须覆盖全部必要行且没有重复加权，缺片即未建立。

精确有理数实现应给 numerator/denominator 位长、乘法/归约/比较上限；浮点实现则要给残差误差界。一个数值上“接近零”的残差不自动变为精确 iff 的等式证明。

选择 α 的求解器可另受限运行；本合同只规定给定 α 的验收。低秩或离散容量约束可能使可行性非凸，不宣称一般多项式时间或一次反解必得解。

### 4.2 局部端点与共同非线性界路径

输入 θ、全部 v_i、α_i∈[0,1]、各端点完整响应/误差、单射线 L_i、混合区域 L 或 β_ij、实际范数及有效域。

必须证明：
- 完整单射线 θ+t v_i 留在对应域；
- 所有 θ+Σ t_i α_i v_i 留在同一混合域；
- 每个常数覆盖真实需要的导数比较点；
- 响应是在相同映射/输入/parent 下取得。

按正文 (3.3)、(4.1) 构成保护上界与目标下界。α 带符号或超出 [0,1] 时，这条弦公式路径直接拒绝；可在另一个明确版本中输入已经有效的外插线段界，不能继续使用 α(1−α)。

需要的 pair 项至多 n(n−1)/2。若只取得部分 β_ij，可对剩余项使用同一共同域上已有效的统一 L；没有有效界的项不能置零。父点 Hessian 为零、参数坐标不相交、局部 endpoint 精确保护都不是缺项置零的理由。

### 4.3 联合父点 Taylor / 联合回缩路径

可改用完整联合 s 的 DG(θ)s 和 L||s||²/2，但须核联合线段。若请求精确 nonlinear protection，可使用另行审阅的联合回缩程序及其满秩、右逆、曲率、球半径、内迭代残差条件。

该回缩只在一个联合候选上实施。各节点已做回缩不产生“合并后仍在流形”的保证。有限精度回缩的实际保护仍须另验收；本包不实现或调用该回缩。

## 5. 共同风险效用输入

若选择正文的 pooled-CVaR 家族，必须输入 q、λ、c、收益 X 与调用 N 的合同，而不能只给“NDU”字符串。

有两种明确用途：

### 5.1 完整联合分布

输入共同 parent 与候选的完整有限分布或可审的完整生成规则、相同根权、风险定义、费用与停止范围。分片保留其绝对概率质量；不把各片重归一后随意平均，根权只计一次。两边各自优化 η 后比较真实 J；canonical η 的端点规则属于额外逐值接口要求。

原始 PMF、确切效用或已有 tail 记录是否被重算要如实报告。本文没有运行这些计算。

### 5.2 固定 η 的充分门

输入父完整目标的 η 最优性或可用 slack 上界 S_0，以及一个已经建立的共同 L_η 增量下界 g。返回 ΔJ≥g−S_0，不把它提升为等式。

若 g 来自多个分片：
- 相同 η；
- 固定根权；
- 每片记录确实是联合候选的条件轨迹分布；
- 完整缺片处理；
- 共用费用只计一次；
均为必要输入义务。

若 g 来自固定 DAG 的优势：
- K、augmented state、合法动作、初始混合、终止与费用完全冻结；
- 共享部署策略确实实现联合动作；
- 采用候选占用，或者对某个贡献层有占用等于父的独立证明；
- 每个可能 alias 包含零旧占用成员；
- 负贡献未被省略。
局部 parent-occupancy B 的和不能默认作为 g。

父 η 的“某个最优值”与当前 protocol 规定的 canonical 最优值可以是不同要求；必须分别验证，不在合并时悄悄改变规范端点。

## 6. 一次联合候选的伪码

以下只是可核算法合同。所有 CAPITAL 步骤都是必须有来源和预算的操作，不是已经存在的实现。没有调用或执行它们。

~~~text
MERGE_PREPARE(context Γ, frozen_roster R, proposals, α, limits):
    check exact input types, byte/depth/shape/bit limits
    bind every declared source and all parent/Γ identities
    reject different generation, coordinate chart, body/input/task semantics
    enforce unique proposal IDs and complete roster/protection/target coverage
    normalize absolute-vs-delta representation without duplicating parent
    check α belongs to its declared set and structural capacity is available

    math = VERIFY_SELECTED_MATHEMATICAL_PATH(Γ, proposals, α, limits)
    if a required bound/equality/domain is unavailable:
        return NOT_ESTABLISHED with complete partial evidence
    if a verified necessary condition fails:
        return REJECTED with that condition and observed values

    candidate = MATERIALIZE_ONE_FIXED_CANDIDATE(Γ, proposals, α)
    bind full stored bytes, actual summation/RNE order, buffers and routing
    preserve original parent for readback/recovery

    validation = VALIDATE_COMPLETE_CANDIDATE(
        same Γ, full protection, full target competitors,
        declared native/runtime error gates, common task utility)
    preserve complete returns/refusals, first failure, counters and raw outputs
    compare sources, parent and all immutable inputs after validation

    if validation is incomplete, late, failed, stale, or UNKNOWN:
        return nonaccepted result with original status
    return ELIGIBLE_FOR_OWNER_REVIEW(candidate, all evidence, Γ.expected_tuple)
~~~

上面的数学路径失败不一定意味着一般编辑不可行：有些门只是充分界，界太松应返回未建立，而非宣称不存在任何解。线性给定 α 的某条必要等式失败可以拒绝这个 α；仍不能据此宣称所有 α 或所有模型不可行。

上述伪码有意不实现自动发布。真实提交还需：

~~~text
OWNER_COMMIT(eligible_candidate, expected_complete_parent_tuple):
    acquire actual authority/lease with required generation semantics
    compare current complete tuple to expected tuple
    if stale: retain candidate as stale, do not transplant or recompute silently
    atomically publish the complete candidate bundle under a new generation
    record durable final acceptance only after all required terminal/raw checks
    readers hold the bound generation for their whole declared request
~~~

这是接口义务，不是对现有 Runtime 或 owner 的能力断言。最终 durable done 的真实性也必须由实际所有者接口证明，不能由调用者自行填写 true。

## 7. 原生、恢复与完整日志

保护验证必须区分：
- 理想连续映射的误差；
- 最终存储参数的误差；
- 真实执行图/设备上的输出；
- 要求字节保持的输出；
- 尚未观察到的输入域。

若完整 body 被视为不变，需有来源和真实恢复/未修改事实。若因绑权导致编辑 head 同时改变 embedding/body，则该前提失败；不能继续使用旧 hidden 做通过门。

同 generation 的只读 reader、pending/完成记录、失败后禁止未声明的同操作新 ID 重计算、全参数恢复与完整 raw capture，必须按真实实现的能力逐项记录。库存显示文件存在不等于 capture 完整；部分 ACK 不等于已知终态；source-only schema 不等于真实跨主机发布。

不允许把超预算输出截断后仍标 full_report_complete=true。若未来实现用 compact stdout 指向完整文件，应保留完整文件身份、边界与失败状态；缺文件即未完成。

## 8. 必须预先冻结的资源表

本合同不为未知模型捏造默认资源。一次实现必须在准入前填写以下全部有限上限；缺项即不得执行：

- n_max、p_max、保护/目标行上限、所有源/输入/输出字节、文件数与单文件上限；
- α/矩阵/有理数位长，最大工作计数，迭代/搜索次数，精度规则；
- 实际模型/forward/Jacobian/原生/策略/PMF/tail 调用数，包含所有预检与失败前缀；
- 子进程、CPU、address space、wall、共享 cleanup 截止、真实 raw stdout/stderr 上限；
- parent/native/候选整批恢复与后身份读取费用；
- 网络请求、传输总字节、分片数量、重复/缺片处理；
- authority 读写与提交次数、失败后是否允许恢复，以及唯一 namespace。

给定 V 的精确线性列响应通常需要 O((a+b+t)pn) 标量乘加；Euclidean budget Gram 需要 O(n²p)，一般稠密度量还需 O(np²) 级工作。完整非线性 cross 界有至多 n(n−1)/2 项，但建立导数常数的代价不包含在这个 pair 计数里。不得把这些理论工作量冒充真实 CPU 或省略调用外层费用。

机器 CPU、任务调用 N、一次部署固定费用与长期摊销必须使用各自单位和范围。要把额外部署费 C 摊入任务效用，先明确同一 utility 单位及批次/期数；不能直接用 CPU 秒减收益。嵌套 wait4 的 whole-child 范围不能与已包含的子范围再相加。

## 9. 当前状态与下一次可执行目标

本包没有选定真实提案集、α、误差常数、完整目标/保护数据、部署容量或权威 owner。它只规定：
- 给定提案的线性可行性该核什么；
- 非线性局部记录需要补什么交叉与缩放界；
- 多节点共同风险效用必须用什么分布/η/占用；
- 一个共同 generation 的候选何时才有资格交给真实 owner。

下一次实际任务必须另冻具体输入、算法、全部资源与接受门，再由有权调度者唯一启动。本文不自动授权任何科学、模型、云任务或 ref 变更。
