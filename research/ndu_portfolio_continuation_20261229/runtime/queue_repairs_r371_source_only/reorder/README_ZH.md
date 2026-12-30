# Queue reorder cardinality admission — SOURCE_ONLY

## 固定基线与真实入口

固定提交 fc44989916a2832869db235845924ad403825b2d，codex-rs tree 899b9ba2c526fecd19c99c462736d79f7cbf3166。它与已全文读取的85f Rust树相同；本次另外按固定fc449路径完整读取两个生产原件，并逐字核对。未追随移动main。实际链为 app-server ThreadQueueReorder → QueuedItemService::reorder → LocalQueueStore::reorder → SqliteQueueStore::reorder；该链没有先比较请求id数与当前存储行数。

原函数先 BEGIN IMMEDIATE、检查删除fence、读取同一事务的全部排队行，再复制 stored/requested id并排序。请求明显多于或少于真实行数时，这些复制和排序没有资格意义。本修复在现有 fetch_all 后、两次复制和排序前加入8行长度拒绝，使用原 InvalidInput 文案和相同显式 rollback 路径。

## 范围与不变量

仅新增必要的 incoming.len() != rows.len() 分支。相同长度仍执行原两次复制、排序和完整多重集合相等检查，因此重复id、缺失id、外线程id的旧拒绝仍成立；合法排列按原请求顺序更新queue_order。SQL、事务类型、删除fence、每线程容量、唯一身份、记录payload、digest、revision/commit算法均不改。

这不是上游解析限制，也不是全队列读取费用的消除：RPC Vec/String 已经构建、SQLite rows 已经读取。没有添加任意固定上限或用截断/采样代替完整历史。若显式 rollback 本身失败，仍沿原 await? 传播，未混入另一个错误协议变更。

## 有辨别力的回归源码

新增独立 integration binary state/tests/queue_reorder_cardinality.rs，127行；不向生产crate配置 allocator，不改依赖或Bazel文件。现有 defs.bzl 自动注册 tests/*.rs。

用真正 StateRuntime/SQLite 三条存储记录和四条65,537字节请求id。独立测试二进制的 System allocator包装只观察此合成缓冲大小；先用 black_box(String::clone) 作阳性观察，之后在真实 reorder await 周围计数。新前置检查应为零此类复制；旧实现显式 requested_ids.to_vec() 会复制这些缓冲。它不是总分配审计、墙钟基准或上游parse成本证明。任何未预料同尺寸分配会使此测试失败而不被过滤。

同一个真实SQLite回归还检查：超量拒绝后完整记录与data_version不变；等长重复请求继续拒绝且不改记录；合法排列完整保留 id/thread_id/payload；空队列空排列继续成功。所有合成大id在观察前构造，总请求字符串262,148B；没有自然媒体或私有数据。

新测试只是 SOURCE_ONLY，未编译/执行，未宣称旧版实际FAIL或新版PASS。原 fifo_dispatch_preserves_edits_reordering_and_pagination 与 queue_operations_cannot_mutate_another_threads_messages 保留原字。

## 正常门与应用

只应用 APPLY_CONTRACT.json 中两件。生产前像必须精确 a3524dd5152b585e3322fe3d203ba7b18afd2be8 / 88,228B；新测试路径必须不存在。固定state目录完整Git listing证明原来没有tests子目录。失败时停止，不以覆盖未知文件来凑候选。

Root在独立固定源码闭包执行 just test -p codex-state → just fix -p codex-state → just fmt，然后捕获最终源码；不在FIX/FMT后复测。保留原just runner、Rust1.96.0、NEXTEST_PROFILE=local、nextest默认timeout/retry和全部crate菜单，不改features/lock/过滤器。此包没有执行请求或H派发授权。

最小变更总135行新增、0删除；生产8行、新测试127行。根目录AGENTS适用；相关祖先目录无额外AGENTS。大生产模块只做局部修正，回归置于独立短文件。0 H、0 Rust test/compile/FIX/FMT、0普通ref。项目源码及原件封于同一Git仓库不可变blob，沿Library技能的既有Git项目存储例外。
