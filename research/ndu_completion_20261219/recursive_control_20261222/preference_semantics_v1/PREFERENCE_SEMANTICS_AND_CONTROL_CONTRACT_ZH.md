# P 的语义、来源与控制权限审计

## 1. 结论与范围

本次只读审计确认：当前规范没有把偏好 P、任务动作和输出分配定义成同一个变量。P 被明确建模为资源受限主体的内生状态；不可变的是外部目标 J、成功判据、合法动作/权限与选定的当前运行配置。因而“P 必须永远是外生常数”和“actor 可以免费任选 P 来提高 utility”都不符合已读规范。

实现已经分别提供了有界偏好求解、上下文绑定、固定评价配置、持久化投影的外部授权、完整动作菜单和 Ready 边界更新。尚不能从这些局部数值检查推出：任意调用方提交的 target 或两轴 P 都来自已授权目标/合法观察/注册动态。这个来源及语义前件必须在调用方接合，不能把非零 digest 当作授权或统计真实性。

本报告不要求修改正在验收的 ledger，也不增加新的状态机。后文给出可直接利用现有 owner、protocol 和 ledger 的调用契约。没有 H、Rust、Reader、模型、训练、原入口或新的数值 fixture 执行；只做已取回源码的全文/相关章节审阅、原字节核对及解析证明。

代码与规范固定于 ae965579f5998c2a8ca4fdea5cfbffa393da6b1b。这里的“当前”仅指此审计版本，不冒称动态 main。ledger 则固定作者 V2 包 ee4442d6c13d2b6be7529693975921e186abd9f0；其父为 21b6343be7136ac76556500a9f2a964f0c8793a3。本报告未重新读取或改动正在 gate 的 48 文件合并 overlay。

## 2. 必须分开的四类量

| 量 | 来源及允许作用 | 不能由此推出 |
|---|---|---|
| 外部目标 J | 冻结的请求、主体、成功判据、终局观察标准、硬约束、风险与资源规则 | actor 可以因低收益而重写成功定义 |
| 偏好状态 P | 已授权目标类下的状态估计，或注册的前向状态动态；可随合法观察与资源消耗演化 | P 的 box/range 校验就是 target 来源或动态授权 |
| 动作及资源分配 | 原合法菜单中的任务动作、分配/计算/停止选择；必须服从原 owner 和资源账 | 两个 held-P 轴就是四个输出分配权重 |
| 学习参数及评价配置 | 当前运行选定配置固定；下一代候选经过独立评估/选择 | 学习器可改变当前 utility 刻度、observer 或 scalarization 后把数值上涨叫任务改善 |

具体 MP1 counted 菜单顺序是 Emit、Refine(text)、Refine(audio)、Refine(image)、Refine(video)。它与 generic PreferenceState 的最多 64 个具名轴，以及 Riccati 当前 profile 的两个 held-P 轴，分别具有不同接口。已读代码没有给出把这三者自动等同的转换。

同样，ScalarizationProfile 的完整权重向量是评价配置。权重的维度/归一化有效，并不自动说明其已获目标授权；更不能将其偷换成 actor 输出分配变量。

## 3. 规范已明确的非退化边界

docs/DEVELOPMENT.md 的固定目标与 NDU 章节规定：

- ObjectiveFunctionV1 绑定请求/主体、成功标准、终局结果、硬约束、允许动作、资源、deadline、风险及 revision。
- 改变目标、success、authority、privacy、允许 effect 或 acceptance，需要新的 objective/run snapshot；软偏好只能在注册范围内调整分配、探索、证据或 abstention。
- P 是内生状态；前向更新可消费合法观察、资源消耗和结果。此声明没有授权 actor 任意设置 utility 参数。
- 当前运行的目标与选定学习制品不可变；优化器可提案，不能自己获得执行、选择、发布或验收权限。

docs/learning/NDU_FBSDE_SPEC.md 给出更精确的区分：

dP = b_theta(t,P,O,COST,R,A) dt + sigma_theta(...) dM^P，
dU = -f_phi(t,P,O,COST,R,A,U,Z) dt + Z dM^U，
U_T = G(P_T,Y_T,J)。

这里 J 是不可变目标，Y_T 是独立观察的终局结果。可学习的 b、sigma、f 并不使 J 或 observer 可学习。规范 §4–5 还要求偏好动态、行为策略、prediction 与 utility/critic 分别识别和评估；内部 utility 变大不能代替固定外部目标上的未来结果。

规范 §6 的更新 lineage 包含 subject、old/new revision、event、objective、coefficient、duration、前后 state/utility、uncertainty 与 disposition。§9 明确 NDU 不授予工具或生产写权限。§11 的 current-run parameter replacement 与 learned hard-axis mutation 门均为零。

