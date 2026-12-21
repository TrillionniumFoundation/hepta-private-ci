# F46-01：外部会话导入 writer 的清理责任

## 结论与实际状态

本包提供一处生产 postimage 和一份独立测试源码，修复新建外部会话导入在成功取得 writer 后的普通错误与取消清理责任。固定基准是 9b849ab60cb26677831b3fcac409317093e9585e。生产原件 Git 85bb8f2baf4e67a310e3b0b5e20d8cf7246c8735；候选 Git 09a5aa32bd3951ab6b9aeefa4623b1721c9dc4a8；新增测试 Git 72416dcc2049ce7e81baa2b062ef762828438a2f。当前仅静态源码与普通文件完整性核验；未编译、未运行项目测试、未调用 H、未改任何 ref 或 F44 工作树。692 项元数据检查只验证文本 patch 精确重建。

## 真实消费链与原问题范围

原 session_importer.rs 264–329 区分 New 与 Existing；New 经 create_session_import（331–369）进入 persist_session（403–612）。Existing 的 append_existing_session、checkpoint semaphore 与 source identity 仍走原分支。本次只移动 persist_session 最后写入阶段，不修改配置读取、离线默认模型信息、fresh ThreadId、输入过滤、时间/标题/connector 元数据、导入 ledger、观察主机、并发上限或访问资格。

原554–565成功 create_thread 后只有追加失败分支执行 discard。元数据、持久化、shutdown 的 Err 由问号直接返回；正常等待处的 future 取消没有对应 owner。这里描述的是普通本地资源生命周期缺口，未进行旧实现失败复现。

ThreadStore 原合同（112964b503ded380ea45eed2ae21ca8415218b2b，146–158附近）区分 shutdown 的刷盘关闭与 discard 的释放 live writer并保留已持久数据。Local 后端（3c48136272acd090451d200dbeb4020d5cf147d2）25–38建立并注册 writer，201–217的 discard 仅释放原线程资源；354–364的 append 已 record+flush。因此测试不能把“尚未执行显式 persist”误称“历史一定没有落盘”。

## 候选的责任转移

persist_session 保留全部输入准备，只调用内部 persist_imported_session_to_store。该内部函数是真实生产调用点，也是普通回归的被测入口，不是仅测试 guard 的仿制流程。成功 create 之后、下一次 await 之前建立 ImportedSessionWriter。创建失败保留原错误，不取得清理责任。

原四阶段以同一顺序和同一参数执行：非空 append、metadata(include_archived=false)、Standard persist、shutdown。四种原 sub_error_type 与 message prefix 均保留。全部成功后才解除 owner；普通 Err 先清理，再返回原错误，cleanup 错误只记录诊断，不替换原失败。

在 Tokio 运行时内，owner 在清理任务首次 await 之前将 store Arc 与 fresh ThreadId 转交给单个任务；原 importing future 等待其 JoinHandle。如果该等待随后被取消，丢弃 JoinHandle 只分离任务，已转移的 owner 不会在父 Drop 中再发第二次 discard。直接在阶段等待处取消也由 Drop 发起这一相同清理路径。显式 Err 在无 Tokio executor 的调用环境仍保留直接 await discard 的能力。

Tokio 官方 JoinHandle 文档说明 drop 后任务继续运行；Handle::spawn 以运行时仍在运行为条件。参考 https://docs.rs/tokio/latest/tokio/task/struct.JoinHandle.html 与 https://docs.rs/tokio/latest/tokio/runtime/struct.Handle.html#method.spawn （本次页面标示1.55.0；这不等于本项目实际锁定/构建版本，实际编译由 ROOT 原 gate 验收）。

## 保证边界

- owner 只从 create 返回 Ok 后开始；不声称修复 create 内部尚未返回时的取消。
- 正常 app-server Tokio runtime 仍需可调度；runtime teardown、panic/abort或 discard 自身失败不产生虚假的成功回执。
- Drop 请求清理不等于后端已经结束；候选取消测试必须等待包装器在原 LocalThreadStore.discard_thread 返回 Ok 后发送的完成信号，再正常 resume。
- 不删除 durable history，不调用 hard delete，不改原 fence、owner、权限、UNKNOWN、云作业或外部协议。fresh import writer 之外的资源不在本修复范围。
- 该责任持有者覆盖新导入的最后阶段；既有会话追加路径和整个 app-server 所有退出点并未因此获得更广保证。

## 有意义回归与构建连线

独立 session_importer_tests.rs 有5个测试函数、10个有限普通场景。真实 LocalThreadStore 保留其 writer lock 和文件历史，合法包装器只在原操作入口提供 Notify 等待或普通 typed Err，再转发原 trait。测试检查完整操作顺序、错误二元组、真实历史与正常重开，不仅检查 mock计数。包含正常完成；Append/Metadata/Persist/Shutdown四个普通错误；Metadata/Persist/Shutdown三个取消点；清理已经开始而父future再取消；create普通错误无清理。

专用测试文件通过原模块底部 cfg(test)+path 引入，不新增公开 API、依赖、include_str、fixture文件或 BUILD 数据项。Cargo已有 anyhow/tempfile/pretty_assertions/tokio/codex-thread-store/state/absolute-path 等依赖；root defs.bzl 331、393–419将 src/**/*.rs 编入原 crate/unit harness，现 app-server BUILD 使用该宏。差分共604条增删行，其中测试 wrapper 的 trait forwarding 为机械适配；生产仅113新增/24删除，整体仍为一个可审的 writer 责任修复。

ROOT 应先核当前隔离工作树目标原 bytes/SHA 与新增路径不存在，再运行 GATE_AND_BUDGET_ZH.md 原 recipe。任何 formatter/fix 的实际后像另存，不用本静态 pin替代实际构建回执。B47已读22件与当前 partial 范围保留，未因本修复增加全仓覆盖。
