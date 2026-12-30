# Neural S23 实现契约 v1

状态：未实例化的 source-only 合同；不是 provider 运行计划，也不是新的 toy 实验菜单。R363 原候选和固定菜单不变。本合同接收真实模型/encoder 已保存的证据，区分“结构合法”“数学前件已证”“实际一步已完成”。JSON_SCHEMA.json 只定义包络结构，不能替代以下语义检查。

## 1. 数据与信任边界

唯一全局 theta 坐标由 PARAMETER_MAP 给出：参数 name、shape、slice、单位、实际数值身份和 alias/tying 映射。critic 的 wbar、训练特征、优化器历史另列；不混成物理参数。模型 profile 必须区分 PD01、QVI Euler full-law、input-frozen Erlang、first-order scan 和 second-order scan。

每个数学证据都有：

- claim：表达式、范数和维数；
- scope：theta0 基点或整个 Theta_seg、完整输入/状态/action/outcome 域；
- bound：可靠区间或非负有理数上界；
- method：逐字可审解析证明、validated interval、经明确 theorem 覆盖的统计事件等；
- source identity、生成它的程序/版本和原始输出身份（如实际执行）；
- dependencies：较早证据 id，不允许循环依赖；
- status：PROVED、ASSUMED 或 UNKNOWN。ASSUMED 在条件定理中可显示，不得用于“实际已资格”决策。

数学证明与数值运行分账。真实程序返回的 AD/JVP/HVP 数值仅是候选字段；其误差上界、正确 profile、完整参数依赖和整段 supremum 必须另有证据。结构验证通过不改变 evidence status。

## 2. 必需 payload 的精确定义

### A. MODEL_OBJECTIVE

固定目标数学式、外层 aggregation（conditional-NDU mean 或明确不同目标）、完整 horizon、边界 g、成本 c、风险/driver 参数、output/decoder/reward 定义；列出全部 source pins。math real-valued target 与实际 float/Q24/deployed target 分开，若声称后者增益，要提供 N28 两端 eta。

声明更新中哪些偏好参数固定。只有实际固定且有身份约束，才能将 H_y、beta/delta 等相关导数记为零。objective/law/model/feature 任一变更使旧 point certificate 不可直接沿用。

### B. INITIAL_DOMAIN

完整原始输入支持、pi 或外层 law、输入权重精确归一化证明、合法预处理、长度/分辨率/时长/预算上界。对每个 x 给实际 E_theta0(x) 完整初值、参数映射 P(theta0)、状态语义和相应 critic certificate id。

大输入域可给可靠覆盖，但必须证明覆盖 E(X,Theta_seg) 和后继 closure；visited 列表不等于支持。包络 v1 默认支持完整有限输入/outcome 或有独立可积包络证明的连续 law；其他情形明确 unavailable。

### C. BASEPOINT_CREDIT

逐输入和逐需比较节点保存：

1. 固定 wbar、theta0、features、law、graph 的身份；
2. value / spatial / physical-parameter 的原始 residual 区间；
3. 完整统计 xi 和数值 nu 的逐项台账，及共同事件 id；
4. R362 的非循环 EV/EK/EG 递推证据和 branch 前件；
5. Kbar/Gbar、Jbar_E、Bbar=DP、Jacobian 误差及 state-alignment 误差；
6. N16/N18/N20 的逐输入组合；最后才用 N17 完整加权。

禁止以 ridge normal residual 代替真实 EG，禁止以 AD=gradient 的接口名代替 residual 证据，禁止使用更新后的 theta 搭配旧基点标签。不完整初值、未知 JE 或连接段界使完整梯度 unavailable；可以保留 value-only 结果。

### D. WHOLE_SEGMENT

保存实际 theta1 和实际增量 d=theta1−theta0，包括所有 projection/clip/rounding/alias 合并。可靠区域必须覆盖 theta0+t d 对全部 t∈[0,1]，且包括：

