# HTTP body流：当前适用的两处生命周期缺口

## 已核版本与调用

固定审计基线85f378d4738b655294ff3b31647a2817ba87232c。另一次实读main固定为5140179732d48260386042baa6aebcd551a6c988。四件关键对象逐字一致：

- client/http_response_body_stream.rs：625c640812797e3e6a76e2eb978ab037a127aabc，15478 B。
- client/rpc_http_client.rs：c48ff8d29f864b0e159a0481e9fd8724aed5a0f6，3499 B。
- client/http_client.rs：cbafd448a0a50f984978f1b37f9694f54c682ad9，1220 B。
- client.rs：9cc4f0e498b68b542e03f3a8eca34813b62004ea，123063 B；只阅读相关字段/初始化/路由块，不计本件全文信用。

路径均相对codex-rs/exec-server/src。真正公开入口ExecServerClient::http_request_stream分配连接级新ID，登记256槽mpsc，headers完成后返回持有同一Arc<Inner>的HttpResponseBodyStream；HttpClient trait调用此实现。client.rs的HTTP_REQUEST_BODY_DELTA_METHOD分支实际await handle_http_body_delta_notification。不是测试专用路由。Inner包含长期存活的route/failure两张ArcSwap表及同一写锁，初始化处有16MiB字节许可。

## P1-A：放弃读取后失败记录可遗留

1. 请求有有效route和reader。通知遇字节预算耗尽或满队列，先record_http_body_stream_failure，再remove_http_body_stream。
2. reader在接收至channel EOF时才take_http_body_stream_failure。若消费者此时直接drop，没有该take。
3. body Drop和headers registration Drop只调度remove；显式headers call错误也只remove/disarm。remove在route缺席时早退，完全不碰failure表。
4. 后续请求使用新的http-N，insert仅清理相同ID的旧failure。因此同一个仍活跃的client可在重复失败后积累每请求错误记录，直到Inner销毁。

这是完整原文可达的生命周期反例，未执行内存压力试验或宣称已经发生数据损坏。全连接fail_all在try_send失败时也把错误放入同一表，属于相同清理边界。

最小修复不能只是让Drop多调用一次take：通知可能已从route快照clone tx，随后消费者删除route，再由旧通知重新插入failure。需要在同一owner锁域内明确“失败退休且仅在仍属本次route时保留错误”和“消费者放弃时同时清除route/failure”。应保留正常EOF读到原错误的机会，不能统一清空所有错误而掩盖失败。若采用sender身份比较，应核同一channel，避免同ID重登记时删除新owner。

## P1-B：closed在await之前置位

finish_remote_stream先令*closed=true，随后await remove_http_body_stream取得同一写锁。具体可达顺序：

1. 一条非terminal的错误序号delta已经入FIFO；route仍登记。
2. 另一个合法owner操作持有streams写锁。reader recv取出该delta，发现seq不匹配，进入finish，设置closed=true后等待锁。
3. 调用方取消这个recv future并drop stream。Drop看到closed=true而不调度清理。
4. 原finish future已取消，且没有后续delta或连接断开承担补偿，route可继续留在长期Inner中。

最小修正须让closed只在退休完成后提交，或使用能跨取消维护清理责任的guard；不能仅改错误文本/延长timeout。需要同时检查registration、显式headers错误和正在路由的通知，避免把一种清理窗口转移到另一张表。

## 建议有限回归（均UNRUN）

- 通过真实ExecServerClient HTTP请求/通知路径造成背压，消费者在EOF前放弃；确认route与failure都退休，并与正常读至EOF仍收到原错误作对照。
- 固定交错：通知取得旧sender，消费者abandon提交后旧失败通知继续；确认不能复活failure或删除新owner，不以孤立HashMap测试代替实际helper。
- 同一写锁阻塞finish，真实recv消费错误序号后取消，再释放锁；确认Drop仍承担退休，不能只断言closed标志。
- 正常prefix/EOF/terminal error顺序、多个请求互不干扰以及共享payload permit释放保持。

还须明确同步Drop只在Handle::try_current成功时调度。当前没有完整证明所有消费者均在runtime上下文中销毁，所以本报告不把未来两处修复扩为“所有取消/停机都已解决”。

本审计批未修改生产源码、运行测试或调用被审HTTP客户端；普通refs未写。Git源码读取及独立门禁准备保留各自原始记录。源码候选应另冻结当前crate/AGENTS及真实现有fixture，正常包门由Root安排。