这些要求已存在；本审计没有另造一套“偏好授权框架”，也不把文档要求当作所有生产调用已经完成的证明。

## 4. 数学：为什么免费独立选择两轴 P 会退化

固定一个原 Riccati service backup，令

D = 4 + (1-E)y，
F(E,y) = 4Ey / D，
a(P) = (4-P_L-P_R)/256，
beta = log E = (4-P_L-P_R)d/64。

取 P_L,P_R∈[-1,1]、d≥0、y∈[-4,0]。D∈[4,4E]，且

F_y = 16E/D² > 0，
F_E = 4y(4+y)/D² ≤ 0。

当 d>0 且 -4<y<0 时，

∂F/∂P_i = -(d/64) E F_E
         = -d E y(4+y)/(16D²) > 0。

因此，如果其他所有量、未来条件律、continuation、费用、合法性都固定，并允许免费独立选择 P，那么两轴 box 上的准确实值目标在 (1,1) 达到唯一最大值。d=0 或 y∈{-4,0} 时该行对 P 为平坦；不能声称这些边界仍严格。

还可由 |E F_E|≤1 得到 0≤∂F/∂P_i≤d/64。改变 P 的一般固定-row 敏感度满足 |ΔF|≤d||ΔP||₁/64。这是 profile 的偏好敏感度，不是任务质量或资源收益。

例如 y=-2 时 F(E,-2)=-4E/(1+E)。从 P=(-1,-1) 改到 (1,1)，令 E_0=e^(3d/32)、E_1=e^(d/32)，则

F(E_1,-2)-F(E_0,-2)
= 4(E_0-E_1)/[(1+E_0)(1+E_1)] > 0。

输出、真实 outcome、动作和费用均未改变，utility 已上升；因此该上升不能单独作为任务改善证据。这个解析反例没有调用新 exponent/solver，也不冒称实际模型测量。

两个补充限定：

1. 本推导针对准确连续 profile。实际固定点输出会量化/包围，单个 P tick 的改动可能无法严格区分。数值 tie 或 ambiguity 不会使免费目标重写合法。
2. 当前 row 的系数只依赖 P_L+P_R。仅观察该 row 的 value 不能分别识别两轴语义；同和的 P 产生相同 E。两轴来源必须有独立注册含义/观察，不能由这一标量反推已识别。

## 5. 这个退化结论不能错误扩大到合法的内生 P

若 P 是注册状态动态的结果，而非一个独立免费控制，动作也可能改变 child law、终值、费用、时长与后续 P。在光滑局部段，

dQ/du = F_y dm/du
       + E F_E [(4-P_L-P_R)/64 · dd/du
                 - d/64 · d(P_L+P_R)/du]。

dm/du 仍包含真实转移概率、未来 P/clock/成本以及参数化终值的贡献；不能只保留最后的正偏好项。若动作改变 disclosure timing、eligible set 或发生离散 reset，还需要相应的分段/跳变合同，不能套用这条局部导数。

所以，本报告并未证明“任何内生偏好优化都选择 (1,1)”；只证明忽略这些注册耦合的免费独立 P 搜索退化。合法动态本身也可能在边界达到最优，这并不构成错误。非退化合同是防止改写目标，不是承诺存在内点最优或严格正改善。

限制 P 范围、限制 damping 步幅、投影到 box、限制迭代次数都只解决数值/工作边界，不能单独证明 target 的目的正确。允许的动态系数若由训练器任意改成更易获得高内部 utility 的值，而缺少独立外部评价，也有同一语义问题。

## 6. preference.rs：数值求解与 target 来源分开

solve_preference_target(initial, target, eta) 的实际接口接受调用方直接提供的 Vec<AxisValue>：

- eta 限于 Q32 的 [1/16,1/4]；
- initial 与 target 都做范围、唯一轴、排序与最多 64 维校验，轴集合须一致；
- 初始 state_digest 要与 subject/class/revision/predecessor/values 重算一致；
- 向该固定 target 做有界阻尼更新，最多 64 次，residual 阈值为 2^-20；
- 每步推进 revision、保留前驱与结果 digest；未收敛返回 IterationExhausted；
- validate_staged_updates 禁止显式父/子同 generation 同时更新及同主体冲突制品。

该函数没有枚举 P 来最大化 NDU，也不选择 target。另一方面，其参数没有 target-observer、objective、合法输入或授权凭证，因此不能把“求解成功”解释成“target 已授权或已校准”。

本地 solver receipt 的字段也没有独立 target/input-data digest。它是有界迭代及结果状态的证据，不能凭 residual 小就认定偏好估计符合外部真实目标。完整 target 来源应在规范已要求的 feature/dataset/coefficient/event lineage 中接合。

