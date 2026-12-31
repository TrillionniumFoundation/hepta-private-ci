# HTTP body lifecycle 修复独立窄审

## 结论和范围

此次未发现阻断当前修补的新增生产锁循环、所有权/API错误或五项回归源码的确定性死锁。仅为源码审查，不是Rust编译/测试通过。Drop清理依赖运行中的runtime；已经从rx取出的消息不会因recv取消而自动重放。这两项范围没有扩大。

Root报告代码已应用到c0d645bc20c3c84ca54bc3d57cc080f57a890a40。此次直接取得并逐成员核pin的是包9540f18265af1fcdf53bf4118a24ba6e786e1cc6，1468599 B / 544d8fe772e93a3ca1302b63e7e8b48a393cb4cc3eb24a9374aaa6b41428e810。未另取commit文件重复证明提交接合；应用身份依据Root，审查针对精确final字节。

50成员全部byte/SHA匹配。完整语义阅读final body模块、rpc_http_client、338行新测试、完整patch、README和交错说明；client.rs只读Inner/初始化、call_rpc、fail_all/dispatch、测试imports/helpers及新增module声明，不把全3226行计作新全文覆盖。Cargo.lock核字节与相关版本声明，不宣称逐依赖语义审计。

执行：0 AST、0编译、0Rust测试、0H/provider、0模型/风险/H数值、0普通ref修改。重复审查不增加全仓覆盖计数。

| 原件 | 字节 | SHA256 |
|---|---:|---|
| final body模块 | 16429 | f078d82494ddfb3d0718a2400c12d52b83b62a49b6d94805567e246dab21440c |
| before body模块 | 15478 | 20764381e7bebf491ef059a447c1251eaa4bbb8e19071636bf271974ccc8aaa5 |
| final rpc_http_client.rs | 3507 | 3b47782eff0a619dbf4ecb4b2e7d45e300a594ab80192e5d59d2746700c60ae3 |
| final client.rs | 123157 | 2270a1d398fb688313310c2efd42f954d8c53f05ba9e4732236483d01eda377d |
| final新lifecycle测试 | 12367 | ca40ed4799b0e06c0477d908190613d447ded6a211e48cc462e1f0cbd57873c6 |
| COMPLETE.patch | 22432 | c891b7399c51c334784616e247b2c112e4042b8793d266364e87b6f3a9221485 |

## 1. 退休、取消和首错

final body 216–227行先await retire，再同步设置closed。retire唯一await是439行取得HTTP写锁；之后route删除、failure取走/删除和return之间没有await。等待锁时取消，closed仍false，Drop仍负责；完成后没有第二个可挂起的take_failure。

EOF 133–143行从这次finish取side error。seq错误、delta.error仍返回其原错误；退休所得side error有意不覆盖它们。terminal done保原chunk/pending_eof。RPC失败则先retire，再disarm并返回原error；若退休等待被取消，registration仍active。insert完成到registration建立、成功RPC到disarm/remote构造均无新await，未新增无guard注册窗口。

## 2. 锁序和旧sender

新fail与retire只取同一个HTTP写锁；持锁后仅map clone/store、引用计数与字符串操作，无第二把session/connection锁，无await。byte budget仍try_acquire_many_owned、发送仍try_send，不形成等待semaphore的锁边。已有fail_all_in_flight_work让take_all_sessions的StdMutex先释放，再await HTTP清理，未新增反向锁序。

413–435行fail持锁后重读route，并要求same_channel(expected_sender)。若retire先赢，旧sender不能重新建failure；若fail先赢，retire随后同锁取走错误。ArcSwap读者可以持旧snapshot，因此该通道身份检查有实质作用。

已有fail_all_http_body_streams在同锁内取得当前routes、清表、try_send或记failure，锁后无await；与retire串行。原terminal成功/Closed分支remove不改变。未扩称request_id手工重用、u64环回或恶意乱序全部已解决。

“同锁”不是两次ArcSwap.store对所有无锁读者的单一原子snapshot。这里需要的是消费者取failure与发布权限在同一写锁上序列化；源码满足这个较窄性质。

## 3. Drop/runtime仍有真实边界

