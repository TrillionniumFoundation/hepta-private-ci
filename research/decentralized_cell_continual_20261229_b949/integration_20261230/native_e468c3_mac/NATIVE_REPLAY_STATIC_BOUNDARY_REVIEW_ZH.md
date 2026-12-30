# e468 Native Replay 静态边界复核

## 证据身份

本复核只读取固定源 `e468c34cfab97c3649c9cfb0082ae7f02823c311`，未修改生产源码，未执行或补记原生测试。Mac执行通道断开时，唯一测试请求仍为未确认状态。此前Bazel两原门禁通过不能替代Rust编译/测试。

| 文件 | Git blob |
| --- | --- |
| codex-rs/hepta-infer-worker-host/src/native_turn_capture.rs | a09659a2811107415306935ea6bb054d839289a2 |
| codex-rs/hepta-infer-worker-host/src/native_turn_replay.rs | ab7fe3085da3bb1ebccf02ff6d891a940b097e5f |
| codex-rs/hepta-infer-worker-host/src/native_app_server.rs | 75b57bd998b8dc5508ae26c4d2108fca38ec688e |
| codex-rs/hepta-agentd/tests/native_turn_replay.rs | f9828fa17b60598c40ebcba7bd3042183a61db7c |
| codex-rs/hepta-agentd/tests/support/native_turn_replay_support.rs | 10f4c00d2c5486c8f5a0e7472342c68d30eb1d7e |
| codex-rs/hepta-agentd/tests/support/native_turn_replay_document_support.rs | c946ca73660fd7bd93be6d6a22dd8d51b4496a92 |

## 已有调用链的具体含义

NativeTurnObservationOwnerV1只从live driver的私有PendingNativeTurn路径生成NativeObservedTurnV1。该路径要求实际成功终态和原durable settle；公开DTO或journal重放不能构造这个opaque类型。字段包括请求、实际连接观察的TurnCompleted DTO及完整结算NativeRunOutput。保存动作由调用者显式调用save_for_replay，不会默认捕获并共享普通CLI调用。

save_for_replay先校验实际Store owner、agent-private access和保存时间，再在任何写入前完成受限JSON序列化。64KiB上限约束完整文档字节；原payload以JSON字节数组编码后可能膨胀，所以较小原payload也可能被拒绝。这不是进程RSS界，也不是可任意复制Arc后的总内存界。

真实source append和Memory create分为两次写入。第二步失败以SourceAcknowledged保留已经返回的source citation，不宣称未知Memory提交一定没有写入。没有因部分成功授予Replay或训练权益。

NativeStoredTurnV1::admit_replay要求原Store返回已有的exact-purpose共享用途。它检查owner、整个MemoryRevisionRecord和与原opaque observation重编码文档的逐字节一致，再调用原Store的current revalidation。策略ID/revision与source_support_digest进入binding digest；这仍不是质量认证或奖励依据。

NativeReplayTurnV1::read_observation在每次导出前重新调用实际Store的revalidate_shared_experience。旧已导出的字节不能被撤回删除；后续训练或模型使用必须在自己的最终边界再次验证当前权限，不能把这个历史对象当成活的训练grant。Stored和Replay的authority均为DENY_ALL。

## 必须保留的未闭合项

1. **冷重启读取并未接通。** NativeStoredTurnV1与NativeReplayTurnV1都保留进程内NativeObservedTurnV1。当前没有从持久Document重建此opaque类型的公开入口。落盘Memory保留真实数据，但本补丁的typed消费链要求现存进程内来源对象；不能据此宣称跨重启Native Replay已完成。未来若添加冷读取，需要另一个明确的历史材料类型与真实durable provenance验证，不应只给原capture类型增加Deserialize。
2. **不是完整token/tool轨迹。** 原capture模块明示终态DTO不保证包含此前所有delta，当前序列化没有把每一个MCP中间调用及权限使用形成完整事件序列。因此不能把终态文本/请求对记作已经覆盖任意外部agent或MCP轨迹。
3. **没有自动Cell学习调用。** 这组三个生产文件不调用CellUpdatePort、独立selected evaluator、artifact publication或下一次请求的active head采用。已有独立Cell数值/owner路径不能仅因新增Memory桥就视为普通请求的端到端装配。
4. **没有真实性以外的任务质量结论。** 真实传输来源、Memory许可、不可替换revision和拒绝路径是控制边界；它们不证明teacher答案正确、梯度替代全面占优、用户数量扩张会自发形成有效神经组织或产生训练奖励。
5. **新测试仍待真实执行。** 新集成用例使用真实driver、durable control、Memory和单独Replay许可，但响应服务/签名材料是显式本地qualification fixtures，设计三次physical requests。没有本次执行日志之前，不能将其设计断言列为通过；后续即使通过，也不是自然任务性能实验。

## 静态审查结论

本次逐读未发现从wire直接构造opaque observation、以Recall冒充Replay、以同文不同Memory revision替换原绑定的新增公开路径。测试源设计了wrong owner/workspace/consumer/purpose、复制正文、真实到期/撤回/修订、source已ACK而Memory冲突、超文档界和Store关闭等场景。这是待执行的覆盖说明，不是通过声明。

上述限制是源码明确保留的范围，不额外记作已经发生的运行失败。原e468 Native队列需在同一幂等请求恢复后核对，不能用静态复核替代它。
