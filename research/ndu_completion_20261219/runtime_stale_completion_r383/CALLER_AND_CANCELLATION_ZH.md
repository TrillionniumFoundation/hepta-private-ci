# 同一 key 重连后的旧任务完成通知

## 源码前提

固定 main 8baf4a9d8d9867770b44947a9149796a4412a8d6。client_tracker.rs 全文 blob 891a7f722d7d831310c76b97a233100d753500ec；websocket.rs 完整原文 blob 026ababda67fa03d472029b42df930c956c02297 已保留，但语义审阅仅按 BASE_IDENTITIES 中所列区段计。segment.rs 全文已读。ConnectionId 是 Copy/Eq 的现有 u64 newtype；此修复不改变其分配器。

## 真实可达顺序

1. websocket reader 在 1095–1238 持有同一 tracker Mutex，串行调用 handle_message、bookkeep_join_set 和 close_client。普通 ClientMessage 的 initialize 在 segment::observe 直接 Forward；块去重不能排除此路径。
2. handle_message 133–145 对 initialize 保留既有重初始化行为：相同 client/stream 的旧连接被移除并取消，然后 164–194 为相同 key 插入新的 ConnectionId 和 outbound task。
3. 旧任务取消后返回的原结果只有 client/stream。reader 1117–1132 按这个 key 关闭当前 map entry，并失效该 stream 的重组及消息状态。因此旧完成通知可以关闭刚替换的新连接。这是静态可达交错；本包没有运行事故或数值复现声明。

## 最小修改

JoinSet 的已完成结果额外携带 spawn 时的 ConnectionId。bookkeep 只忽略「同 key 当前仍存在，但 ConnectionId 不同」的旧结果。匹配当前连接时仍返回原二元 key；已无连接时也返回 key，以保留真实 reader 对残留 stream 状态的清理。外层 caller 接口和调用顺序不变。

比较与返回之间没有新增 await，且 reader 持有 tracker 独占状态；没有另一个 handle_message 能在该同步比较与返回之间插入连接。已有 close_client 的 cancel、ConnectionClosed 发送、遇 caller 取消仍保留发送任务的合同全部原字不变。shutdown、idle sweep、Ping、队列限额、期限和错误类型不变。

## 取消范围

在 select 丢弃 bookkeep future 时，已经消费的旧完成条目无需重放；它已确定不属于当前 owner。尚未完成的当前任务仍由原 JoinSet 持有，后续取消/正常结束保持原路径。修复不新增 detached task、重试循环或旁路队列。既有 JoinError 跳过语义、全局连接数边界、未知 Ping producer 的生命周期不在此最小补丁范围。
