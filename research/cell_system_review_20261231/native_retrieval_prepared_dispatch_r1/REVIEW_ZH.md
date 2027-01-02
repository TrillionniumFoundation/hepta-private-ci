# N2b.2 Core R1：在生命周期分配前执行借用限界

状态：authored_not_compiled。R0 完整 transport 5078e1d363e6eea056fe08ee9496ab7bb7a5c2e1 和报告 19f5811bb9454d4e03fe3ccc20930761436b9c89 保留。R1 仍为独立 10 源、3 个完整父文件；只改 R0 的 4 件 source，新增第 9 项 authored 回归。没有进入已格式化的 57 源，也没有继承 FORMAT R1 的资格。

## 此次修正的真实缺口

Root 完整审 R0 时发现：commit_retrieval_delivery 在原 native transition validator 前先 serde_json::to_string；Observe 的幂等归一化还会先 transition.clone。调用者可以在错误路径上让超限 Started turn、Reject reason/digest、Abort reason、Observe output/stop_reason/Lost reason 先触发本模块的大分配。

R1 在原 native 语义之前加私有借用限界，不改变原 writer、事件格式、保额、终态或权限规则。它不阻止 caller 自己构造一个大 String；它保证本模块在拒绝这些输入前不再 clone 该输入、生成 Event 的 request_id String 或序列化该生命周期事件。

## 精确顺序与原上限

native_retrieval_delivery_binding.rs 新增只读 lifecycle_* helpers：

- request/非空 turn：复用原 validate_identity，最多 128 字节，原字符集不变。
- Reject/Abort reason：非空且最多 4096 字节；Reject response_digest 复用原 64 字节摘要校验。
- Observe output 最多 1 MiB；可选 stop_reason 最多 4096 字节；Lost reason 非空且最多 4096 字节。
- Observe thread_id、model_provider 最多 128 字节，model 最多 256 字节；这些字段随后仍须等于原受限 Dispatch/Request，因此长度提前检查不排除原来可接受的终态。
- Observe 非空 turn 与可选 codex_terminal_correlation_digest 继续复用原 validator。空 turn 的原未知语义不被清除或补造。

公开 Started/Reject/Cancel/Observe 入口在 request_id.to_string 或构造 NativeEvent 前先检查借用参数。持一次性 proof 的 Abort 也先借用检查 reason，错误仍消耗已移入的 proof。内部 commit_retrieval_lifecycle 在读取/clone prepared、复制 NativeJournal 和 transition.clone 前再次限界；共享 commit_retrieval_delivery 在 serde_json::to_string 前再次检查 Transition。Prepare 的 R0 前置 bounds 保持原样。

原 NativeJournal::apply 仍决定状态匹配、authority、terminal、usage 以及 Released/Indeterminate；新 helper 不替代这些验证。无效输入可能更早返回原错误类别，但合法输入集合及原终态规则保持。冷 replay 本来先受原整行 8 MiB / Prepare 3 MiB 上限约束，Transition 以所有权直接交原 apply，不经过上述未限界的 transition.clone。

## 第九项 authored 真实 journal 回归

oversized_lifecycle_inputs_reject_without_changing_journal_facts_or_reserve 使用原 DurableInferenceControl 和真实文件完成 Reserve、request/reply custody、Prepare，记录原完整 journal、当前 prepared record、原 reply 和 8 MiB 未决保额。它分别提交超限 Started/Cancel request、两种 Reject、八种 Observe 字段及 Abort reason，要求全部拒绝且原文件/事实/保额不变；最后真实 drop/reopen 同文件，核原 prepared record 和保额仍在。

其中 reply/Context 与 R0 一样是明确标记的合成核心保管输入；这不是 Agentd 的认证正例，也不是物理模型执行。测试本身尚未编译或执行。它验证大输入的事实不变；前置于分配的顺序由实际源审查核对，没有把测试断言冒称 allocator instrumentation。

## 不变的作用域

R0 的原 journal 单次 Prepare/fsync、私有 non-Clone 一次性 proof、Existing/cold 不补发、严格旧 native-v1 guard、Unknown 保留占额、原合法生命周期规则均保持。没有第二 owner、第二 writer、新 trust、收费退款或补造 effect clock。

三个 parent-before 仍精确基于 57 源 R0 eb47b3afdc5225e16b9fbdf1e0c2054557fe15f0。该历史字节与随后真实 FORMAT R1 的格式字节要做显式最小三方合并，不能直接覆盖正在资格的 57 源。R1 没有修改任何 57 源或执行封套。

当前验证仅为 10 件不可变源码 Git 全文回读、3 parent before 身份、完整增量与全 patch 的内存应用一致性。git apply、rustfmt、Rust编译、9项测试、模型、HIA/native科学、provider 调用均为 0。实际 native_app_server 消费者、原 D/父取消、Agentd/Memory/FinalUse 最后准入、原 Observation/ACK 错误载体以及实际一次物理 send 仍由下一独立切片实现；此修正不授这些资格。
