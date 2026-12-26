# Stage C：保留输入预约祖先的 Decision V3 独立源码审查

## 结论与范围

在下述冻结字节和“纯 Ledger core”范围内，未发现 P0、P1 或阻止进入有界原生资格阶段的功能问题。本次是独立只读审查，没有编译、运行 Rust 测试、修改候选 Rust 或占用共享 target。五个新增测试目前仅经静态检查，不能把本报告当作测试通过回执。

候选仓库为 `/tmp/hepta-reserved-decision-core-5362-v1`，本地父提交为 `fa8ce7204f68378a1c20375e3b018d3cb14826fe`，父树为 `16d8ade9cdbd4491037d5c4032951f078989b75c`。这个父树含 Stage B 尚未编译的草稿；它不是已发布或已资格化父版本。审查身份为 `qualification/reserved_decision_core_stage_c_20261204_5362/DRAFT_SOURCE_MANIFEST.json`，SHA-256 `ead71452dec96c8cc5329524e89b24371f10edea9d347bf917c435875bdc0870`。

逐项复核了清单的 14 个文件：13 个 Rust 源码和 README，内容长度、SHA-256 和 0644 模式均吻合。实际 Rust 差异集合恰为 9 个 tracked 文件和 4 个新增文件，没有清单外 Rust 修改。完整身份记录见同目录 `SOURCE_REVIEW.json`。

## 旧格式与新域

检查了全部 tracked diff、四个新模块，以及其依赖的原有验证、索引、活动投影、持久化和消费者代码。额外执行了只读的源码等价检查：

1. 从当前 `ledger.rs` 的 `enum EventKind` 起，去除唯一的新枚举项、tag 11 映射、新 event-kind 分支和新编码调用后，整个余下尾段与父版本逐字相同。这同时覆盖旧 tag 0–10 分配、旧事件字段编码和所有尾部编码 helper。
2. 从当前 `durable_codec.rs` 去除新 module 声明及 tag 11 分支后，完整文件与父版本逐字相同。
3. 从 `model.rs` 去除新 variant 和其 record-id 分支后，完整文件与父版本逐字相同；`checkpoint.rs` 去除 tag 11 后也全文件相同。

上述检查证明的是源码和旧分支等价，没有运行跨版本字节测试。静态检查结果封存在 `STATIC_ENCODING_EQUIVALENCE.json`。

V3 的外层事件始终使用新 tag 11。内嵌 tag 7 仅复用完整 V2 字段表示，不复用旧 V2 签名含义；新记录把原预约引用、上下文摘要、三个输出承诺和根信任分发版本继续编码在外层。现有注释明确要求未来独立 V3 签名域，因此没有将内部 `AuthenticatedDecisionRecordV2` 的公开结构误称为已经验证过的旧签名。

## 原预约、永久 episode 与撤销

`validate_reserved_decision` 首先验证新结构，再复用原认证决策的字段验证。该 helper 保留候选集合、abstain、所选候选、非零 propensity、authority epoch 和永久 `decisions` 索引的检查；旧 V2 入口仍在调用它之前拒绝已预约 episode。此次提取没有绕过原来的永久占位。

随后查找同一 episode 的原始历史预约，要求该预约当前活动，并逐项比对 record ID、sequence、event digest、chain digest、完整 input context digest，以及 snapshot、objective、policy、Generator、Controller、证书链、公钥、scope、Generator authority epoch、根信任 distribution digest 和 generation。它定位的是原账本中的精确祖先，不要求原预约始终是最新头；其他 episode 在 worker 期间合法追加记录不会破坏祖先关系。

上下文摘要调用现有结构验证和共同的 `encode_context`，覆盖完整原上下文。它没有把 canonical RunStart authority epoch 与 Learning Generator authority epoch 强行相等，也没有将 scope 摘要升级为真实权限。

新 `DecisionIndex.reservation_id` 仅对 V3 为 `Some`；旧 V1/V2 为 `None`。共同活动判定同时检查决策自身与原预约是否被撤销。检查点使用同一活动投影，因此原预约撤销后 V3 的 tag 11 索引项失活。永久预约和决策索引均不因撤销删除；换 record ID 不能重新占用同一 episode。

原 `prepare` 在规范化并核对相同 record ID 的精确事件后，可返回历史幂等结果。撤销后对此原事件的精确重放仍然返回历史事实，这没有重新执行当前授权或铸造 worker 权限。`historical_reserved_decision` 同样只借用原记录，无执行或续权作用。

## 冷编码和恶意嵌套

新 decoder 先读取有界的内嵌长度，同时检查 `MAX_EVENT` 和剩余输入长度，然后要求内嵌内容具有原 domain 与精确 tag 7，才调用共同 decoder。这个检查发生在递归调用前；攻击者不能通过嵌套 tag 11 构造递归调用栈。

内层沿用原 decoder 的完整消费规则；外层继续检查尾随字节。新字段按固定顺序读取，ID 和摘要使用原 bounded reader。合法事件在编码前走原候选限制和新结构验证；新 `u32` 长度表示没有为未经限制的任意输入开公开旁路。

这证明的是记录内容和历史链的一致性。冷解码不核验物理训练、实际 worker 执行、原始请求真实性或新的 Generator 签名。当前 README 和类型文档正确保留了这些边界。

## 旧消费者覆盖与拒绝范围