- 输入 encoder 像及全部合法行动/完整 outcome 后继闭包；
- 每个 primitive、g、c、H、law 的 C2 或已经证明的 C1,1 profile；
- F_z、F_theta、F_zz、F_ztheta、F_thetatheta，全部参数化项；
- law 的固定参考测度，p/Dp/D²p 或 score/log-Hessian/score outer product，归一化与合法性；
- encoder JE 和向量值二阶 bilinear norm，完整初值每一分量；
- driver 严格 H_A 下界、risk delta 下界和所有分母；
- 全合法集合、严格 STOP/continue/action margin，或另有值/一阶接合的 C1,1 envelope 证据；
- 同一真实目标的终端到根 N12–N15 jet bound 归约，及 N19/N22–N24。

“已采样 Hessian 最大值”不是有效 method。证明对象允许整段 direction second derivative，而不强迫构造完整 Hessian，但必须保留同一完整链的交叉项、law 项与统一覆盖。

### E. HYBRID_PROFILE（存在事件时）

两条合法路线显式择一：

DETERMINISTIC_TRANSVERSAL：完整 mode/state；全段 guard 先后顺序和事件数；事件/端点严格间隔；nu>0；pre/post flow、guard、reset jet；N29–N31 的 event-time 项；完整 readout 的接合。

DISTRIBUTIONAL_MARKOV：完整实际 Markov law-state；固定支持或完整边界通量；p/Dp/D²p 的真实定义、微分积分交换证据、reset/refractory/age 依赖；不得把单日期 fresh-state law 当多步 restart kernel。

未知项返回 EVENT_TOPOLOGY_UNPROVED 或 LAW_NOT_MARKOV。对于 QVI full-state Euler，不强迫虚构路径 event transversality；可直接资格其实际 finite-state vector map F。数学 floor/if 只有证明整体不接合才拒绝，不能机械拒绝已经 C2 的 B3。

### F. PROBABILITY_AND_NUMERICS

每个事件列 history/freeze time、数据来源、n、全支持范围、interfaces/导数族、delta 预算、adaptive family 或 fresh conditional batch 证据。dependent events 以并集预算，不乘概率；固定 finite-population 枚举须确实覆盖全部项才令统计 xi=0。

每个数值包围列 rounding / transcendental / root / norm / derivative 误差的来源及唯一归属。真实 value oracle 只可作为事后比较，不能据它回填本批更小的 critic error，也不能用它生成新的训练标签。由 Root 执行的实际回执与本文件的 source-only 状态分开。

## 3. 纯资格器的语义算法

以下为可实现的伪代码，尚未作为科学候选执行。所有 compute_bound 操作均要求输入已有可靠界；不会调用模型、训练器或 provider 来填缺项。

    qualify_local_step(packet):
        bind immutable identities and the unique global parameter coordinates
        check actual_delta == parameters_after − parameters_before
        validate objective/profile/input/state/law agreement
        reject any UNKNOWN/ASSUMED dependency needed for an actual claim
        verify acyclic evidence graph and dependency scope containment

        for every actual input and required graph node:
            verify residual + xi + unaccounted nu ledger
            verify complete law/actions and point branch gate
            independently recompute EV, EK, EG by finite triangular recurrence
            verify initial-state and physical-parameter map alignment
            compute current gradient/error by N16 or N18, adding N20 when needed
        verify full outer-law terms or fixed normalized pi
        combine every input to obtain (ghat, e_g) by N17

        verify actual segment enclosure and all successor domain inclusions
        verify primitive derivative evidence and C2/C1,1 interface joins
        verify strict branch/feasibility or the explicit weak-envelope alternative
        verify hybrid profile when present
        recompute true terminal-to-root jet bounds by N12–N15
        combine full encoder/parameter map/outer law by N19 and N22–N24
        obtain L_J or a qualified directional remainder bound

        lower = reliable_lower(ghat·d − e_g ||d|| − remainder)
        if lower <= 0:
            return VALID_BOUNDS_NO_POSITIVE_STEP, complete evidence
        return QUALIFIED_LOCAL_STEP, lower, exact scope, probability, dependencies

