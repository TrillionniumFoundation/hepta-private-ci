# 文件监听通知等待中的所有者取消

## 固定范围

生产基点是 b6f389a4f765fa3265dd72920c5fb3b3480e3497，tree ae72743d915ab8c59b6f051bca9fcc92288da0e1。直接目标 `codex-rs/app-server/src/fs_watch.rs` 与固定 85f 以及先前 8baf 内容相同。本候选只改变这个文件中的发送等待选择，以及接入一个独立回归文件。所有 Rust 门均 UNRUN；没有执行文件监听器、候选、H 或外部请求。

## 真实调用链

`message_processor.rs` 596–599 构造真正的 `FsRequestProcessor` 和 `FsWatchManager`；1201–1210 把 FsWatch / FsUnwatch 请求送入该处理器；838–866 的真实连接关闭路径调用同一 fs_processor。该 74,591 B 文件本轮只审上述明确范围，不称全文。

完整读取的 `request_processors/fs_processor.rs` 在 watch/unwatch 前保留原 local-filesystem 准入；196–212 调用真实 manager；60–62 接合连接关闭。本修复不改变这些权限、环境或协议门。

manager 的 watch 在 map 中保存 terminate sender、FileWatcherSubscriber 与 WatchRegistration；spawn 的任务每轮先 select 终止或真实 debounce 事件。原 130–138 行在事件发出后单独 await `send_server_notification_to_connection_and_wait`，该等待不含 terminate 分支。

完整读取的 `outgoing_message.rs` 634–654 先 await 有界 mpsc 发送，再 await 写入 oneshot Receiver；只有实际收到 () 才返回 true。发送端在队列可用但实际 transport 未完成写入时可长期存活。unwatch 在移除自己 connection/watch ID 的 map entry 后，发送 done sender 并等待该 sender 被任务释放，因而旧任务被卡在发送等待时，合法 unwatch 可长期等待。连接关闭仅删除相关 entries；旧任务同样必须回到 terminate select 才能看到 sender 已关闭。

## 静态反例顺序

1. 使用真实 manager 注册一个现存文件。
2. OS watcher 送入匹配事件，原 debounce 满足后产生 FsChanged。
3. app-server outgoing 队列收到了该通知；transport 保留 write-complete sender，却暂不写入确认。
4. 同一 connection/watch ID 发出 unwatch。其 terminate 消息已经到达，但任务仍在 ack Receiver 上等待；unwatch 又等待任务释放 done sender。
5. 保留 transport sender 与 queue，此等待没有由 watch 自身提供的取消出口。连接关闭删除 entries 的变体同理。

这是源码可达的交错，不是已执行的生产故障。也没有宣称所有传输永久不确认；反例只需一个仍活着的慢 transport。

## 最小改变

发送等待被原 terminate_rx 与原 send-and-wait future 的 biased select 包围。终止在两者同时就绪时优先。普通成功、通知内容、debounce、watch ID、排序、原队列容量、写入确认返回值和不活动时的原事件 select 均保持。没有增设 timeout、全局 cap、旁路队列、abort handle 或第二个 owner。

待 mpsc 容量时取消会撤销尚未被队列接纳的通知；已排入队列的通知仍按原 FIFO 由 transport 处理，不能声称撤回它。等待 ack 时取消只放弃该等待者，不删除已经排队的通知。该 watcher 不再产生后续通知，unwatch 的响应由原 outgoing/connection 队列安排。此修复不承诺网络端同步交付，更不承诺硬实时。

## 生命周期和限制

显式 unwatch 的 done sender 机制保持；connection_closed 仍只移除 entries，不被改成等待全部后台任务的接口。测试中额外观察 ack Receiver 的关闭，用来确认后台发送等待确实已退出。任务只捕获 outgoing 和自己的 receiver，不捕获 manager.state；entry 销毁仍能关闭 terminate sender。测试 helper 保留 queue/ack，使关闭不是由测试提前 drop transport 伪造。

所有改变都在通知等待的单一作用域内；原 file watcher、request routing、transport、normal crate contracts 与历史坏结果均不修改。