protocol.rs 的 bind_solver_iteration_receipt_v1 将本地 receipt 与 subject/class、objective、generation、event、coefficient 绑定，检查非零 digest、主体匹配、相邻 revision、结果摘要，并设置 DENY_ALL。它改善错上下文/错主体/重放边界；传入 context 本身仍需由真正调用 owner 保证来源，不能将 digest 非零当作认证。

## 7. evaluator 与 authenticated owner 已有的边界

evaluator/model/scoring 的实际链验证 ContributionSet 的目标及配置、具名维度与方向、资源/风险条件、组织支持、Pareto frontier 和完整 scalarization。归一化权重和范围只给确定性评价语义。evaluate_candidates_with_policy 的推荐明确是 advisory，没有 action/effect authority。

canonical_scalarization_digest 的注释也明确：canonical encoding 不注册或授权该 profile。不能只换成另一组合法权重，再对新得分和旧得分作同目标 improvement 比较。

这里不能遗漏已经实现的 authenticated owner：

- NduAuthenticatedOwnerV1 在 open 时持有并冻结 NduProductionPolicyV1 和其 digest。
- evaluate 只消费这个私有持有的 utility/evaluation/scalarization 配置，没有每次随 actor 任意替换的入口。
- AppendProjection、SelectProjection、RevokeProjection 经过原 FinalUseAuthority 的 claim/with_verified_use。
- expected binding 绑定 principal、owner、host generation、scope/fence/revocation、production policy、objective、subject、mutation kind 及 payload。
- NDU 不生成这些 grants。

因此“仓库只有非零摘要检查，完全没有授权 owner”是不正确的。本报告只指出：generic owner 的持久化授权链与本次 ledger 的 Ready setter 不是自动接成同一条调用链；授权一个 projection 变更也不能代替该 projection 的统计校准及 registered-dynamics 证明。当前审计未读取/断言 FinalUseAuthority 内部或所有产品 caller 已完成这些语义接合。

## 8. counted/ledger 的实际 P 绑定范围

作者 V2 的 CountedPortfolioContextV1 把以下状态设成完整菜单共用：

model/dataset/model_digest/state_id、objective、units、continuation、preference digest、两轴 P、clock/deadline 和累计 paid cost。

matches 要求每个实际 eligible row 与该共同 context 严格相同。CountedPortfolioActionMapV1 的五位置固定且 action ID 唯一。choose_counted_portfolio_v1 没有单独的 SetPreference 动作；它从原 Emit/Refine 菜单中选择，而且只有一个 lower 严格大于所有其他 upper 才确认。由此，actor 不能通过这次菜单回调给每个候选使用不同的 P 后假装在同一状态比较。

ledger 的 update_preference 接口仅允许 Ready 且没有 pending，要求原 owner snapshot 相同、preference/continuation digest 非零、两轴在 [-1,1] Q32。然后更新三个 context 字段。

该方法不接受 NduIterationReceiptV1、target 来源、父 P/事件/系数映射或 FinalUse grant；也没有在该方法中计算偏好估计器、改变 paid C 或推进 clock。它不是“免费 P 优化”算法，更不是授权该优化的 API 契约。调用方必须先建立实际合法公共观察/目标及动态语义；计算该观察/估计所需工作须按真实合同入账。

源码已有测试写明：pending 时 P 更新拒绝；合法服务完成、Ready 后允许新的可见 P。这个测试证明状态时序接线，不证明测试中 hash("visible-next-P") 所指的真实数据或心理/目标含义。该审计没有重跑测试。

ledger 不保存或自动引用前述 authenticated owner；其类型明示只是在内存内复用已有 cost journal，不提供 durable owner、payment authentication 或 physical clock。现有公共 completion 和 origin 都把认证/语义前件留给 caller。不能把这个限定数值/生命周期 gate 误报为外生目标授权已经全闭合，也不应为此擅改冻结 gate。

## 9. 可实施的推理合同：两种合法 P 来源

### A. 已授权偏好配置/外部给定状态

在当前 run snapshot 固定 objective、偏好来源、选定 projection、尺度与效用 profile。actor 只收到当前合法 P；它不把 P 作为优化自由变量。真实偏好变化必须来自有权限的外部事件或已注册观察，携带前驱/event/revision/合法来源，再在无 pending 的决策边界接合。

若变更的是实际成功判据、允许 effect、观察者或硬目标，按现有规范创建新 objective/run。不能沿旧 objective digest 隐式比较新旧 utility。

### B. 注册的内生偏好动态

固定当前运行的 P 初态、状态含义、b_theta/sigma_theta 或离散 T_theta、合法 observation filtration、费用/clock 规则、终值 G 与独立 J。actor 控制原任务/资源动作，P 下一步必须由实际动作、实际合法观察和该固定动态产生。

