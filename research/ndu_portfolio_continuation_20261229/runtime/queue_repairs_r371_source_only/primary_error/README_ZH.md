# Exact queue dispatch 双错保留 — SOURCE_ONLY

## 固定基线与被修路径

固定fc44989916a2832869db235845924ad403825b2d / codex-rs tree899b9ba2c526fecd19c99c462736d79f7cbf3166。完整原 service.rs 为55a7636525b629027396f1e53e66e9f6095ba428，81,745B；本次固定路径GET与已审85f原字相同。

真实 start → dispatch_one 在同 self.queue 上获取内核process_lock并claim精确binding。Acquired分支调用 persisted_turn_for_client_id；若rollout读/解码失败，旧代码先 release_client_binding_dispatch(...).await?，因此release失败会丢弃原 QueueServiceError。这里是正常caller可到达路径，不是跨store传lock的库边界假设。

## 最小修复

新增 QueueServiceError::DispatchReleaseFailed { primary: Box<QueueServiceError>, cleanup: ThreadStoreError }。原primary整对象移入Box；cleanup整对象移入独立字段。primary标为source，Display保留两项。release成功时原error直接返回，不改变其原variant/内容。

dispatch_one只在原错误分支将一次await的结果匹配为 Ok(()) 或 Err(cleanup)；仍且仅调用一次release，仍借用同process_lock，仍consume原lease。未引入retry、额外锁、恢复调用、强制解锁或成功输出。Expired、Unbound、Core admission、owned guardian、TTL及未知effect语义都不动。release错误不被解释为“确定未发生”：如果真实backend在提交后报错，仍保留该错误及原有恢复合同。

这里保留的是函数现有 QueueServiceError对象。现有rollout helper已经把底层IO/serde错误格式化入Storage(Internal.message)；本包不声称修复或逆构造此前已丢失的底层对象。

## 可达回归源码

复用现有 FailDeleteOnceQueueStore 的完整 QueueStore代理，四个原构造器默认无release故障；仅增加一个 Mutex<Option<ThreadStoreError>> 的一次取出注入，原计数依旧在真实方法入口增加。未修改trait、LocalQueueStore、SQLite release或Core。

两个新集成回归都构造真实test_codex/StateRuntime，先只用Weak::new() staging service做exact reconcile，避免自动wake改变交错；保存真实绑定后追加损坏rollout，再经带真实ThreadManager的 service.start → dispatch_one 执行。没有只调用错误构造器的替身测试。

双错例要求：原Storage/解码主错和注入Unsupported cleanup同时可读，Error::source保留主错显示；release调用总数1，队列项目全同，mock provider请求仍只有原seed一次；真实reserve查询显示binding仍Dispatching。成功release对照要求：原Storage/解码错误variant保持，release次数1，绑定回Queued。全部测试定义UNRUN，未模拟完成科学资格，也未运行任何provider。

## 公共错误兼容与caller

固定fc449 GitHub代码搜索返回4个使用文件，其URL均明确绑定该提交：service实现、lib re-export、queue_service集成测试、app-server thread_queue_processor。它是调用定位工具结果，不伪称全仓穷举证明。当前实际app-server queue_error有fallback Internal分支；新组合variant沿该分支保留primary优先级，不改JSON-RPC schema。调用者若在仓外对公开enum做穷尽match，需加入新variant；完整Rust normal gate仍是最终编译验证。

未修改HCSN NduCredit、canonical身份批准规则、消息原payload/digest、compatibility未绑定dispatch或跨store能力。新回归验证release调用前失败后的一个具体状态；不扩称所有取消/崩溃路径已修。

## 应用与正常门

APPLY_CONTRACT给两件完整前像/后像和精确patch，合计156新增/3删除（159 changed）。现有大模块只增加最小错误variant和原分支修正；测试复用已有夹具，无新依赖、源码schema或builder注册。

Root独立固定基线执行 just test -p codex-queue-extension → just fix -p codex-queue-extension → just fmt，再捕获；不在FIX/FMT后复测。保留Rust1.96.0、原just/nextest全部crate菜单/timeout/retry，失败保原件，不重命名追绿。未修改common/core/protocol，未因此请求全workspace测试。其他调用者源已保存供Root编译闭包核验；不把源码阅读当已有通过资格。

0 H、0候选执行/模型/测试/编译、0普通ref。完整SOURCE_ONLY包与原始Git读取回执不可变保留。根目录AGENTS有效，相关祖先无额外AGENTS；项目源码按Library技能的既有Git项目例外留在仓库。
