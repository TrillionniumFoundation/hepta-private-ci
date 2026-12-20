# 可选 SealObserved 接口契约：实际候选、提交与恢复

本文件是接口设计，当前没有启用新的生产执行路径。保留现有 V1 `Emit` 结构合约；新增 action 的语义必须由显式 opt-in profile/version 选择。

## 1. 两个范围不可混写

`CompleteLocalCandidate` 只把已有的、已持久保存的候选标为本任务的终端选择，并把同一 bytes 交回调用者。它不再访问模型，也不等同于把数据发到新的外部目的地。

若用户流程还需要写文件、提交工件或发送外部结果，另有 `PublishCandidate`，必须由对应 owner 的真实发布能力完成。已成功的模型推理、历史 `ObservedReady`、candidate digest 和数学上的最优动作都不自动授予这个外部效果的权限。可以先实现内部完成，再接既有发布 owner，但收据必须明确二者哪一项已发生。

## 2. owner 创建的不可替换候选引用

候选引用应由 owner 从自己的 durable 模型 observation 生成，而不是接受请求者自行选择的 bytes/hash 对。引用至少绑定：

- task、session、profile/validator、worker generation 和生成模型的固定身份；
- 原始 native request ID、record revision、实际 terminal correlation 与 output digest；
- immutable candidate bytes 的长度/存储版本，以及被评估时的内容状态/critic 版本；
- 产生该候选的决策版本、当前允许 seal 的候选身份和预算状态。

创建引用时检查原观察确实 successful/terminal、属于当前任务、其 bytes 重新求 digest 一致，并且 task validator 的内容检查是针对同一 bytes。未完成、取消、indeterminate 或只有 provider 成功而无既定 owner 证据的观察不能变成可封存候选。通用 worker 的 observation digest 可能描述特征状态，不应假设它必然等于 output digest。

## 3. 决策与执行

一个单独的 `SealObserved` 决策必须包含将要封存的 candidate ref、精确 before snapshot 和 modeled serialization cost。它只能在内容状态允许完成、预算足够且 solver 选择该动作时准备。不得为同名 Emit 悄悄删除原模型调用。

建议的逻辑接口为：

```text
prepare_candidate_completion(current_snapshot, selected_candidate)
    -> OwnerPreparedCandidateCompletion
commit_candidate_completion(prepared, actual_local_storage_observation)
    -> DurableCandidateCompletionReceipt
read_candidate_completion(original_operation_id)
    -> absent | prepared | committed(original_receipt) | indeterminate
```

这些名称是契约，不是当前已存在的 Rust API。prepared 由 owner 创建，绑定原候选、操作 ID、预计费用、当前配置/代次和同一 journal predecessor；不能由 wire caller 构造。若涉及实际外部发布，准备和提交之间还要走对应 sink 的最终许可与效果观察；需要保留无法判定是否已发布的状态。

## 4. 持久化与幂等性

在 owner 的独占 journal 或兼容的专用 journal 中，用与模型 dispatch 不同的事件类型记录 `CandidateSealPrepared` 和 `CandidateSealCommitted`。准备记录先于不可逆存储/发布；提交记录绑定所观察的实际 bytes、成本及最终结果。

相同 operation ID 和相同完整参数的重读返回原收据；同 ID 更换 candidate、task、profile 或费用规则是冲突。崩溃恢复只能查询原操作和原候选，不可重新运行生成模型、改选更好的候选或重放不确定的外部发布。不能通过制造 `NativeRunOutput::Completed` 填补 seal journal。

对于纯本地、只复用已持久 bytes 的完成，owner 可以把选中引用与终端结果在一次原子 journal append 中提交；这仍需要明确定义这一事件及其 replay 规则，而不是借用模型调用的 terminal event。已有模型输出是否仍满足当前任务、profile 和 generation 的完成资格，应由该 owner 的既有 currentness 规则判断，不能从一个历史布尔字段推导新的授权。

## 5. 费用与评估

SealObserved 的新增模型调用数为零，已有模型生成费用保留在历史 ledger。封存/序列化/存储费用按真实观察报告，不能因为没有 decoder call 就填为总成本零。规划的单位费用与实际 bytes、wall、存储或货币口径分列；无法取得的成本保留 unknown。

terminal utility 必须来自这个候选的内容评价分布和同一费用规则。它不能继续使用“之后再生成一次”的终端核；反过来，GenerateTerminal 的效用不能借用当前候选值。critic 更新不应改变已经准备/提交的候选资格解释；跨版本的新策略应开始新 run 或有显式迁移协议。

## 6. 最小验收场景

1. 一个真实 refinement 完成并持久保存 candidate；随后 seal 返回逐字节相同内容，新增 model call=0，记录真实 seal cost。
2. 同字段但内容不同的候选不能以原 candidate ref 替换；任务、模型、validator、generation 或 bytes 发生漂移时不完成。
3. 只有 initial task observation、没有已观察 candidate 时不能 seal。失败或 indeterminate 生成不能成为成功候选。
4. prepare 后崩溃、commit 后回复丢失、重复读同操作，分别保留原状态或原收据；无第二次 model call、无未知外部效果重放。
5. 若是外部 PublishCandidate，最终 sink gate、撤销/取消、失败/unknown 和恢复通过其真实 owner 测试；内部 complete 的测试不能代替它。
6. 同一个有限问题用显式 stop 和显式 terminal-generation 核分别求解，按其实际动作验证 CE；不把两种不同动作的费用或终端值互换。

现有 worker 提供“读取实际输出并给出后继”的 validator seam，可复用来得到内容观察；现有 native journal 可提供原 bytes 和其来源。尚缺的是上述独立 seal 提交事件、当前 owner 对 seal 的完成/发布范围，以及跨崩溃的 receipt 语义。因此当前交付先固定这些条件，不把一个未认证的 callback 或内存 `Sealed` 状态称为封存接口已经上线。
