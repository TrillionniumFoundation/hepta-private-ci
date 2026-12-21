# F44：初始化持久化所有权及九个普通生命周期回归

## 当前可交付结论

本包把 B44 的最小两文件生产提案接上了具体 Rust 回归源码，共五个目标路径：两个生产文件、一个既有 Core 测试 fixture 文件、两个新测试文件。所有源均以固定 main `9b849ab60cb26677831b3fcac409317093e9585e` 为 preimage。当前状态是**静态完成、尚未编译和运行**；ROOT 仍是唯一实际 gate、生产应用与 Git ref 写入者。

优先使用 `FUNCTIONAL.minimal.patch`。它与保留的 `FUNCTIONAL.patch` 产生完全相同的五个 postimage，只把替换区间中未变的行保留为上下文；实际普通文本回放已逐字一致。最小差分为增加 705 行、删除 30 行，其中 637 行是两个新测试模块。可分为 thread-store 的 498 行变更和 Core 的 237 行变更审阅。这里的“回放”仅指文本 patch，不是 Rust 编译或测试。

B44 原 DEL `db48feb866ceb1c035a4ee7f6cab17c8187b5bd6`、两个原 postimage、报告和失败边界均保持原字节。本包没有覆盖它们。

## 生产逻辑复审

`codex-rs/thread-store/src/live_thread.rs` 原 Git `2f043800f252f1d32e1b22c4496fe42cec78f2be`，新 Git `3cb5a40b2f59bd74ad5aac18f65ab3a6b73611ff`。新文件相对 B44 的 `366a060ab543ac7d2dfe610efc56d65f1fd42a6f` 只增加 cfg(test) 的 sibling test-module 声明，生产逻辑完全相同：

1. inherited-context helper 在 create 成功后立即持有现有 InitGuard，append 正常完成才 commit。
2. resume(None) 在 backend resume 成功后先构造相同 LiveThread 并持有 guard，再等待 history 和记录 metadata；这些状态尚未向外部 consumer 发布。
3. 两个显式 Err 分支先解除新增 guard，继续原 discard、warning 和原错误返回，不追加异步重试。

`codex-rs/core/src/session/session.rs` 原 Git `c96cadf1d2300b2bffe807e5f4f89acece375e4e`，新 Git `e0e6a04af83b56312bf7a09f955acb446e839ffc`，与 B44 postimage 完全相同。persistence 子 future 直接返回 InitGuard；ephemeral 返回空 guard；join 接收并转移同一 guard。原 session_result 的正常 commit 和错误 discard 分支不变。原 923–1003、1063–1071、1701–1709 行给出相应 preimage 控制流。

原资源责任仍来自 `LocalThreadStore.live_recorders` 与 writer entry；仅丢弃 LiveThread handle 不代表 store 中已登记的 recorder/WriterLockGuard 消失。已有 guard 的 Drop 依赖 Tokio runtime，异步发起 discard；本补丁沿用这一合同，没有提高其终态保证。

## 六个真实 LocalThreadStore 回归

新 `live_thread_tests.rs` 是 `live_thread.rs` 的私有测试子模块，451 行，Git `33117b9af17c7c2b585d9531f5fed870c9d9bce9`。

ControlledStore 委托现有 LocalThreadStore，仅在合法 append 或 history-load 入口提供受控等待/固定 typed Err，并记录实际 discard 调用。所有必需 ThreadStore 操作均保留既有签名；hard-delete 查询及 durable-fencing capability 显式委托原 store，不以默认成功替代。fixture 使用临时目录、已有 SqliteConfig::new_for_testing、现有 Legacy 历史和正常 UserMessageEvent。没有网络端点或模型调用的测试 adapter。

固定六例：

- inherited 初始化正常完成：SessionMeta 的 inherited ordinal、完整已追加后缀保留，正常 shutdown，不发生 discard。
- resume(None) 正常完成：完整 StoredThreadHistory 与先前正常持久化内容一致，正常 shutdown，不误清理。
- inherited append 正常等待期间取消：先观察 entered，再 drop 实际 pinned 初始化 future；**等待真实 backend discard 成功返回**之后，才检查可重新 create 并正常关闭。
- resume history-load 正常等待期间取消：同样等待真实 discard 返回，完整历史保持，再经原 resume/shutdown 正常重新打开。
- append 返回固定 Internal Err：原 typed error 保留，cleanup 仅一次。
- history-load 返回同一固定 Internal Err：原 typed error 保留，cleanup 仅一次，完整历史保持。

