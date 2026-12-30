# 生产 owner 到 cell 消费：固定模型身份边界

## 基线与本次范围

基线固定为 `db72253410bd6a678259e3ae6725561383e39f15`。ROG 新建隔离 checkout 后核对 HEAD 与干净工作树；没有使用或改动其他人的服务、生产数据和工作树。本次完整审读 20 个文件，对另外 16 个文件审读列出的接口或代码块，并对整个 `codex-rs` 搜索 `CellUpdatePortV1`、`propose_cell_update` 和生产 invocation provider 的出现位置。它不是全仓逐行复审。逐文件基 blob、SHA-256、覆盖行段见 [SOURCE_COVERAGE.json](SOURCE_COVERAGE.json)，原始检索命令和输出见 [SOURCE_SEARCH.json](SOURCE_SEARCH.json)。

本轮的最小实现是为已有真实 terminal resident owner 新增 **PredictBound**：按调用方要求的完整模型身份消费已发布、实际加载的模型，并返回实际身份与原预测。它不创建数据、签名人、owner、选择权或权重安装能力，也没有声称通用 CellUpdatePort 或普通七族 provider 已接通。

## 已有的真实链路

| 边界 | 固定基线中的执行路径 | 已有能力和实际限制 |
|---|---|---|
| 真实学习 owner | `shared_terminal_runtime.rs:129–218, 247–362` | Runtime 与生产 IntuitionPolicyLearningSink 共用唯一 LedgerWriter；真实 Fleet/就绪与代际门仍生效。 |
| 训练数据冻结 | `owner_terminal.rs:77–205` | 从当前 owner 记录核对原 Decision、终端 Outcome、单位、时间、水位与完整训练集；不接收训练者随意填写的 target。 |
| Replay 来源 | `shared_terminal_bound_training.rs:95–138` | 原 Generator 独立提供 Decision/Replay 关系签名；数据和授权重新核验。 |
| 训练 | `owner_terminal.rs:208–224` | 窄的固定状态动作价值表，数值为 FixedQ32；不等同 Q24 稀疏 cell 权重、完整 HCSN stem 或因果改进证明。 |
| 发布、加载 | `shared_terminal_cell.rs` 与 `shared_terminal_publication.rs:68–230` | 真实 artifact owner 的 V2 manifest、当前 registry、原字节载荷和发布 ACK；发布不赋选择或效果权。 |
| 当前预测 | `shared_terminal_runtime.rs:440–469` | owner 保管 resident bytes；当前 Replay、Ledger、registry 失效则拒绝并丢弃 resident，克隆 opaque handle 无法恢复。 |
| 跨 owner 复用 | `cross_owner_terminal.rs` 与 `cross_owner_terminal_preview.rs` | 保留原训练来源，另验接收方 grant、独立评价和选择；输出仍为 DENY_ALL preview。 |
| 参数 plasticity | `plasticity_owner_evidence.rs:39–535`、`plasticity_host.rs:646–762` | 已有真实 dataset、artifact policy、NDU projection journal 和 anchored SparseJournal eligibility 适配；不是“只有假 owner”。 |
| 参数提案持久化 | `plasticity_product.rs:377–679` | 完整 Generator/Observer/Evaluator 验证、独立评价、提案 registry 和外部 rollback anchor；结果是 delta 提案，不是可加载模型字节。 |

此前 handoff 回合曾执行 279 个 crate 测试。该历史回执保持原样；本轮在独立 db722 checkout 上重新执行整个 crate 的 280 个测试，包含既有 owner 回归和本次新增的一项两代身份消费回归。本轮结果和历史结果分开保存，不把历史 279 项重复计为本轮新增覆盖。

## 本次实际闭合的消费边界

旧 `SharedTerminalRuntimeModelV1` 是只绑定 runtime/slot 的 opaque handle。旧 `Predict` 返回的 `TabularOperatorPredictionV1` 有 artifact_id、数值和证据，但没有完整 generation、payload、dataset 和 profile 身份。调用方即使期望新版本，也没有在这次预测请求中表达完整预期的接口。

新增 `SharedTerminalModelPinV1` 包含九个比较项：artifact ID，payload digest，artifact digest，objective digest，dataset digest，sensor-core digest，training-profile digest，generation，Replay source-use digest。它复用原 `TabularPayloadPinV1`，没有重新定义载荷编码或学习算法。

新增路径按以下顺序执行：

1. 原 runtime admission 门通过后，从原 owner 取出实际 resident。另一 runtime 的 slot 仍拒绝。
2. 从已发布 candidate 提取完整实际 pin，与调用方 expected 做全等比较。
3. 不匹配时关闭 model cache，销毁 resident；没有旧代或其他 slot 的替代路径。
4. 匹配时调用原 `predict_with_ledger_check`：当前来源、训练集、registry、manifest 有效性检查仍执行。
5. 原停止/代际检查继续生效，成功后才重新保留 resident 并返回 `SharedTerminalBoundPredictionV1`。

新请求/回复是 process-local typed API，没有新 wire protocol。旧 Predict 保持原行为；只有显式 PredictBound 的调用获得此次额外比较。pin 本身不是独立选择证明，调用方仍须通过自己的既有准入边界得到 expected。本增量没有验证或签发新的选择证书，不赋 FinalUse、安装或生产效果权。

## 回归覆盖

新回归使用已有真实 Fleet、Memory、Learning Ledger、artifact owner 和独立测试签名人构建链路。身份和内容为显式测试 fixture，不是用户生产数据。它先训练、发布、加载第 1 代，再对同一冻结 owner 数据训练并实际发布第 2 代，保留相邻 predecessor 与独立签名 registry head。

