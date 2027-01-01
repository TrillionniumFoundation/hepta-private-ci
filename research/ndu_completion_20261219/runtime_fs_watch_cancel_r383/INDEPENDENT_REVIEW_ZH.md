# FsWatch 发送等待取消：独立源码复核

## 结论与身份

针对候选包 4e26c0d0bedafed7a3f5583bdf5664e1cbfb91a1（853256 B，SHA256 48643d644a8c96fec0c2a7df7802d35709fb64e65af5bf9fe0c96b8515cc8f4a），未发现本次窄改的确定逻辑或可见性阻断。可以进入正常项目资格；这不是编译、OS watcher 实测或网络交付通过。

基点 b6f389a4f765fa3265dd72920c5fb3b3480e3497。32成员全部原字/字节/SHA已核。完整读旧 fs_watch.rs 377行、完整候选差分、110行新测试；逐字重建后的384行候选等于包内13073 B/9ab090380c5d52e87a88db588ae16c36b99191f281e5c2f5a3403f7d835b77fd。新测试4161 B/30f7bf5270434d950cd3ebb8ef37df6158a2c13f4cf34e86f7fa59de1ba01b07。

此次复核没有修改候选、普通refs或原失败，没有调用H/Rust/测试/模型/provider。JS只做文本重建和hash，不编译或解析Rust。

## 1. terminate 与 done sender 的生命周期闭合

watch保存 terminate_tx、subscriber、registration；后台只捕获 outgoing、watch参数和两个receiver，不反向持有manager.state。unwatch先按connection_id/watch_id移除唯一entry，锁临时值在该语句后释放，再创建done通道，把done_tx作为terminate消息发送，等待done_rx结束。

原发送函数 outgoing_message.rs 634–654依次等待bounded mpsc接纳与write_complete_rx。原watch在这个完整函数上裸await，合法unwatch只能等待后台回到外层事件select；ack或容量迟迟未到时，terminate无法使后台前进。这是固定源可达的交错，不是已复现的故障。

候选把同一完整send-and-wait future放入新的biased select，terminate分支仍只break。同一terminate receiver由pin后借用，第一次事件select未完成该receiver时可以继续在第二select等待；一旦terminate完成立即退出，不会再次poll已经完成的oneshot。

独立读取锁定Tokio1.53.3的select宏实现：590–755中，polling futures位于内层scope；选中结果离开该scope后才处理输出。因此取消分支不依赖发送函数自行返回：待发送future及其中的ack receiver被drop，选中terminate结果中的done sender也随结束路径释放，done_rx可结束。即使发送terminate本身失败，返回Err所携done sender也被忽略结果释放；不新增泄漏等待。connection_closed删除entry会关闭terminate sender，接收端错误同样选择break，但connection_closed仍不是同步join全部后台任务的接口。

这里保证的是旧watch task退出发送等待。它不要求不相关outgoing请求或整条传输立即结束。

## 2. 已排队通知不撤回；FIFO结论需要准确表述

固定Tokio bounded.rs 757–828显示：send在拿到permit以前取消不会入队；一旦permit把消息交给队列，随后取消外层future不能撤回该值。send-and-wait的第二阶段只持有ack receiver，取消只放弃写入确认的等待。

因此不能说“调用unwatch返回前已把所有通知撤销”或“manager方法返回后绝无任何网络写入”。已排队的旧通知仍可能在manager方法返回后写出；它不是新产生的watch通知。

另做了原包之外的精确源接合以核FIFO：

- message_processor.rs 1000–1047先await处理结果，再调用send_response_as；1201–1210的FsUnwatch确实进入同一manager。
- notification与response最终使用同一个OutgoingMessageSender.sender。notification早已入队；unwatch返回后的response只能在它之后入队。
- 固定 app-server/src/lib.rs 的outbound_handle 1102–1153串行recv，每次await完整route_outgoing_envelope后再取下一项。
- 完整transport.rs在同一connection writer中维持原顺序；可断开的慢连接会try_send失败而断开，其他路径send等待，不把response绕到另一路优先队列。

故在同一存活connection的writer队列中，已接纳的旧FsChanged先于unwatch response；若消费端按原有FIFO写出，二者交付顺序同样保持。这是有条件的顺序结论，不是一定交付；过滤、断开、队列关闭可以丢弃消息。此次修复也没有消除整个outgoing队列背压，所以真实JSON-RPC响应仍可能等传输容量。该边界不影响本次watch所有者取消出口。

## 3. 新回归的前件有效，不依赖测试提前drop transport

pending_watch_delivery使用真正FileWatcher::new、真实现存临时文件和真实FsWatchManager/OutgoingMessageSender；没有走manager的noop构造。注册后写文件，等待实际FsChanged进入outgoing队列；逐对象核目标connection/watch-id/path，取出真实write_complete_tx并检查receiver仍开。

