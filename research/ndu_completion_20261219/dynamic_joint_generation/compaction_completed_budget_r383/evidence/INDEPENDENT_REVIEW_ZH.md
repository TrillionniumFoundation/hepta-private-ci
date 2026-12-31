# Completed compaction budget：独立只读窄审

状态：SOURCE_ONLY。0 编译、0 Rust 测试、0 H/provider、0 候选修改。本文不把固定源码审核写成正常门已通过，也不增加全仓 canonical 语义审计计数。

## 范围与完整身份

候选完整37件包：a451f11216255d031aa6f2cf25ed3e3eaa06a127，
1835435 bytes / SHA256 6d68ec64c8085e071c27995fa7647339f4d32a81505fa6c4dbee7792eb77810a。
固定父提交c83f9deb743e703bbfc52ea073347edbd778d373，树67fae273e066961ed9cefc46b1935dad5eb6a1c0。

本轮全文读了README、COMPLETE.patch、完整attempt模块、两个新测试、任务入口与预算实现；主compact_remote_v2.rs逐字读了生产入口至collector全部相关部分及被改的已有单测。Session大文件只读包中标出的完整相关函数/fixture构造块，不声称整份500KB测试文件全审。

| 关键文件 | bytes | SHA256 |
|---|---:|---|
| final/.../compact_remote_v2_attempt.rs | 5825 | 8faef3f02e6883f2a873db8c7b7f209f3b3bc7f3e32834129ba49aaa6a8e7a32 |
| final/.../compact_remote_v2.rs | 44811 | 217802b98995fac8c75649c4cd3202e3792d0fcc9dd34dc664b748537c58e44f |
| final/.../session/compact_completion_budget_tests.rs | 5158 | 0d6e1508b854419a640f604f7b074d0c7b0d4ffe8650db43d0c2b04771d47a71 |
| final/.../tests/suite/rollout_budget_compaction.rs | 7906 | c9da08f6f4b3b7adb48fba70cf381cebd40137dd54f4cad80bbe67d5274400a6 |
| COMPLETE.patch | 18157 | 6d0be5ed9153d79885c2406fc6616ba2b74afe31cf3136f8433b83d8885413bc |

另外从同一个固定c83提交完整fetch以下原件，补齐此前只有85f库存身份的两个调用链：

- codex-rs/core/src/compact_model_fallback.rs：blob3c4d1f24ea241885b42d3b4211b89a2f33cc04a1；2178 bytes /9455bd4a937aca6f6370b455083dee15b36e9088ec92dee09555151102330de1，全文读。
- codex-rs/protocol/src/legacy_events.rs：blob498a8e7a732185892b98b416690050be9a64c4bf；25777 bytes /872937f50000cd6b067e18ea36a367e9e614c5a2ae96c20f9ed738875bfa4f6b，读ItemStarted/ItemCompleted/EventMsg转换的完整相关实现。
- codex-rs/core/tests/suite/rollout_budget.rs：blobd9fc921348a71b85e918e9ca25e9815a75ae1b17；17292 bytes /3b5bf6deb2b76fcef6ef16fb2b1be80a9b6ae40ce6f768475c736bd01f89f391，读既有参数化异步测试与compaction budget exhaustion相关完整函数。
- protocol.rs完整blob90b686e7752f622c9cd530a9d575495fba372479亦已取回核pin；本轮只审事件/usage定义及相关既有单测，未把完整保存当全文语义审阅。

## 结论

在上述阅读范围内没有发现需要阻断源码进入正常编译/测试门的确定错误。以下是源级结论，正常门仍UNRUN。

### 完成观测、计账与错误优先级

collector只在真正消费ResponseEvent::Completed后将response_id、原token_usage与shape Result一起返回。未见Completed的EOF或stream错误仍走原错误与retry路径，未虚构完成费用。

从collector观察Completed返回到attempt同步record_rollout_budget_usage之间没有新增await；中间trace记录仍为同步调用。record_usage的std::MutexGuard在同步函数返回时释放，随后才进入sess.send_event的持久化/发送await，没有把预算锁跨await，也没有新引入与Session异步state锁的嵌套顺序。

shape Fatal原对象保存在inner Result；预算先被记录。shape与预算同时错误时，先同步warn secondary，再在RawResponseCompleted await后用compaction_output?返回原shape，budget_result?不会覆盖它。shape合法而预算耗尽/非法时，也先尝试发送原completion信息，再返回预算错误，历史安装尚不可达。

原inner_impl成功分支的扣账点确已移除，避免同一次成功completion重复扣账。usage=None不调用记录函数。上述保证针对本消费者已观察到的completion，不是跨进程exactly-once、未完成流成本估计或持久交易账。

### 重试及fallback接合

改变collector返回承载使shape错误不再作为外层stream错误，但原shape Fatal本来也不可retry；没有把它转成新的重试。

固定c83的should_retry_with_current_model仅接受InvalidRequest、UnexpectedStatus、ContextWindowExceeded、UsageLimitReached、ServerOverloaded、InternalServerError、RetryLimit。Fatal与SessionBudgetExceeded均不在其中。因此预算错误提前从attempt返回，不会因此在自动compaction路径触发另一模型fallback。

trace_attempt.record_result的as_ref→inner as_ref→slice映射保留错误引用类型；它在之后解构移动结果之前完成。未见借用跨await或错误对象被意外move后再用的确定问题。

### 取消fixture的交错与精确范围

fixture完整构造返回唯一Session Arc，原函数未将该Session Arc保留到背景task；Arc::get_mut在替换tx_event时还给出了真实前件断言。tx_event为Session父模块可见字段，子测试模块可使用。原Event没有PartialEq，测试改用完整serde_json Value相等；TokenUsage/ErrorEvent已有对应相等trait。

测试没有spawn被测CompactTask，而是在current-thread测试中直接poll同一个future。收到真正ContextCompaction ItemStarted后，接下来填sentinel之前没有再poll该future。固定legacy实现表明ContextCompaction的ItemStarted走空legacy列表，不会有一个隐含的start legacy事件先堵在预算记录之前。

第二阶段每次先poll task，再读共享budget；原算序必须先完成Raw事件链才能扣账，因此sentinel阻塞下不能达到70。新算序可先达到70且task仍Pending；drop后history未安装，sentinel与共享预算仍在。测试不等待一个必须由自身持锁后才能推进的另一个task，未见此前容量FIFO测试那种确定性自锁。

一个必须保留的范围限定：budget=70且Pending不证明future已经精确停在tx_event.send；也可能停在Raw事件持久化await。当前回归严格证明的是“completion已计账后，在可取消的Raw事件链上取消，预算不回滚且历史未安装”。不将它扩大成对具体内部channel waiter位置的观测。作者已接受这一措辞范围，未因此修改源码。

### 九个真实Op::Compact实例与API

九个参数实例分别保留零/多/一个Compaction、缺usage、provider units优先、耗尽、非法units与Completed前EOF。raw completion保持真实Option<TokenUsage>，错误及后续请求预算/历史都从真实Session路径读取，未复制预算算法。

新测试tokio::test与test_case属性顺序与同c83已有rollout_budget.rs模式一致；私有fixture、SessionTask入口和普通Event字段在已读父源中存在。此检查仍不替代编译、宏展开和正常运行。

## 不能升级的结论

- 同步warn是诊断出口，不等于一个保证持久落盘的secondary-error对象。
- channel关闭、进程终止或取消可使Raw事件未送达；未实现事件重放/必达。
- 预算记账在进程内发生，不证明存储crash durability。
- 本轮没有运行10个新测试或完整suite；所有PASS必须等待原正常门的实际原件。
