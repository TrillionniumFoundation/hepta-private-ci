# Runtime timeout waiter 独立源码窄审

审阅对象：Git blob 1f1233803d49b6c987c5771da18b8243fc962318，56,069 B，SHA256 28f2917b184ec5a74a6468f93e585fc3f887197bf791151400942cebbd054561。固定基线：9d2689541b1aeaa2e9cd809ab6cd449cc5c7a955。

本审阅全文读四份 final 源及实际调用关系；只作静态接口/生命周期核对，0 编译、0 测试、0 V8/native 调用。没有将其混入容量修复的14份冻结 Rust 源。

## 结论与范围

在现有 std::sync::mpsc 非有界发送端和单个 timeout worker 的实现前提下，未发现新确定阻断。TimeoutWaiter::drop 先取走并 drop 唯一 cancel sender，再 join；等待端因此从 recv_timeout 醒来。worker 不持有自己的 TimeoutWaiter/JoinHandle，未构成 self-join。到期发送只入无界事件队列，不等待 runtime 主线程消费，因而 clearTimeout 在 runtime 线程 join 时没有新增该方向的等待环。

取消与到期竞争时，已经排入队列的 TimeoutFired 不被撤回；timers.rs 先从回调表移除，随后处理旧 ID 时查不到回调并退出。这是允许残留事件、拒绝残留回调的合同，不应写成取消后绝不出现事件。正常到期路径同样先取走表项，再构造/调用 V8 回调；worker 发送后即可结束，join 不依赖回调执行完成。

Builder::spawn 返回错误时不增加 timer ID/不登记回调。RuntimeState 的回调表销毁会逐项销毁 waiter；没有再等待原 delay 全长。每个活动 timer 仍对应一个线程，未建立活动 timer 总数/线程总数的容量上界。ID 饱和/复用等原有独立行为不在本补丁关闭范围内。

Root 的纯 std probe 已报告取消、owner 全 drop、到期单次 ID 三项实际通过，编译器为 rustc 1.100；本审阅没有重放这些 probe。该结果不等同本仓 rustc 1.96 + V8 package/runtime callback 集成通过；正常 package 门仍待执行。

## 四份全文身份

- codex-rs/code-mode-runtime/src/runtime/timeout_waiter.rs：1451 B / baddbcf21d27860b8470fe4e6d02c73c935cbbd6606598f01783304fbc78dcd2
- codex-rs/code-mode-runtime/src/runtime/timeout_waiter_tests.rs：1386 B / fb9fd366aa0c5ee3636b1f3d3566b53deb87a190a56674cb6a0a41c53f997add
- codex-rs/code-mode-runtime/src/runtime/timers.rs：3520 B / f4c5a9f5628745de7b067e6fe85cada5df66af178f9de41b07df07683cae8f67
- codex-rs/code-mode-runtime/src/runtime/mod.rs：16126 B / d56e0e4bcb00cf8d9d24da2a211c956b566e29f06d72c8e4660644033cfd9b54