辅助对象同时持有manager、ack sender、TempDir和outgoing receiver。两个测试在取消断言之前都不主动丢弃这些对象，故不能由测试自己提前关闭transport来制造通过。

unwatch用例等待真正unwatch返回，随后核owner map为空、原ack发送失败。旧裸await在ack和queue保留时没有解除等待的条件，因此不能满足相同断言。connection-close用例先执行删除，再独立await ack_sender.closed()，证明后台已放弃确认接收端；它没有把connection_closed的方法返回误作任务已结束。

每个用例构造独立watch，不复用已经取消的对象。timeout future结束后可继续调用sender.send，closed的mutable borrow没有被保留跨越后续消费。current_thread Tokio runtime提供FileWatcher::spawn_event_loop所需Handle；实际notify回调线程把事件送入该runtime，registration在watch返回前已走同步注册路径。

OS前件仍真实存在：notify初始化/文件注册能力、临时目录、实际变更事件与200ms debounce、调度必须在固定5秒测试窗内完成。注册底层失败可能只warn，而不是watch()返回Err；此时没有通知会使fixture timeout失败，不会假PASS。不增加skip、mock、轮询重试或放宽时间。观测barrier是“实际通知已入队且ack receiver尚存”，不是特定CPU指令的捕获。

两新增测试直接覆盖ack等待取消。满队列容量等待由同一select范围与固定Tokio send语义支撑，尚无本次已执行的满队列交错用例；不应把两个测试称为所有传输交错覆盖。

## 4. 编译可见性与依赖核对

新文件是fs_watch模块的#[cfg(test)]、显式#[path]子模块。super::*可访问父模块既有私有项，含FsWatchManager、state、新建helper所用Arc、Duration、oneshot以及原cfg(test)的mpsc导入。new_with_file_watcher和state没有扩大生产可见性。

OutgoingEnvelope为pub(crate)；OutgoingMessage经原outgoing_message与app-server-transport/lib重新导出，其AppServerNotification变体可匹配。另读完整app-server-transport/outgoing_message.rs，相关enum及QueuedOutgoingMessage字段是公开API。现有原outgoing tests也已使用相同notification/ack形状。新test使用serde_json整对象比较，避免要求协议响应额外实现Eq。

app-server Cargo.toml已有tokio macros/rt、serde_json、tempfile、codex-utils-absolute-path、codex-analytics及pretty_assertions；workspace Tokio版本约束为1，实际Cargo.lock精确1.53.3，rust-toolchain为1.96.0。没有新增依赖、feature或协议形状。没有看到missing import或新增不可用API；这仍不能替代实际编译。

AGENTS根全文及包内scoped规则原件已读。新测试为独立 sibling _tests.rs，既有四项inline tests不迁移，符合该组织规则；本次不改core/common/protocol，不要求为本窄改新增全工作区测试或schema生成。

## 5. 正常门及审阅边界

包内正常序列 just test -p codex-app-server → just fix -p codex-app-server → just fmt 可保留，失败不跳过后继，不直接cargo test，不改变normal skip/features/profile/timeout。fix/fmt若改变最终字节，必须保存最终diff与源身份，不能让前面的测试冒充后来语义变更已测试；原规则不在fix/fmt后自动重跑。

真实gate必须绑定实际checkout/lock与本候选字节，不能继承别的checkout成绩。当前审阅未检查或声称Bazel、Windows/macOS、OS watcher、Rust构建或运行资格已完成。

更小的边界：并发重新使用同一watch_id可创建新的watch，这是原entry移除语义，不属于“旧watch task停止”保证。候选没有把connection_closed改成全系统quiescence，也未修复无关传输永久背压。保持这些范围后，本次补丁没有新的确定阻断。

## 6. 原件定位与独立追加读取

主包和全部32 pin保留于原blob，不重写整包。SOURCE_INDEX.json列出本次追加的项目原件及Tokio pinned source对象、全文件SHA/字节与实际语义读取范围。上游只以锁定主源为据，未使用二手解释。

主要上游地址：
- https://github.com/tokio-rs/tokio/blob/a85c3f5baa298a6b554fd3700daf0342289881af/tokio/src/sync/mpsc/bounded.rs
- https://github.com/tokio-rs/tokio/blob/a85c3f5baa298a6b554fd3700daf0342289881af/tokio/src/sync/oneshot.rs
- https://github.com/tokio-rs/tokio/blob/a85c3f5baa298a6b554fd3700daf0342289881af/tokio/src/macros/select.rs

没有对Cargo.lock419908B、outgoing_message1452行、message_processor1773行或app-server/lib整体做本轮全语义覆盖声明；这些文件仅按列出的调用路径读取，full fetch/hash与full semantic review严格区分。
