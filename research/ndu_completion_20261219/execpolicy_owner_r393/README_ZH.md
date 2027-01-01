# Execpolicy：取消后由同一 worker 完成追加与发布

状态：SOURCE_ONLY。固定生产父提交 ef53c581eb283faba7ee9b26fa64fd0caadc08be，tree 36a9dc60dddd8ed0a5e590a94372025c95b8e75e。本包没有执行候选、Rust 编译、测试、FIX、FMT、H 或 provider，也没有修改任何普通 Git ref。

## 修复内容

两个真实入口 append_amendment_and_update 与 append_network_rule_and_update 原先由异步 caller 持有一个 borrowed semaphore permit，只把磁盘 append 放入 spawn_blocking。caller 被丢弃后，已开始的 append 可以继续，而 permit 释放、后续内存 policy.store 不再运行。本包把原有 1-permit、磁盘 append 和同一 manager 的内存发布放进同一 blocking worker。调用者仍等待原 Result；停止等待不会使正在运行的 worker 丢失发布责任。

三个文件、文本 unified diff 共 406 changed lines（302 additions / 104 deletions）。旧大模块中的两个方法移到 115 行的私有 update.rs；新增 182 行独立测试文件。旧 exec_policy_tests.rs 全字保留，生产 writer、Cargo manifests、lock、normal runner 和权限判定都不改。

## 可审材料

- COMPLETE.patch：完整三文件差异；before/ 与 after/ 含准确原文。
- SOURCE_CHAIN_ZH.md：真实 Session / network caller、文件锁、取消反例和责任边界。
- TEST_DESIGN_ZH.md：四个参数化实例的真实 API、交错握手、辨别力与未执行状态。
- NORMAL_GATE_PLAN.json：Root 唯一负责的 core→full→fix→fmt 原正常门。
- SOURCE_RECEIPTS.json、SOURCE_IDENTITIES.json、READ_SCOPE.json：准确来源、完整保存与实际读取范围分开。
- TEXT_CHECKS.json、STATIC_RECONSTRUCTION.json：保存文本的身份/差异核验；这些不是 Rust tests。

## 资格范围

新测试直接调用生产 manager 方法和原文件 writer；没有测试专用 production hook、mock semaphore 或替代 append。真实独立文件锁阻止首 writer 成功返回，手动 poll 之后 drop 真 future，检查 permit 归属，再解锁并等第二次真实追加。网络 deny 与命令 allow 都覆盖；失败路径保留原 AppendRule/OpenPolicyFile 来源并证明下一次更新可用。

调用者取消后，它不会获得错误通知；worker 在其原 Result 中保留 append/add 错误，JoinHandle 已被丢弃则没有观察者。本包不增添错误侧队列。意外 panic 若发生在搬入 worker 的内存更新段，现由既有 JoinBlockingTask 边界返回给仍在等待的 caller；这是执行边界的显式变化，不称 panic 传播逐字不变。

文件 writer 原本没有 fsync，本包不增加崩溃原子性或持久化承诺。Tokio runtime 终止、未开始的 blocking closure 被放弃、跨 manager/跨进程更新、网络 proxy/cache 回调的全生命周期不在本修复闭合范围。网络运行时规则可能先于持久化已被应用，不能从这里的旧窗口推断真实权限绕过。

## 覆盖口径

这是已审生产文件的修复，没有新增 canonical 语义信用。Root 已接受的 fixed85 基数为 1984/3898、remaining 1914；本包保持该口径。固定 main 8849d1af11a157f8d8a7fb8965f1df3048d6e9c7 的 exec_policy.rs 与本 before 同字，身份来源见已接纳 command/effect7 packet 3a8960775e0f9a29ce1773cf679052092ea62e09；这不是最新 main 全仓审计。