该返回值只表示审查后的候选实际 d 数学合格。只有另有实际参数 checkpoint/正常执行回执证明同一 d 已实施，才标 EXECUTED_LOCAL_STEP。若 before/after 真目标区间已实际保存，可以独立比较 observed_gain_lower；该比较不参与训练资格循环。

## 4. 固定拒绝状态

| 状态 | 触发条件 | 保留内容 |
|---|---|---|
| IDENTITY_MISMATCH | 模型、目标、theta、law、wbar 或输入身份不合 | 原件与差异 |
| INPUT_SUPPORT_INCOMPLETE | 访问集冒充完整输入，或没有覆盖证明 | 局部已资格输入 |
| INITIAL_STATE_MISMATCH | 缺完整初值/参数映射或误差连接段 | 同原初态的旧证书 |
| CREDIT_RESIDUAL_UNQUALIFIED | 优化 residual/AD 被当真实 credit，或少 xi/nu | 训练轨迹和值结果 |
| LAW_DERIVATIVE_UNQUALIFIED | 少 score、D²p、边界项、归一化或合法表示 | forward law |
| LINE_REGION_UNCOVERED | 更新线段或后继闭包未被包含 | point certificate |
| BRANCH_MARGIN_UNPROVED | STOP/行动/可行域变化且无接合证明 | value certificate |
| EVENT_TOPOLOGY_UNPROVED | grazing、顺序/数量不明或漏 tau 项 | 已保存轨迹 |
| LAW_NOT_MARKOV | 省 age/law-state，单日期 law 冒充 kernel | 原 single-date scope |
| CURVATURE_UNQUALIFIED | critic/point Hessian 代替全段真界 | point gradient |
| NUMERIC_DERIVATIVE_UNQUALIFIED | 仅值误差或 float AD 未控制导数误差 | forward 数值区间 |
| OUTER_LAW_UNQUALIFIED | 更新输入权重却省其导数 | 固定旧 pi 结果 |
| STALE_AFTER_UPDATE | 重新使用旧 theta point certificate | 旧步证书 |
| VALID_BOUNDS_NO_POSITIVE_STEP | 数学前件已证但 lower<=0 | 完整有效界与失败下界 |
| QUALIFIED_LOCAL_STEP | 同一实际 d 的所有前件已证且 lower>0 | 完整局部结论 |
| EXECUTED_LOCAL_STEP | 另有实际实施回执与相同 d 绑定 | 实际输出和 scope |

不允许把前 13 项合并成“效果不好”，也不允许把没有 provider 科学结果写成理论失败或成功。SOURCE_ONLY 包不实例化这些成功状态。

## 5. 最小实现分层与 HIA 的用途

第一个实现层是可信 primitive jet/bound provider；第二层是有限图的 law moments、风险/driver、EV/EK/EG 和真二阶归约；第三层是 full encoder / 参数 map / 全输入聚合；最后是只读证据资格器与实际参数应用回执。

HIA 若能承载 shape/parameter identity、固定 law 的 moments、VJP/JVP/second directional jet、可靠区间运算、acyclic graph reduction 和证据 provenance，会有实际用途。需要的核心操作可按 N1–N31 定义其语义，并对普通 backward、once-differentiable scan 和 second-order scan 保留不同 capability 类型。

HIA 的编译或一次 forward 不能自动证明真实 law 校准、完整输入、可达域、hybrid event 顺序或二阶界。现有 shared encoder Q24 forward trait 应保持身份/资源边界；训练侧另加 explicit jet/evidence adapter，而不是把 Q24 features 当成有数学 Jacobian 的浮点 encoder。没有通过本合同的 profile，不能仅因类型名称含 second_order 就接 S23 成功分支。

本批不安排任何新的训练、采样、oracle label 或 toy 数值菜单。待 R363 正常请求有实际可收集结果时优先 saved-only 审核；本契约供下一真实 neural 模型的具体实现审查，所有未知常数保持 UNKNOWN。