新测试默认使用 Tokio current-thread 测试 runtime。在不应额外 cleanup 的分支，测试除比较调用次数外，还检查所有返回 handle 已释放后 wrapper Arc 只剩测试持有者。这样在单线程受控测试中，错误排队但尚未执行的 guard cleanup 也不能被“计数仍为零”误认成正确。两个取消例的阳性资源断言仍依赖实际 cleanup 完成信号，不以 Arc 计数或取消请求替代 backend 终态。

这些新增本地例固定使用 Legacy；既有 LocalThreadStore 的 Legacy/Paginated 正常回归随原 crate gate 一起运行。本包未预先声称新取消例已覆盖全部 paginated backend 行为。

## 三个真实 Session::new 回归

新 `codex-rs/core/src/session/initialization_persistence_tests.rs` 为 186 行，Git `4819dd9504a45d1f0dd339039e968ac19174a029`。它调用真实 Session::new，不另复制一个测试专用 join 来代替生产 consumer。

既有 Core 测试文件 `ba89f165cc7b30b1947907acbe5a5f62ae5ec3e7` 的 postimage 是 `82573165c4f16ba9f64c618ebd17823c94b4fd29`。修改仅给原 make_session_with_config_and_rx 增加一个私有 typed overrides 层，允许传入已有 ThreadStore 与 ExtensionRegistry，并声明新测试子模块。原 helper caller 均继续使用 Default overrides；默认仍是原 LocalThreadStore 和空贡献列表，没有新生产 API。

等待点使用已有 `McpServerContributor<Config>` 与 `McpManager::new_with_extensions`。contributor 只等待 semaphore，随后返回空贡献列表，不启动 MCP server。原 `core/src/mcp.rs` Git `9bb1678e71d4a90b2b8b8a638023c29af461de33` 的 runtime_config_with_context 会 await contributor；原 `ext/extension-api/src/contributors.rs` Git `c2c41b7812a8b20464ebacac1797d851633c9837` 106–113 行和 registry Git `f92963b535671a4149450fc8f9454f047be8f699` 给出接口与注册入口。

固定三例：

- 所有初始化正常完成后，Session 仍拥有 persistence，正常 shutdown，没有误 discard。
- MCP resolution 正常等待时，先观察 contributor entered 和现有 InMemoryThreadStore 的 create_thread=1，再 drop 实际 Session::new future；必须观察完整调用表恰 create=1、discard=1，其余为零。
- ephemeral 初始化在同一等待点取消：完整存储调用表仍为 Default，没有 writer 可清理。

InMemoryThreadStore 的 create 实现在取得 mutex 后递增调用计数，并在无后续 await 的同一 poll 中完成；LiveThread::create 与 persistence 子 future 在这个返回点之后也无等待，直接构造并返回 guard。因此 current-thread 测试在观察到 create=1 后取得的是已完成 persistence 分支，而不是根据墙钟猜测其进度。该说明依据原 in_memory.rs Git `ac465b6c995b1e8576db04d6782ad4dc583cc0b1` 539–577 行及生产调用段。Core 例只声明 in-memory backend 的完整调用责任；真实本地 writer 的释放由前述 LocalThreadStore 例检验。

## 明确保留的界限与执行门

本包只覆盖已成功获得 live writer 之后的三个已定位等待区间。backend create/resume 内部尚未返回时的取消、已进入显式清理 future 后再次取消、runtime/进程退出、远端未知任务终态，仍不在此修复的保证内。现有 cleanup Err 不变成重试许可。

适用根 AGENTS Git `faa57cc0db48123e1011f1eb47692cd3bbbcfc3a`、两个 Cargo/BUILD、原 justfile/nextest/wrapper 身份均列在 SOURCE_CONTEXT_MANIFEST。新测试使用已有依赖，没有 Cargo、lockfile、Bazel 配置、授权、资源 profile 或生产 deadline 修改；没有 include_str/include_bytes 等新编译期文件读取。

GATE_AND_BUDGET_ZH.md 给出原 just fmt、scoped just fix、两 crate just test 及 core 改动要求的完整 just test。新增九例的等待上限是固定 10 秒，原 nextest 30s×2 / 1 次 retry 未改。编译是否通过及实际测试结果等待 ROOT 正常执行；可选 peer 仍未在本包预填。

对用户研究目标，本改动的贡献是可靠的会话持久化生命周期。encoder、四输出 forward、递归 NDU、数值权重和 Hepta cell 的集成仍以各自独立消费者与执行证据判断；对话历史 checkpoint 的成功不能自动提供模型训练或权重冷加载证据。
