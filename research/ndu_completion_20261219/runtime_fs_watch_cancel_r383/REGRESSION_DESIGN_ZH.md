# 真实回归设计（源码，未运行）

两个 current_thread 测试都走实际 `FsWatchManager::watch`、`FileWatcher::new`、临时文件写入、真实 DebouncedWatchReceiver 和实际 OutgoingMessageSender。没有私有假 receiver、替换 executor、mock send 函数或新增 test-only production helper。

共享测试 helper 在注册后修改文件，并限时接收完整 FsChanged 通知，逐对象比对目标 connection、watch ID 和路径；取出真实 write_complete sender，确认其 Receiver 尚存。它把 sender、outgoing queue 和临时目录同时保留。观察到通知而不是一次 yield，是交错前件；不声称截获某一特定 poll 指令。

- `unwatch_cancels_a_notification_waiting_for_write_completion` 调用真正 unwatch，要求它在固定 5 秒内返回、owner map 为空，并且此前保留的 ack sender 无法再成功发送。旧代码在 ack 被保留时停在原 await，不能满足返回断言。
- `connection_close_cancels_a_notification_waiting_for_write_completion` 调用真正 connection_closed，随后单独等待该 ack sender 的 Receiver 关闭，证明 entry 删除引起的 terminate sender 关闭能打断发送等待。它没有把 connection_closed 本身说成同步 join 接口。旧代码仍卡在原 await。

5 秒是回归上限，不是新的生产 deadline。真实 OS notify 及 Tokio 调度能否在目标 normal 环境完成由正常 crate 门判定，未预报 PASS。既有四项 fs_watch 测试逐字保留。两新增测试直接区分 ack 等待取消；队列容量等待由同一外层 select 和已核 Tokio 1.53.3 send 合同接合，未声称另有已经执行的满队列交错回归。