允许动作影响 P，但不允许在观察之后独立选择“utility 最大的 P”代替动态结果。状态表示必须保留能决定 P 转移的 history/资源/风险；P 在服务内是 held 还是动态可见须与实际 filtration 一致。末端才公开的信息不能提前用于服务内参数选择。

两个合同均应将新 P 的来源摘要、原/新 revision、输入观察、固定 coefficient、实际成本/时间和 continuation law 绑定同一状态。现有 PreferenceState、protocol receipt、authenticated projection owner、ledger context 可复用；本报告没有新增实现或保证它们已由产品端联接。

## 10. 训练合同与成本

1. 固定外部 objective、评估 observer、终局 outcome 及风险/资源口径。P/filter/dynamics 的 target 只能来自允许的历史数据/独立观察或显式授权偏好，不能来自“哪一个 P 使自己的 critic 最大”。
2. 当前运行参数只读；训练产生下一代候选。分别记录预测、偏好动态、policy、critic/utility、calibration 制品，使用规范已要求的 lineage、支持域、独立未来/保留评估和原选择 owner。
3. actor 在给定当前 P、状态和合法菜单下优化动作；若进行全模型训练，使用完整注册前向动态与真实全 law 导数，不丢掉 P 变化对转移、时长、成本与终值的影响。
4. P 的估计、证据收集、归一化、求解、评价和持久化工作不是免费。ledger 的 prepaid Plan 合同只覆盖它明确包含的成本；调用 update_preference 并不会自动支付另外一次未注册的估计/训练工作。
5. 已发生的工作、未知 effect、失败和 ambiguity 保留在原账中；不能因最终未采用新 P 而退款。未执行任务动作的 nominal MAC 与已发生的数值/估计工作仍须区分。
6. 若要声称改进，固定 objective/class/评估 measure，并分别报告内部 value、外部结果、风险、完整费用与动态变化。仅升高 P 或 scalarization 得分不构成同目标优势。
7. 此合同不会保证存在正提升；不支持的自然 law、P 估计未识别、权限缺失或超出 clock/profile 时，保留 unavailable/uncertain/拒绝采用，不能通过更易满足的偏好解释挽救结果。

## 11. 最小接合清单与已实现/待接合位置

| 义务 | 已有落点 | 此次仍由 caller 证明 |
|---|---|---|
| 固定外部 J 与当前评价配置 | 规范；NduAuthenticatedOwnerV1 私有 policy | 原始请求/主体授权及真实 outcome observer |
| target 有界且迭代有界 | solve_preference_target | target 的合法数据来源/识别与校准 |
| subject/objective/event/coefficient/generation 绑定 | bind_solver_iteration_receipt_v1 | context 来源真实且与 target lineage 相符 |
| 持久化选择/撤销的执行授权 | apply_mutation + 原 FinalUseAuthority | 适用 grant 由合法 authority 发放；统计判断独立 |
| 五菜单同 P/C/clock/law | CountedPortfolioContextV1::matches | model state 与真实公共状态、continuation 语义 |
| 服务中 P 不变，Ready 才接收新 P | update_preference 的 phase/pending 门 | 新 P 来自 A 或 B 合同，不是自由 utility 搜索 |
| 费用与时间 | 已有 journal、prepaid Plan/Execute、point clock | P 观察/估计/训练的实际工作是否包含，真实 clock/fee 适用 |
| 只有合法动作提交 | 原 owner + complete menu + strict intervals | 不把理论控制或局部评分当 effect authority |

能落实的最小下一步是产品 caller 复用现有选定投影/事件/系数/目标绑定后，调用已经存在的 Ready 接口；先把遗漏的来源与费用证据作为入门条件。没有必要为本次冻结 gate 再复制一个 preference store、budget owner 或授权模块。

## 12. 审计证据与执行边界

完整已读源、固定文档、作者 ledger 合同和精确 pin 见本包 SOURCE_INVENTORY.json。DEVELOPMENT 只审相关目标/权限/NDU/学习生命周期章节；NDU_FBSDE_SPEC、preference、protocol、owner、evaluator/model/scoring/coefficient、counted/ledger/state 为全文审读；ledger tests 只检查 P 更新相关既有测试。

此次没有新 target、P candidate、numeric solve、Rust test、模型调用或任何生产选择。正文中的导数与反例为解析推导；不是新实验结论。源/合同的现有 actual:null 或 source-only 标记保持原样，不升级该 gate 的状态。

同一 CI head 的只读观察 6 仍是原三个 run：blocking-ci 52218618338、v8-canary 52218618308、architecture 52218618317，均 queued、conclusion=null。没有 rerun、dispatch、cancel、ref 写入或新增本地 scan。先前 900 秒 Codespell 全仓资格仍为 false；本报告不改变该事实。
