# HTTP / Responses / stream-parser 23：真实调用边界与发现
状态 SOURCE_REVIEW_ONLY；所有 Rust、平台 resolver、代理请求和新fixture本轮均0执行。
固定旧canonical85f378d4738b655294ff3b31647a2817ba87232c；当前身份对照f7c5e634e53093a3ef98ea9855291c8f8da553fa。正式覆盖仍2129/3898，新增23待root接纳。

## P1：异步系统代理快查会等待同步解析的锁
outbound_proxy.rs 242–275 的 resolve_proxy_route_async 先253调用 cached_proxy_route；278–285再到594–598的 cached_system_proxy_decision。该函数使用 Mutex.lock，在第一次 await 之前可能等待锁。
同一文件540–562的 resolve_system_proxy_with 获锁后才调用平台resolver，并在返回后插cache；锁覆盖真实PAC/WinHTTP。macos.rs 287–324含5秒PAC runloop，windows.rs 124–170含同步WinHttpGetProxyForUrl。
可达交错：请求A已进入spawn_blocking、持cache锁等待系统resolver；同一runtime的请求B poll到cache快查并同步阻塞。外层RouteAwareClientPool.send_with_resolver 528–545虽设timeout_at，无法抢占一次尚未返回的poll；因此不能保证该等待期timer/其它future照常推进。没有本轮实测时长或复现声明。
真实路径为 RouteAwareRequestBuilder.send(304–306)→pool.send(500–514)→client_for_url_with_resolver(707–718)→factory.resolve_proxy_route_async。三份完整支持源见support/，只记0额外信用。
反证：blocking closure 267–272持有原SemaphorePermit，所以caller取消本身不会放开仍运行的PAC名额；同步resolver的single-flight本来就是既有合同，不能删除它修快查。
原outbound_proxy_tests 315–336只证明cache空闲且有命中时可绕过已持permit；542–577另证同步resolver持锁且结果可cache，尚未将两者交错。拟只让快查在WouldBlock时返回miss，保后继semaphore/同步resolver/TTL/路由/timeout。Poisoned必须继续进入既有明确失败路径，不能吞成永久成功或反复不明miss。根已授权独立最小源码候选，尚未在本packet修改生产源。

## Responses发送返回值：已定位，未扩大为已证行为
lib.rs 273–274忽略req.respond(response)后返回Ok；外层只打印handle_request Err。当前crate manifest依赖tiny_http，已存锁对象为0.12.2（MCP已封合同引用），没有在此完整追入锁定依赖实现，故暂保“发送Err若发生会丢弃”的源码事实，不声称已发生特定网络失败。
dump.rs 的底层Read错误会返回、Drop只保存已读前缀；dump JSON没有complete或原错误字段，且正文JSON解析/UTF-8有损，不是无损响应证据。README也只是调试dump合同。容量/认证/重试均不作擅改。
npm启动器的self-signal路径保留为后续Node合同义务；没有仅凭源码猜测判定真实退出状态或扩修。

## 当前HIA漂移与旧基线区分
15文件全字相同；stream-parser全部8文件不同。全部8差分原文已读：新分支委托hia_native_*，另有附加测试。基线25段覆盖连续EOF只对应23个85f源；未审新增native模块、未运行任何native例程，也不新增当前main全仓覆盖。
EOF自动闭合citation/plan、UTF-8 invalid整块回滚均为明确既有合同，不当作新缺陷。返回解析事件不等于模型Completed、实测净终值或paid-cost；这些模块不产出Hepta/NDU总体保证。
