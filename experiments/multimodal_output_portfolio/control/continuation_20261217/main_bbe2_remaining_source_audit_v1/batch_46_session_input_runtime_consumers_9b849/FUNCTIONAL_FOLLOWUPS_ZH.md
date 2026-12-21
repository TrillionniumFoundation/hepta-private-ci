# B46 普通功能修复设计与原门

## F46-01：直接导入writer的成功后责任

目标原件：`codex-rs/app-server/src/external_agent_migration/session_importer.rs`，Git `85bb8f2baf4e67a310e3b0b5e20d8cf7246c8735`，24785字节。报告及CROSS_BATCH_CONTEXT_READS已绑定Store合同、LocalThreadStore共享entry和真实shutdown/discard路径。此前F44五目标不含该直接消费者。

最小生产方向是为成功create之后至成功shutdown之前的唯一writer责任建立一个明确owner，不改导入数据、标题、source、metadata、idempotency、并发限制或原错误分类：

- create成功后立即取得guard，字段仅为store的Arc、这次thread ID、cleanup责任状态。不得在create未成功时臆测writer已经取得，也不得对其它thread做清理。
- 把现有append错误的discard与metadata/persist/shutdown错误归入同一退出责任，保留原sub_error_type和原始错误。显式错误路径与Drop只能有一个cleanup owner；不能因两者都跑而双discard，也不能因过早disarm后await被取消而丢责任。
- 正常shutdown得到Ok后才解除guard。本地shutdown的Err可能发生在map remove之前；必须保留该错误并处理仍归本操作的资源，不得将该Err改写成成功。
- 使用原Store的discard语义：释放live资源，保留已durable历史。禁止用delete_thread、清目录、重置租约、放宽权限或盲目重放导入替代资源收尾。
- 如沿用F44的当前runtime detached cleanup模式，合同只承诺对应明确等待点的清理请求/owner交接；runtime teardown、调度未首poll、backend内部create半完成仍须明确未证明。没有正常终态时保留UNKNOWN，不能写成所有退出均已关闭。

不建议直接把此函数改成LiveThread高级API而不核行为差异：它可能额外观察/投影metadata，改变导入器目前显式传入的source/timestamp/name与raw rollout处理。选择复用guard应只抽出资源责任，不带入新的科学或导入菜单。

### 必须有的正常回归源码

合法测试adapter应包住原InMemoryThreadStore或LocalThreadStore，调用真正的导入函数并在既有typed操作上用Semaphore/Notify控制等待。断言应可观察资源归属，不只检查布尔变量：

1. 正常create→append→metadata→persist→shutdown完成：导入thread及数据正确，shutdown一次，discard零次。
2. 分别在append、metadata和standard persist返回普通typed Err：原错误stage保留；cleanup一次；同一store不再保留本次writer；已durable原始历史仍在。
3. 正常初始化已成功create且在metadata或persist合法等待点取消提交future：cleanup owner得到调度并释放对应资源。不能以abort调用返回替代释放完成的观察。
4. shutdown明确Err时保留失败回执，清理不得误报成功或重复执行。只观察本次writer；如果测试adapter允许另一代owner，它的identity保护必须单独明确，不能靠thread ID猜归属。
5. create本身返回Err：不得discard未取得的writer。并发、重复session identity与只append已有thread的旧分支原行为保持。

这些是待实现/待运行的普通回归要求，不是本批已经通过的测试。ROOT负责最终具体postimage、检查当前main漂移及原门；本包没有生产postimage或项目执行证据。

## F46-02：保留原URI path convention

原实现 `codex-rs/core/src/turn_diff_tracker.rs` Git `06a2cd022e9c71daad1e3d3973ac2fb538255a0f`；原测试 `turn_diff_tracker_tests.rs` Git `27af3ff32b9179a673fbf59151a09e5b84a04846`。正常PathUri上下文 Git `a4731dfcc7a0ca9f0d93cb018df862039460b306` 只作有限相关段阅读，本批不追加其全文信用。

最小方向是在Git header格式化入口保留PathUri语义。Windows目录分隔符可转成Git的斜线；POSIX文件名中的字面反斜线必须保持为该名字的一部分，并按Git文本header的引用规则输出。不要以执行主机的cfg代替URI本身convention，因为此tracker显示远程Windows路径。不要改变baseline/current文本、revision cache、exact-delta admission或rename合同。

普通回归应分别覆盖本地POSIX与foreign Windows的合法路径、空格/Unicode、正常rename与多environment展示。对可用平台，生成diff再由原合法测试helper应用到临时测试工作目录，核相同文件名和内容；非当前平台的grammar层可以纯字符串断言。不要把不同路径都渲染成同一个展示名，也不要把路径渲染测试变成网络或攻击流程。

本设计仅修normal path identity。没有运行生成diff、没有探测写入位置，也没有声称现有路径错误可以用来突破权限。

## 原构建与测试约束

根AGENTS原件 `faa57cc0db48123e1011f1eb47692cd3bbbcfc3a` 已由ROOT和先前批次读取；必须保留just入口。F46-01目标属于app-server，F46-02属于core。候选完成后应依次正常 `just fmt`、按真实crate限定的 `just fix`/Clippy与 `just test`，最后按ROOT要求覆盖相关完整crate或workspace；不能用直接cargo test冒充规定门。

本设计不新增Cargo依赖，因此没有预填lockfile变化。如果实际实现确需依赖变化，必须回到仓根正常 `just bazel-lock-update`，把MODULE.bazel.lock真实变化同提交，不以静态编辑代替生成。Windows/跨平台行为只按实际运行平台报告，没运行就明确未验证。

不调整原deadline/retry/并发或跳过失败测试；不使用已失败旧job的标识发起新执行。原F36的六个std-only构建和110正常断言只属于F36，不是这两项Rust crate门的证明。F44当前独立worktree/原justfmt启动状态也不外推到本包。