同一记录重训使数值保持一致；该设计用于检验版本身份与实际字节消费，**不宣称学习质量提高**。回归检查两个版本的正确绑定结果，并逐一替换九个字段；每次错误均拒绝，随后以正确 pin 重试同一旧 handle 也被判定 resident 已不存在。为测试下一种替换，必须通过原 owner 的历史 ACK 和真实只读文件重新加载。原接口、跨 runtime 拒绝和来源撤销检查仍保留。

本轮实际执行 `just test -p codex-hepta-agentd --lib`，**280/280 通过、0 跳过**，nextest 用时 24.221 秒。增加观察输出后只定向重跑新增回归，**1/1 通过**，另 279 项由显式过滤器排除；这是同一回归的再次执行，不是另外新增 1 项覆盖。原始 nextest 日志包含 19 条结构化记录：第 1 代预测 1 条、第 2 代预测 9 条、九个字段各自拒绝 9 条。提取结果和原日志摘要见 [BOUND_OBSERVATIONS.json](BOUND_OBSERVATIONS.json)。

两代实际输出均为 `value_raw_q32 = 4294967296`，输出身份分别为 `native-trained-terminal`（generation 1）与 `native-trained-terminal-next`（generation 2）；payload/artifact digest 也不同。所有记录保留 `synthetic=true` 和 `authority_grants_any=false`。错误 pin 后的正确 pin 重试得到 `model is not resident`，这证明该 opaque handle 已不能访问原 slot/cache；不声称物理内存擦除。错误标签在测试断言实际返回枚举之后打印，未将标签文本冒充原始异常序列化。

本轮命令、stdout/stderr、源码摘要、退出码与结果见 [VALIDATION_SUMMARY.json](VALIDATION_SUMMARY.json)。两次测试分别保留各自精确 `TESTED_SOURCE.zip`，历史回执未改。随后按 AGENTS 执行 `just fix -p codex-hepta-agentd --lib` 与 `just fmt`，均返回 0；fix 没有改变本次七个文件，另两行无关 compaction 自动建议按原始 base blob 恢复。fmt 仅对 imports/exports 排序及折行；完整差异保留在 [post_test_format.patch](validation/fmt/post_test_format.patch)。依照 AGENTS，没有在 fix/fmt 后再运行测试，因此不能把测试回执中的旧源码 SHA 替换成最终 SHA。最终增量为 7 个文件、440 行新增、20 行删除，`git diff --check` 通过。

## 仍然缺失的通用更新和普通产品材料

整个 `codex-rs` 的实际符号检索只找到三个测试 CellUpdatePortV1 实现；生产 `propose_cell_update` 没有已安装 learner。新 PredictBound 没有改变这一事实。以下映射不能用非零摘要或默认值替代：

| 所需材料/合同 | 已有最接近的数据 | 真实缺口 |
|---|---|---|
| 精确基 bundle 与下一代原生 bundle | CellDefinitionV1 / NeuronRuntimeConfigV1 的 manifest、weights、encoder、native config、calibration、resource pins | terminal 表与 ParameterProposalV2 都没有完成这些原生字节的 materialization 和资格绑定。 |
| trainable mask / 参数地址 | ParameterDeltaV2 的 layer_id、parameter_id；CellHeadV1 的 Q24 行列 | 缺少权威参数布局/单位/舍入映射。不能把层内 ID 随意压成单个 StableId，也不能把 Q32 delta 直接当 Q24 权重。 |
| source_frontier、dataset、credit profile | 真实 DatasetSnapshotReceiptV3、Replay use、NDU/eligibility/broadcast/update-rule 证据 | 各自属于不同语义域，尚无把它们绑定到同一 Cell scope/frontier/训练目标的生产合同。 |
| candidate_artifact_digest | proposal_digest、composition_digest、terminal artifact_digest | 提案摘要不能冒充已生成并校验的模型载荷摘要。需要真实候选字节和原生加载器。 |
| executed_steps、elapsed_micros、peak_working_bytes | 现有 learner 统计/提案记录 | 现有结果没有通用 CellUpdate 规定的完整真实工作预算回执。不能填零、用 delta 个数冒充执行步数或把声明容量当实测峰值。 |
| 独立评价与采用 | 已有独立评价、selection/registry 边界 | 必须评价实际候选字节，并经已有 owner 完成采用/撤销/恢复；不能由 adapter 自行创建签名或改 selected pointer。 |
| 普通 invocation provider | db722 已完成认证 ObjectiveMaterial handoff | 当前仅测试 provider 实现。utility、neural、prompt、intuition、context、evaluation 的真实输入仍需要所属 owner 供应。 |
| 普通下一请求的 cell 消费 | `intelligence_product.rs:215–230, 413–438` | 仍接收 SparseConfig/SparseTick/可选 SparseCheckpoint 并直接 sparse_tick；本次 terminal 专用请求未替换该主路径。 |

可继续的最小“通用参数更新”工作应从一份真实已发布、布局明确的单 cell 基模型及其 owner 批准的参数地址/数值语义开始，再接原有 Generator/Observer/Evaluator 与 artifact owner。首先实现有类型的、纯 immutable 候选字节构造和预算记录，再验证新代际实际加载；这一阶段不需要增加采用权，也不应先写一个返回常量字段的 CellUpdatePort 实现来制造完成表象。

## 审计证据与声明边界

本次源码变更只在独立 workspace 编写；精确 base blob 与最终 patch/源码 SHA 均单列。新建文档、检索回执和本轮测试回执不覆盖历史证据。此报告不宣称全仓所有代码已审、七族已进入普通生产、权重学习优势、所有 blocker 闭合或严格 RSI 实现。