spawn_retire沿原Handle::try_current，只在当前runtime上下文存在时spawn。未保存JoinHandle，也没有同步完成保证。runtime关闭、未继续驱动或在无EnterGuard的std线程Drop，不能从本修补推出退休完成。

具体未覆盖场景：一个body已有side failure，把body移到没有runtime上下文的普通线程丢弃，而client/Inner仍由别处保留。try_current失败，failure可能留到其它正常连接清理。这是旧Drop机制的限制，README已写明；不是本差分新增回归。若产品要求跨runtime无孤儿表，仍需单独生命周期设计与测试，不能把当前五例当成该保证。

同样，本修补不提供已消费delta在recv取消后的重放。测试第三项在取消后Drop body，以验证清理责任；它没有声称同一个body可以无损重试被取消的recv。

## 4. 五项回归与编译/API窄核

新fixture通过真实JsonRpcConnection::from_stdio、ExecServerClient::connect和http_request_stream注册，再调用真实通知分派。mock保持duplex连接打开，避免fail-all遮住Drop断言；example.invalid只是请求字段，不执行外部HTTP。

- budget后Drop：先经真实failure路径，再Drop receiver并等两表退役，预算permit最后归还。
- FIFO正常对照：实际257次通知，第257触发满队列，先收256帧，再原channel-full错误，再EOF；未改限额。
- seq错误取消：先真正消费seq2，持锁时poll recv至退休等待，drop该future再drop body；scope结束后才await观察清理。
- EOF原子take：recv先排队、竞争者后排队；释放初始guard后手工poll。新单锁路径可完成；旧remove后第二次lock会排到未被poll的竞争者后面，辨别点不是放宽timeout。
- stale sender：先使recv排队，再使真实通知已捕获旧tx后排队；guard释放、join两future，原seq主错保持且不再出现failure。

这些固定current-thread交错没有发现本次类似“持有未继续poll的FIFO permit，却await其它任务”的fixture自锁。外层Tokio MutexGuard均在后续await前离开词法块；poll_once自身无await。noop waker只用于固定手工排队，之后join/正常await会用任务waker继续驱动。

pub(super) retire位于http_client::response_body_stream；rpc_http_client也是http_client子模块，因此调用可见。测试是client::tests的后代，能读Inner私有字段和父测试helpers。显式pretty_assertions::assert_eq避免先前glob/预导入宏歧义。Future/Pin、oneshot、duplex、AbortOnDropHandle及协议字段与该包原源接合，没有发现确定的缺失import或move-after-borrow问题。Rust1.96/edition2024、Tokio1.53.3和全部原依赖仍须真实normal gate确认。

小文档精确点：connect实际pub(crate)，因此本fixture属于同crate真实生产入口，不是外部crate可调用的public API。http_request_stream/recv仍是实际生产方法；这不阻断测试，但不宜扩大“公开入口”的字面含义。

原支持集成测试已含headers前abort后新id/late delta路径（http_client.rs 416–547行）；新五项专注side failure、取消退休和旧sender竞态。没有新增RPC失败所有错误类型或runtime退出资格。

## 5. 主API资料与验证范围

本次只查询primary Tokio文档。固定1.53.3 Handle页成功读取，确认try_current/spawn的runtime前件；固定1.53.3 Mutex/Sender页面工具不可达，失败未解释成API不兼容。latest页实际1.55.1可读，提供FIFO/cancel和same_channel语义说明，不能替代锁定依赖的编译测试。

来源：
- https://docs.rs/tokio/1.53.3/tokio/runtime/struct.Handle.html
- https://docs.rs/tokio/latest/tokio/sync/struct.Mutex.html
- https://docs.rs/tokio/latest/tokio/sync/mpsc/struct.Sender.html

当前Mutex文档也明确可用锁通常不yield但并非任意条件保证。故“固定一次poll Ready”的新回归要在锁定Tokio、current-thread fixture和正常协作预算下实际验证；此次不凭FIFO四字宣称在任意scheduler/预算下必定Ready，也未发现本fixture已确定耗尽预算的证据。

最后结论：当前改动可继续原normal crate TEST→scoped FIX→FMT；本审阅不豁免这些门，不增加执行数。无需为此次源码意见改动已冻结joint训练owner或重跑任何NDU菜单。
