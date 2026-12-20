# Batch 10：Prompt portfolio、真实 provider consumer 与 registry 持久化语义审阅

## 1. 实质结论

冻结提交 `9b849ab60cb26677831b3fcac409317093e9585e` 下，项目已经有可运行逻辑的 prompt 候选定价、有限组合选择、注册 payload 持久化，以及实际 HTTP/WebSocket provider 调用上的 policy lease 和终态确认机制。本批找到了名为 NDU/Merton 的资源组合适配器，并确认其数值计算包含方差、成对协方差与六类资源限制。它目前求的是调用者已定价的离散动作子集，不能据此宣称 encoder 初值驱动的多模态生成过程、动态全局 NDU 最大化或训练闭环已实现。依据：[codex-rs/hepta-prompt-optimizer/src/resource_portfolio.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-optimizer/src/resource_portfolio.rs)，[codex-rs/hepta-prompt-optimizer/src/canonical.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-optimizer/src/canonical.rs)，[codex-rs/core/src/client.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/client.rs)。

本批形成四个具体结果：

1. **默认入口已辨明。** 普通 App Server 默认没有 Hepta prompt host；嵌入运行时显式注入 host 后，扩展才注册上下文贡献者与 provider policy。Core 的 provider policy 确实包住实际物理请求及终态确认。默认产品入口与显式嵌入入口必须分别评估。依据：[codex-rs/app-server/src/lib.rs:664](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server/src/lib.rs#L664)，[codex-rs/app-server/src/lib.rs:1188](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server/src/lib.rs#L1188)，[codex-rs/app-server/src/extensions.rs:177](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server/src/extensions.rs#L177)。
2. **最终请求检查能力存在，但接通情况仍有明确缺口。** Core 提供 encoded-body observer 安装入口，安装后约束 HTTP 路径与已准入 lease；新 session 的 observer 默认为空。本次读到的默认 host/extension 链没有安装这个 observer，也没有调用新 `ProviderFinalRequestProofV2` / exact-tokenizer API。不能把 API 存在当作默认启用；也不能说 Core 完全没有该接点。依据：[codex-rs/core/src/client.rs:694](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/client.rs#L694)，[codex-rs/core/src/client.rs:1591](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/client.rs#L1591)，[codex-rs/core/src/client.rs:2116](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/client.rs#L2116)，[codex-rs/ext/hepta-prompt/src/lib.rs:632](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/hepta-prompt/src/lib.rs#L632)。
3. **优化器实际方法已区分。** 基础路径、local shadow、canonical/verified、resource portfolio 都是有界启发式。另一套 `policy.rs` 与六个 include 文件未在当前 crate `lib.rs` 声明；它们不能计作默认公共库已集成的能力。依据：[codex-rs/hepta-prompt-optimizer/src/lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-optimizer/src/lib.rs)，[codex-rs/hepta-prompt-optimizer/src/policy.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-optimizer/src/policy.rs)。
4. **准备一项窄持久化一致性修复提案。** 正常登记判定完整 model profile 时包含模型 ID 和版本，重开时的 active-profile 唯一键漏了这两项。提案只补齐这两个字段，并增加三种合法 profile 关闭后重开、精确读取及同 profile 冲突控制的回归测试。提案尚未应用到仓库、未编译、未运行；不能记为已关闭。依据：[codex-rs/hepta-prompt-registry/src/v2.rs:490](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-registry/src/v2.rs#L490)，[codex-rs/hepta-prompt-registry/src/delivery.rs:144](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-registry/src/delivery.rs#L144)，[codex-rs/hepta-prompt-registry/src/durable.rs:1024](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-registry/src/durable.rs#L1024)。

## 2. 范围、继承和可复核性

本批固定 source tree 为 `87bc796d1993c52fb13ebd1a45edd7b0cc446af2`。从上一批 `CURRENT_COVERAGE.json` 的 Git blob `72eab2669141e290c5bb7193d085d4a2e6a2058b` 继承 446 个已全文审阅路径；逐路径核对同一冻结树的 blob 和字节长度。本批新增 48 个完整源码文件，与旧覆盖无重叠，共 27,405 行、1,030,602 字节。每个新增文件都有完整读段记录、Git blob、SHA-256、字节数、行数和具体语义笔记，见 `SOURCE_IDENTITIES.json` 与 `READ_NOTES.json`。

| 覆盖项 | 本批之前 | 本批新增 | 本批之后 |
|---|---:|---:|---:|
| 已全文语义审阅路径 | 446 | 48 | 494 |
| 全仓 implementation 类未读路径 | 3,924 | 读完 40 | 3,884 |
| 全仓 test 类未读路径 | 2,034 | 读完 8 | 2,026 |
| 原清单 Hepta implementation 类未读路径 | 538 | 读完 27 | 511 |
| 原清单 Hepta test 类未读路径 | 583 | 读完 4 | 579 |

分类继承原清单规则。`codex-rs/ext/hepta-prompt` 对 Hepta 语义重要，但不属于原 `codex-rs/hepta-*` 前缀统计；本批没有为了增加 Hepta 覆盖数字更改分类。原 classification inventory 的本地副本在较早执行环境变更中丢失，本批按同一完整冻结树与已固定的前批分类计数做增量扣除，没有声称重新跑过原始全仓分类。完整冻结树的独立保存 blob 为 `dd2065c4d76fe919e0f649046336ae1fd76b380a`。

本批把 `hepta-prompt-optimizer` 的 19 个 implementation 类路径、`hepta-prompt-registry` 的 8 个 implementation 类路径全部读完。前者的 19 个包括 7 个未声明到 crate 入口的 policy 家族文件；全文审阅覆盖与可达运行能力是两个独立指标。两个 crate 仍分别有 2 个、3 个 test 类路径及构建文件未读，未声称整个 crate 的所有类别均已完成。

元数据 helper `verify_saved_bytes_and_coverage.py` 在全文读回后正常结束：`7c30b8`，exit 0，858 项字节身份、固定树继承、无重叠、增量计数与静态 diff 检查通过。该 helper 只使用 Python 标准库处理已保存的文件、JSON、hash 和文本 diff；没有导入仓库模块、AST、编译、Rust 测试、推理、训练、H/云任务或 ref 操作。完整工具历史记录在 `HISTORY.json`。

## 3. 四条已声明的 optimizer 路径分别计算什么

### 3.1 基础 `optimize`：排序后的预算筛选

基础公开入口最多接受 4,096 个候选、选择 128 个、预算上限 1,000,000。它先按 `expected_gain` 降序，再按成本与 ID 破同分；随后顺序处理 admitted、legal、正收益、图冲突/替代、选择数量和预算。收益值、支持引用和准入状态由调用者提供，objective digest 用于身份绑定。它不枚举所有可行组合，也没有一个子集最优性证书。依据：[codex-rs/hepta-prompt-optimizer/src/lib.rs:118](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-optimizer/src/lib.rs#L118)。

图适配层会实际读取 generation-bound KG 投影，核对 registry snapshot、候选节点与无截断关系结果。conflict/substitute 被转换成筛选约束；complement 只记录关系及数量，因为该关系本身不携带经校准的数值边际效用。代码没有把关系标签凭空变成收益。依据：[codex-rs/hepta-prompt-optimizer/src/graph.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-optimizer/src/graph.rs)。

### 3.2 Local shadow：调用者输入的结构计算器

local shadow 最多 127 个 factor 加 1 个独立的 local-no-intervention 基线，最多选择 16 个 factor。允许多选时，每一对候选都要有显式交互边，连零边际也要记录；512 条边的上限使完整多选候选图最多容纳 32 个 factor。它每一步选择正的单个边际收益，前置条件要求 prerequisite 已先选中。负收益 prerequisite 可能导致正收益 dependent 始终不可选；现有 fixture 明确记录了这一行为。依据：[codex-rs/hepta-prompt-optimizer/src/local_shadow.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-optimizer/src/local_shadow.rs)，[codex-rs/hepta-prompt-optimizer/src/local_shadow_validation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-optimizer/src/local_shadow_validation.rs)，[codex-rs/hepta-prompt-optimizer/src/local_shadow_tests.rs:400](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-optimizer/src/local_shadow_tests.rs#L400)。

输出明确携带 `SuppliedCandidatesOnly`、`GreedyMarginalV1` 和 `HeuristicNoCertificate`，不宣称候选完备、收益因果真实性或运行授权。`local-no-intervention` 也不是 learning ledger 的 canonical abstain；若要相连，需要明确 owner adapter。已有代码在这一点上进行了必要的语义区分。

### 3.3 Canonical + verified：真实 registry/KG/evidence 接口上的 bundle greedy

canonical 枚举从 live registry 的 exact snapshot 与 compatible realizations 开始。同一 factor 有多个兼容 realization 时，先选 token 成本最低者，再按 ID 定序；最多 128 个 factor。定价会要求 completeness 与 evaluator evidence，按给定 Q32 费率扣 token、延时、干扰、downside、拥挤、隐私、不稳定和未来上下文成本。candidate 定价及 pair utility 的数值仍来自外部证据，不由这里估计。依据：[codex-rs/hepta-prompt-optimizer/src/canonical.rs:80](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-optimizer/src/canonical.rs#L80)，[codex-rs/hepta-prompt-optimizer/src/canonical.rs:331](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-optimizer/src/canonical.rs#L331)。

选择器实际读取 KG requires/conflicts/complements/substitutes 等关系。数值 pair edge 要求对应 evaluator evidence；requires 取传递闭包，允许一个正收益 bundle 携带负收益 prerequisite。随后按 bundle 新增净效用做确定性贪心，最多 16 个 factor。输出类型明确写 `GreedyPrerequisiteBundleV1` 与 `HeuristicNoCertificate`。这比 local shadow 的单因素先决条件处理更强，但仍没有全局最优保证。依据：[codex-rs/hepta-prompt-optimizer/src/canonical.rs:553](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-optimizer/src/canonical.rs#L553)。

verified 家族提供真正私有字段的 verified wrapper，防止调用者把普通 transport struct 直接当作已验证对象。它重算候选、定价、portfolio 的绑定；要求 generator/evaluator 控制者分离；绑定 objective、scope、trust epoch、graph generation 和最早有效期；exercise 前再次读 live registry 并核 trust/graph/state/model/expiry。上述是证据与生命周期管线的进展，无法替代外部收益估计器、CI 生产过程或 NDU 数学证明。依据：[codex-rs/hepta-prompt-optimizer/src/verified_types.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-optimizer/src/verified_types.rs)，[codex-rs/hepta-prompt-optimizer/src/verified_pipeline.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-optimizer/src/verified_pipeline.rs)，[codex-rs/hepta-prompt-optimizer/src/verified_validation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-optimizer/src/verified_validation.rs)。

exercise 的实质条件是当前已选 portfolio 的 expected utility 大于请求中给定的 wait value，并且绑定尚未过期或漂移。它没有自行估计 continuation value，也没有向未来状态递归求解最优停时。注册了多个 decision boundary，表示能够在哪些时点作决策；仅有这些边界枚举并不自动构成动态随机控制。依据：[codex-rs/hepta-prompt-optimizer/src/canonical.rs:876](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-optimizer/src/canonical.rs#L876)。

### 3.4 Resource portfolio：有真实协方差项的静态 0/1 子集问题

`select_resource_portfolio_shadow_v1` 接受最多 32 个 action、一对一对应的已定价 factor、risk profile 和 resource budget。资源向量有 tokens、latency、CPU、GPU、memory、IO 六维。profile 与 objective/state/model/candidate/pricing batch 精确绑定，所有 action pair 要有 covariance，缺项即拒绝；随后调用 `validate_priced` 核对定价值结构。依据：[codex-rs/hepta-prompt-optimizer/src/resource_portfolio.rs:320](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-optimizer/src/resource_portfolio.rs#L320)。

把每次 Q32 运算的定点舍入暂时省略成数学记号，该函数累加的目标形式是：

\[
J(S)=\sum_{i\in S}\left(p_i-\lambda_d d_i\right)
-\gamma\left(\sum_{i\in S}v_i+2\sum_{i<j,\ i,j\in S}c_{ij}\right).
\]

这里 `p_i` 是已经定价后的 expected utility，`d_i` 是给定 downside，`v_i` 是给定 variance，`c_{ij}` 是给定 covariance。选择变量只是 action 是否在集合 S 中；没有连续 portfolio weight、权重总和条件、生成状态随机微分方程或跨时间财富/剩余预算动态。输出的 covariance risk 按所选子集的对角项加两倍非对角项累计。依据：[codex-rs/hepta-prompt-optimizer/src/resource_portfolio.rs:454](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-optimizer/src/resource_portfolio.rs#L454)。

实际算法先以单体 `p_i - λ_d d_i - γ v_i` 排序，一次扫描。非正单体会先被跳过；对剩余动作，检查资源预算，然后计算与已选集合的两倍 covariance 惩罚。负相关 hedge 带来的组合改进不会使已经因单体非正而跳过的动作重新进入搜索。这是既定启发式的边界，不能由函数名中的 Merton 推出最优投资比例公式或 HJB 解。

三项科学接口还需要明确：

| 接口 | 当前源代码做到了什么 | 仍待提供的科学依据 |
|---|---|---|
| risk profile | variance 非负、covariance 绝对值上界、完整 pair 与来源标识 | 一个实际估计器及整体 covariance 正半定性/校准证据；当前 validator 未检查整体 PSD |
| downside 收费 | canonical pricing 可先扣一次 weighted downside，resource adapter 再按自己的权重扣 | 明确第二层是否是增量风险费；`IncrementalOnly` 注释仅解释 token/latency，不自动消除 downside 重复计入 |
| 最优性 | 确定性贪心与预算内子集 | 可比基线、同一目标下的小规模精确解差距或算法证书；不能把正常 return 作为全局最优证明 |

这些结论都来自静态源码，没有新跑 covariance 实验或求解任务。当前 adapter 仍适合做有限资源分配的 shadow 基线，接入训练或控制实验时应保留其准确名称和能力边界。

## 4. `policy.rs` 家族与 CI 语义差异

`policy.rs` 组织六个 include 文件，提供另一套 V1 registered receipt/audit 对象、候选枚举、八类费用分解、prerequisite closure 贪心与 exercise。它的 inline fixture 包含负 prerequisite 正 bundle、候选截断和单项 rejection 原因等。但当前 `lib.rs` 只声明 canonical、graph、local_shadow、resource_portfolio、verified，没有 `mod policy` 或对应 include。已读公共模块也没有把它接入。仓库 symbol discovery 的 `PromptCausalEstimateV1` 结果仅在该家族内；搜索只是辅助发现证据，直接结论以已读 crate 入口为准。依据：[codex-rs/hepta-prompt-optimizer/src/lib.rs:19](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-optimizer/src/lib.rs#L19)，[codex-rs/hepta-prompt-optimizer/src/policy.rs:33](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-optimizer/src/policy.rs#L33)。

因而，本批把这些文件记作“全文读过的实现类源码”，没有把其中 inline tests 算作已编译可执行的当前 crate 测试。是否保留这套兼容 API、接入公共 module，或合并进 canonical，应先明确它与已公开 canonical 同名类型之间的协议关系；直接加一个 module 声明不足以证明生产调用链已经完成。

还发现一个必须明确的数值语义差异：

- 可达的 canonical 定价将 expected utility 减去各项成本，但生成 `PromptConfidenceIntervalV1` 时复制输入证据的原始 lower/upper。输入验证检查的是原始 incremental utility 位于该区间中。依据：[codex-rs/hepta-prompt-optimizer/src/canonical.rs:389](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-optimizer/src/canonical.rs#L389)，[codex-rs/hepta-prompt-optimizer/src/canonical.rs:417](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-optimizer/src/canonical.rs#L417)。
- 未接入入口的 policy 定价则把 CI 两端与 expected utility 同步扣除相同确定性费用。依据：[codex-rs/hepta-prompt-optimizer/src/policy_enumeration_pricing.rs:396](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-optimizer/src/policy_enumeration_pricing.rs#L396)。

所以 canonical 输出的 interval 不能未经说明当作“净 expected utility 的置信区间”。如果合同预期的确是净效用 CI，应同步平移两端并增加非零成本用例；如果原意是 gross utility CI，则应在类型或文档里明确区别。由于当前公开类型没有充分的语义注释，本批保留为需 owner 决策的问题，没有擅自变更科学定义。现有 canonical/verified fixture 未覆盖这一非零费用的 CI 对齐情形。

## 5. 默认 App Server → extension → Core 的真实接线

### 5.1 默认值与显式嵌入能力

`run_main` 创建默认 `AppServerRuntimeOptions`。默认 CognitiveRuntime 为 Absent、production mutation 无、qualification writer 无、prompt runtime host 无。显式嵌入参数可以把 host 传给 MessageProcessor，再由 HeptaExtensionBindings 生成 thread extensions。源码没有根据环境变量隐式推断这项所有权。旧 local lifecycle 自动回调开关即使伴随 qualification policy 也会被入口拒绝。依据：[codex-rs/app-server/src/lib.rs:490](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server/src/lib.rs#L490)，[codex-rs/app-server/src/lib.rs:664](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server/src/lib.rs#L664)，[codex-rs/app-server/src/lib.rs:1511](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server/src/lib.rs#L1511)。

因此要区分三个问题：普通 App Server 能实际调用外部模型；Hepta 嵌入 host 能为指定 turn 贡献已准备 prompt；默认普通启动并不会自动运行 registry 枚举、NDU 定价、组合选择或模型训练。

### 5.2 Prompt extension 的实际请求绑定

prompt extension 的 install 同时注册 ContextContributor 与 ModelProviderPolicyContributor。每个 turn 的 host preparation 用 OnceCell 固定 Ready/None/Failure；已准备 attachment 限定为 DeveloperInstruction、最多 128 个 fragment、每个最多 64KiB、总计最多 1MiB。contribute 生成实际 developer policy context，并设置 injected 状态。物理 Turn/generate begin 核 thread、turn store、目标 model、期限与注入状态；先等待 host dispatch 记录，再允许 Core 获得 lease。依据：[codex-rs/ext/hepta-prompt/src/lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/hepta-prompt/src/lib.rs)。

真实绑定使用 `ModelProviderPolicyInput.wire_semantic_sha256`。这不是上一批新 final proof 的逐字 provider request、segment/token range 和 exact tokenizer 结果。该扩展的终态记录还设置 observed token positions 为 None、truncation observed 为 false；这些字段不能被解释成已测量的无截断证据。依据：[codex-rs/ext/hepta-prompt/src/lib.rs:632](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/hepta-prompt/src/lib.rs#L632)，[codex-rs/ext/hepta-prompt/src/lib.rs:762](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/hepta-prompt/src/lib.rs#L762)。

### 5.3 Core policy 确实控制物理发送与终态

Core 的 request builder、HTTP/WS 发送、重试/认证刷新、ephemeral reference 物化和 policy admission 在 client 中有真实调用路径。policy activation 固定；每次物理 attempt 有独立 ID，logical request ID 可跨尝试关联。多个 contributor 按顺序 begin；后续阻止或失败时，已取得的 lease 会以 NotDispatched 清理。detached supervisor 接住调用方取消或 drop 的生命周期；无法判定的发送状态保留 Indeterminate。Completed 交付需等待 terminal lease 确认，确认失败不会继续冒充正常 Completed。依据：[codex-rs/core/src/client.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/client.rs)，[codex-rs/core/src/model_provider_policy/lifecycle.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/model_provider_policy/lifecycle.rs)，[codex-rs/core/src/model_provider_policy/attempt_owner.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/model_provider_policy/attempt_owner.rs)，[codex-rs/core/src/model_provider_policy/response_terminal.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/model_provider_policy/response_terminal.rs)。

ephemeral input 的 resolver 只作用于满足指定边界的本地 governed Turn。它要求单一 claimant、固定 attempt/base/thread/turn/source 和内容身份，生成 quoted untrusted reference；token 数使用 resolver 给出的声明值进行额度检查，并非在这一层对最终 wrapper 重新精确 tokenize。final-use guard 在发送边界再次检查。这种物化与准入是实质工程能力，但不是 raw image/audio/video encoder。依据：[codex-rs/core/src/model_provider_policy/ephemeral_input.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/model_provider_policy/ephemeral_input.rs)，[codex-rs/core/src/client.rs:1955](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/client.rs#L1955)。

### 5.4 Encoded-body observer：存在的低层能力与尚未闭合的默认安装

Core 在 `ModelClientSession` 上有公开 setter；observer 装入后要求 admitted provider policy，并禁用该 turn 的 WebSocket 请求路径，改走有确切编码边界的 HTTP。它还接收流终态和放弃通知。新 session 的字段初值是 None。上述从完整 client 3,979 行读取得到，不能遗漏。依据：[codex-rs/core/src/client.rs:694](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/client.rs#L694)，[codex-rs/core/src/client.rs:1591](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/client.rs#L1591)，[codex-rs/core/src/client.rs:2116](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/client.rs#L2116)，[codex-rs/core/src/client.rs:2749](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/client.rs#L2749)。

本批的默认 AppServer/options/extension 文件没有安装该 setter，也没有构造 `ProviderFinalRequestProofV2`。symbol search 当前只找到 setter 定义，但这不能单独代替全仓调用图。下一批应继续读 codex-api observer/HTTP encoding 实现与具体 session owner，确定最终 bytes 是否确实被 observer 冻结、拒绝如何中断发送、以及哪个 owner 负责把 context compiler 的 proof 绑定到 actual request。未读部分不能用本批源码覆盖数声称已关闭。

Core 还能处理 ResponseItem 的图像内容元数据和外部 realtime/memory API 请求；这证明 provider 传输可以带相关结构。它不证明项目已有本地四模态 encoder、对齐 latent、共享生成动力学或训练权重回写。依据：[codex-rs/core/src/client_common.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/client_common.rs)，[codex-rs/core/src/client.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/client.rs)。

## 6. Registry 是真实字节 owner；窄修复已准备但尚未验证

registry 分开管理 factor semantic metadata、完整 realization binding、实际 payload bytes、supersession 和 lifecycle events。正常 admission/realization/retire/revoke 走 final-use authority，调用既有签名库及授权消费接口；普通便利 mutation 大多是 pub(crate) 或仅 cfg(test)。dereference 核 live exact snapshot、完整 model tuple、factor/realization 有效性、expiry 与 payload 字节身份，返回给 consumer 的是实际已登记字节。依据：[codex-rs/hepta-prompt-registry/src/lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-registry/src/lib.rs)，[codex-rs/hepta-prompt-registry/src/admission.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-registry/src/admission.rs)，[codex-rs/hepta-prompt-registry/src/delivery.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-registry/src/delivery.rs)。

DurablePromptRegistry 对 clone 执行变更，先写新 payload extent 并同步，再发布 atomic metadata；只有持久化成功才替换进程内 authoritative image。rename 后目录同步失败会标记 poisoned，拒绝继续提供 authoritative 读写，要求重开后恢复。V1 缺 payload 的 realization 迁移为 inactive；V3 读取被 manifest 选中的全部 payload 并验证生命周期后，才裁掉未选中的尾部。旧已提交、已撤销 payload 不被当成垃圾删除。依据：[codex-rs/hepta-prompt-registry/src/durable.rs:406](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-registry/src/durable.rs#L406)，[codex-rs/hepta-prompt-registry/src/durable.rs:1313](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-registry/src/durable.rs#L1313)，[codex-rs/hepta-prompt-registry/src/durable_payloads.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-registry/src/durable_payloads.rs)。

这些实现解决了 prompt artifact 的字节和 lifecycle 持久化，尚不能当作神经网络训练 checkpoint 的 gradient/optimizer state 写回。模型 tuple、tokenizer digest 和 token cost 在该层是已登记身份与成本元数据；registry 不计算 tokenizer、不执行 encoder、不训练 gain 模型。

### 修复提案：完整 profile 的登记/恢复一致性

登记的 `same_profile` 包含 factor、model ID、model version、model digest、tokenizer、template、tools、context、locale、role。restore 的 active-profile 唯一键只省略 model ID 和 version。因此两个仅模型 ID 或版本不同的 realization 可以正常登记，重开时却被当成重复 profile 拒绝。这里是合法状态跨重启的一致性问题。依据：[codex-rs/hepta-prompt-registry/src/v2.rs:490](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-registry/src/v2.rs#L490)，[codex-rs/hepta-prompt-registry/src/durable.rs:1024](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-registry/src/durable.rs#L1024)。

已准备以下独立文件：

- `PROFILE_REOPEN_CONSISTENCY_PROPOSAL.patch`：一个文件、两个 hunk。生产逻辑只增加 model ID 和 version 到 restore 唯一键。
- `proposal/codex-rs/hepta-prompt-registry/src/durable.rs`：完整拟议文件。
- `PROFILE_REOPEN_PROPOSAL.md`：原因、行为与测试边界。
- `PROPOSAL_SOURCE_IDENTITIES.json`：preimage 与 proposed 的完整身份。

拟议 regression 从正常登记流程建立三个 active realization：base、只改 model ID、只改 version；另检查同一完整 profile 仍被拒绝。关闭、重开后逐 tuple 查兼容列表并 dereference exact payload。它能够区分登记成功与恢复成功，未执行这一 test。原始 source blob 为 `a7cae3ecdab8cc78032e20401f57fbf02a02a9f5`，拟议 source blob 为 `73b095175177695c17facdeef74bb628e1af954b`，拟议文件 114,412 字节、2,978 行，SHA-256 `a7c3128cf3deb0fc3bf4843a3612361309b5fc68072c036c97fd8fd96040e2b1`。这些是文本身份检查，不是 Rust 编译或测试通过证明。

## 7. 对原始全模态训练/推理目标的含义

本批支持将现有工程分成三个可以连接的组成部分：注册与交付 prompt artifact 的 owner；对给定 factor/action 价值作资源约束组合选择的 controller 基线；实际 provider 物理请求上的 policy/terminal 管线。它们为可复核实验提供了基础，但原目标还需要单独实现并验证以下连接。

| 原目标中的组成 | 本批确认的现有对象 | 具体尚未闭合的连接 |
|---|---|---|
| raw text/audio/image/video → encoder 初值 | provider 内容结构、registry payload、context fragment | 模态 decoder/encoder 权重、shape/mask/time 对齐、共享 latent 的实际调用和样本证据 |
| 初值 → forward generation process | 外部 provider request/stream | 被控制的生成状态、动作对 drift/noise/decoder 的作用、全轨迹数据与可微或可训练接口 |
| NDU 动态目标 | caller utility/downside/CI/wait value；命名为 NDU/Merton 的 shadow adapter | 效用定义、递归/时间一致性、continuation value 估计和科学 gate 的实际 producer |
| optimal output portfolio | 离散 prompt/action greedy 子集 | 输出通道如何分配、连续权重或离散动作约束、跨时间预算、优化证书或受控近似差距 |
| 训练升级 | 外部 signed evidence 与 registered artifact | encoder/controller/critic/decoder 梯度、optimizer state、训练后权重 artifact、重载后相同模型路径 |
| 生产实际生效 | 显式 host 与实际 Core lease | 默认/选择入口、final exact request proof 的安装与消费、真实 multimodal final output |

以上属于源码揭示的工程接口差距。没有在本批执行新科学任务，也没有通过重命名现有字段把这些差距关闭。后续实现应保持目标清晰：首先把一个实际模态的 encoder latent、可控生成 rollout、效用估计和 checkpoint 重载接在同一个可复核闭环，再逐步扩展模态与动态组合控制。已有 greedy adapter 可保留作基线，实验的 baseline 与 candidate 应使用同一目标、预算与数据边界。

HIA 若用于统一表达 state/action/resource/effect/receipt 合同、静态 shape 与 owner 约束，会有工程价值。当前本批实际可达代码使用 Rust、固定点数与显式 owner 类型，未提供 HIA 生成真实 encoder 或 NDU solver 的证据。因此 HIA 的采用应以能生成或约束这些实际调用为验收条件，不能仅以新增语法/协议类型代替模型与求解过程。

## 8. 测试证据、历史与下一批

本批全文读了 8 个独立 test 类文件及多个实现文件中的 inline fixture，没有执行它们。Core 流测试能表达 lease ACK 先于 Completed、取消/EOF/失败时保留正确终态；其中 observer 为 None。prompt extension fixture 手动调用 contributor 与 policy begin/finish，不能视作真实 provider 网络的完整端到端验证。canonical/verified/resource 的 toy utility、registry fixture 和 authority fixture 也不能充当实际模型收益/OPE 数据。依据：[codex-rs/core/src/client_provider_policy_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/client_provider_policy_tests.rs)，[codex-rs/ext/hepta-prompt/src/lib_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/ext/hepta-prompt/src/lib_tests.rs)，[codex-rs/hepta-prompt-optimizer/src/canonical_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-optimizer/src/canonical_tests.rs)，[codex-rs/hepta-prompt-optimizer/src/verified_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-prompt-optimizer/src/verified_tests.rs)。

保留的非科学执行历史包括：一次读请求在 dispatch 前被消息中断；一次 app-server 501–1000 行输出在上下文边界截断，之后按较小块完整重读；一次 `source` / `sources` 目录拼写导致读取退出 2，随后在正确路径重读；一次 metadata/行号查询 wrapper 的 JavaScript 语法错误，发生在任何 tool dispatch 之前，之后正常重发；一次报告读回在上下文边界截断，之后按四个小块完整重读。所有对应事件在 HISTORY 中保留；没有把截断或错误响应计入源码或报告阅读完成。

下一批优先继续 final encoded-body observer/API/session owner 的真实安装路径，以及仍未完成的训练/encoder producer 路径。选集须从本批 494 个已读路径之外冻结，继续按源码全文而非 symbol 搜索累计覆盖。只有实际修复被主线程应用并通过所需验证，或科学输入/正常终态/输出证据完整后，才能更新对应 blocker 为 closed。
