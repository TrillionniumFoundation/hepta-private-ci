# R1 观察含义与 primary 依赖接合

## 真实生产链

固定父 exec.rs 的 consume_output 取两 child pipes、构造两 token 与 armed guards，再 spawn 两 read_output。每个 read_output 仅在非零成功 read 后复制实际 chunk 入 capture prefix，并形成包含 stream/call_id 的 Event；随后将 Event 送到提供的 channel。测试没有伪造该输出事件。

两输入各只有固定 13 字节。新 R1 按 stdout/stderr 分别累积事件字节并始终校验其为原前缀，收齐后精确比较，所以两个 reader 都已经真实读过并交付本流数据。它不推断之后的任务 poll 位置。

## async-channel 2.5.0

实际读取锁定版本的 crate source：
https://docs.rs/crate/async-channel/2.5.0/source/src/lib.rs

核到 unbounded 使用无容量队列；try_send 成功入队后通知 receiver；SendInner 在成功时返回 Ready；Receiver 的 recv 在队列为空且关闭时返回错误；最后一个 Sender drop 会关闭 channel。故本 fixture 开放通道不产生满队列等待，收齐字节后最终 recv Err 是 sender 退休的可观察结果。这里只读了上述函数及相邻定义，不声称第三方全库审计。常规 rustdoc 函数页本轮不可访问，已改读同版本 source 页面，没有用 latest 冒充锁定版本。

## Tokio 1.53.3

实际读取锁定 ChildStdout 的 from_std/AsyncRead 与 current-thread Builder 说明：
https://docs.rs/tokio/1.53.3/tokio/process/struct.ChildStdout.html
https://docs.rs/tokio/1.53.3/tokio/runtime/struct.Builder.html

from_std 接入非阻塞 pipe/runtime IO，current-thread 选择同线程 scheduler。以上均不保证一次 yield_now 会调度特定任务，所以新 R1 完全不以 yield_now 作为握手，也不要求精确 read-wait 交错。

## 与 R2 的区分

R1：先真实交付两段数据，再在 writers 存活时 drop owner；没有容量阻塞的前件。
R2：原字保留预填满 bounded channel、FIONREAD 检查两 pipe 已空、current-thread 下尚未消费队列 slot，再 drop owner 的 send-wait 路径。当前补丁不重新声称 R2 已运行。

这两者都是有限回归源码；没有 Rust 编译或正常 tests 通过结论。
