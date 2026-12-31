# Bundle journal 已接入后的采纳恢复边界

固定审查对象：`hepta-private-ci@6e5fed6ce09d198b2f3332e2e0bca40ad6a59a60`。本次只读已有真实生产接口，未运行 Rust、未改变两个正在排队的资格对象；不将本审查当恢复实现或执行证明。

## 当前实际状态

新 `CellParameterBundleJournalV1` 已封装完整 bundle publish request、expected head 和完整 receipt 的真实文件持久化/独立 witness/冷回放。它只公开经过当前性检查的不可变 `owner()`，不借出可绕开 journal 的 mutable owner。该设计是刻意保留的持久边界。

实际 `PreparedPublishedCellHeadAdoptionV1::adopt`、`PublishedCellHeadAdoptionOwnerV1` 仍接受原 `&mut CellParameterBundleOwnerV1` 与 `&mut CellPartitionOwnerV1`。原步骤先在隔离 bundle clone 校验，再持有 prepared state 的独占借用跨真实 source read，最后无可失败的两次内存安装。此合同不能通过把持久写入塞进最后两行而保持原语义。

## 不能仅作薄 adapter 的两个原因

1. 当前 use 的类型只保留 `&CellParameterBundleOwnerV1`。若新宿主在 bind 时调用一次 `journal.owner()` 并把该裸引用借给旧 context，之后跨 Memory wait 的 use 校验只读内存 bundle，并不会再次检查 journal 的当前 witness/length。持久模式必须在每次实际 read-current 内调用原 journal 当前性检查，并在后等待边界再次核实，不能把最初合法的引用当作持续的 journal 准入。
2. `CellDefinitionAdoptionV1` 是当前内存 owner 的完整 successor 请求；`PreparedCellDefinitionAdoptionV1::commit` 只改变原 partition 的 definition digest、epoch、revision，重置 checkpoint 并保留 adoption receipt。现 `CellOwnerJournalV1` 的 HPTACJ03 admission table 则明确冻结完整 definition/frontier/initial epoch。其 replay、`validate_admission_model`、`validate_commit` 都依赖该原 table，源码没有 adoption frame。只记录新 receipt、悄悄替换 specs 或改变旧 header 会改变 CJ03 恢复合同，并不足以验证新定义下的后续真实操作。

## 最小可实施次序

第一小阶段应在现有 Neuron owner/codec 周边实现显式版本化的 definition transition 持久路径，逐次走原 `prepare_successor_and_reset` 并比较完整原 receipt；保留 CJ03 及既有 Temporal split 原语义。新模式必须有真实、独立准入的 successor definition 正文来源和确定的 bounded replay 合同，不能从公开 digest/JSON 补造 native runtime、role seal 或 calibration 许可。此前原 table 的固定定义不能被新 frame 隐式修改。

第二阶段才把实际 Agentd plan 接到两个真实持久 owner。需要在原 operation identity 下固定 bundle request、state transition 和预期 receipts 的关联，并保留一侧已提交、另一侧未确认的不可使用结果。当前两个独立 owner 的 operation history 没有天然联合原子性；新事务必须明确 intent、部分提交、完整确认和宿主 reconciliation 的状态，不把两份普通 receipts 宣称为原子提交。任何不确定写入后先读回同一原 operation，不重新训练、工具调用或构造新的 operation。

在这两个阶段之前，不应增加绕开 journal 的 mutable accessor，也不应把现有双 owner 内存 adopt 改名为 durable adopt。旧公开 API 保持兼容；持久 current-use 需保留原 journal 生命周期而不是只接裸内存 owner 引用。

## 精确的下一批回归要求

- 真实文件和原 witness 冷 open 后恢复完整 transition/receipt；缺失正文、错误定义、旧 epoch/frontier、容量边界与不完整尾部都拒绝或按明确的 unwitnessed-tail 合同修复。
- 新定义之后执行原实际 admission/commit 并再次冷载，证明生效的不只是 receipt；旧 operation 的历史回读不得重新激活旧代。
- 对真实两 owner 的每个写入边界保存中断，分别覆盖 intent-only、bundle 已持久、state 已持久、完整 ACK 丢失。部分确认不得进入当前预测；后续恢复须受原宿主能力及完整正文约束。
- Memory 撤回和实际时间窗口须覆盖新增 fsync/witness I/O 等待；过期后的历史写入事实不能假称回滚，历史确认也不能自动成为当前使用许可。现已有的 `AfterAdoption` 保留真实 receipt 语义应继续存在。
- 仅 cold close/reopen 和可控失败注入不能称真实断电测试；即使两份 journal 可恢复，原 opaque observation/source-use 的恢复仍须走真实 Memory owner，不接受公开 DTO 替代。

## 当前没有提升的结论

bundle-only 13 项资格仍只属于原固定成功源；这份只读后继并未提供 state journal definition transition、双 owner 持久 cutover、跨进程 opaque Replay 恢复、联合撤回原子性或实际生产采用。两个当前 CI 的 source/run 身份保持不变。