| 消费路径 | 当前行为与审查结论 |
| --- | --- |
| 原 V1/V2 决策追加 | 永久预约检查仍先于旧字段处理，不能用旧决策替代已经预约的 episode。 |
| Outcome、AuthenticatedOutcome、Credit、CreditBatch、PromptDelivery | 共用 `decision_for_episode` 的活动和 profile 检查；活动 V3 返回 `ReservedDecisionProfileRequired`，不会丢掉祖先后继续旧流程。 |
| Production `find_authenticated_decision` | 经 `active_authenticated_decision` 明确拒绝活动 V3；撤销后的 V3 不返回活动决策。 |
| Production `verify_active_decision_binding` | 只承认 `AuthenticatedDecisionV2`，V3 不能通过该旧 binding。 |
| 新 canonical dataset freeze | 同 objective 存在活动 V3 时先明确拒绝，不会靠另一个 V2 episode 的存在静默忽略它。不同 objective 的 V3 不会阻断原 objective 的合法投影。 |
| 既有冻结 dataset receipt 的只读重验证 | 原逻辑继续核对 receipt 自身和每个被冻结原事件的活动状态；无关新增 V3 不会自动使既有 V2 receipt 失效。这个保留行为不等于允许把 V3 转成旧训练行。 |
| `LearningEpisodeV1` | 仅选择活动 V2；V3 episode 不能表示成该旧协议，没有先抽出内层 V2 再丢弃预约。 |
| Agentd Decision Replay | 新 variant 有显式错误分支，拒绝缺少完整预约 source relation 的 V3。它没有新增 Memory 授权路径。 |
| 旧 ACK-only 恢复 | 原支持列表只接受 V2 Decision / Outcome；V3 落入 `UnsupportedOriginalEventKind`，没有隐式恢复权限。 |
| Unlearning 旧 profile | 原预约和新 V3 不能作为旧 unlearning target；普通撤销仍可作用于原预约或 V3。 |

同时查阅了未改动的 Agentd terminal-cell、Bellman owner-terminal、retrieval bridge、journal、shadow 和协议消费者。Bellman 的既有通用 source 遍历可保留额外来源事实，但只从 V2 Decision/Outcome 构造训练行；它不会把 V3 的内部字段视为 V2。生产 dataset 投影与 Agentd Replay 的新拒绝门是明确的。因此不应把“旧消费者拒绝 V3 训练语义”泛化成“所有通用只读记录查询都禁止看见 V3”。

完整 Git 树的 `LedgerEvent` 使用点也做了范围核对。`objective_ingress.rs` 中早已过期的枚举 match 不属于当前 `lib.rs` 引入的模块；实际编译入口是 `objective_runtime`，没有把这个历史文件误报为本次新编译缺口。

## 五个新增测试的鉴别性与编译静态检查

逐项阅读五个测试及其父模块的真实 fixture、imports、依赖和 private helper 可见性：

- 非最新头祖先的成功追加，候选顺序规范化后的精确重放，以及撤销后冷恢复、永久 episode 占位和 tag 11 检查点活动位；成功路径给后续拒绝测试提供可达性依据。
- 21 类祖先、身份、信任或承诺替换，缺失和撤销原预约，均检查失败且 snapshot 不变。三个输出摘要在本层仅检查结构承诺，测试也明确没有假称其来自真实 worker。
- 同 objective 同时存在 V2 与 V3 时，旧 canonical dataset、旧 Outcome 和 LearningEpisode 不得丢弃 V3 祖先；这是针对混合来源的拒绝测试。
- 新事件往返、所有严格前缀、伪最大长度、错误或递归 tag、尾随数据，覆盖新解码边界。
- 实际 `DurableLedger` 文件创建、独立 inspect、关闭后 recover、精确历史重放，以及文件字节不变；不是只对内存枚举进行往返。

新测试作为 `input_reservation_tests` 的 child module，沿用其私有 fixture。显式 `pretty_assertions::assert_eq` 所在 Ledger 包已有对应依赖；没有重现 Agentd 无该依赖的旧导入失败。新 helper 的父子模块可见性、全部 `DecisionIndex` 初始化、新 enum 的实际编译消费者分支和 fixture 类型使用均未发现静态编译阻断。最终仍以实际编译和原包门禁为准。

本组测试没有直接运行真实 Agentd Memory Replay 对 tag 11 的拒绝，也没有生产 V3 signer、私有首次 ACK 或 worker completion 的实验。后续产品切片需要针对这些实际入口独立资格；不能用五个 Ledger 测试替代。

## 剩余边界与进入原生资格的条件

目前的公开 V3 数据结构可 Clone，三个输出摘要可由调用方断言，core 中的认证摘要也只是记录内容；这些都没有被本切片当成真实签名或执行权。后续必须接入私有首次 RunStart/capture ACK、实际 worker 入口的 currentness 和 deadline、内部生成的 completion、新 V3 后置签名及同一真实 writer 提交。超时或 UNKNOWN 不得重新铸造这些事实。

建议保持当前 13 源冻结，先将最终 B 资格源码精确映射进 C 的新输入身份，再运行有界原生门禁。格式化或 Clippy 若改变源码，应按真实差异复核，而不是让本静态报告自动覆盖未来字节。未发现需要当前修改 Rust 才能继续的阻断项。
