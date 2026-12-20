# scoped nextest 缺少 codex CLI 的静态定位

结论：两份 native terminal capture integration 测试依赖真实的跨 crate `codex` CLI。当前 `just test -p codex-hepta-agentd` 的 runner 保留原 package 选择，没有为这项 runtime binary 依赖增加构建步骤。最小即时处理是在同一已准入 checkout、同一 Cargo target/profile 设置下正常构建 `codex-cli` 的 `codex` binary，然后继续原 `just test` 门。无需跳过测试、改变断言、放宽权限或把原失败改成通过。

## 1. 版本和本审阅的实际范围

正常 Git PR8717 元数据给出当前 head `ddba7faeeb747d6cc4483787eaefa03758c7400b`。在这个固定 head 全文读了 11 件 / 99,038 字节 / 2,652 行，共 17 个完整可见段。所有 11 件的 blob 也与原 9b849 相同，因此它们不是本次 F21 任务 owner 修改新引入的代码。没有将这些补读重复计入全仓覆盖。

ROOT 报告原 job `1a295034f19-d253-9ff` 已完成约 44m31s 构建并进入 327 项测试，随后出现缺少 `CARGO_BIN_EXE_codex` 和 sibling `target/debug/codex` 的 integration 失败。本 agent 没有读取原 job 的完整 native 日志，未独立确认原 job checkout head，也不从中推断该整批最终 exit/status。这里给出的是当前源码依赖链和与该错误相符的机制。

## 2. 两个 integration 测试指向同一个 helper

| 消费者 | 固定 blob | 依赖入口 |
|---|---|---|
| hepta-agentd/tests/native_terminal_capture_driver.rs | 075e1fccc8f57b58cc6e1279f2f0fbe752cb5e4e | 24–25 行 include driver host；52 行 DriverHost::start |
| hepta-agentd/tests/native_terminal_capture_durable_driver.rs | 75046549cfaf19475dcca8740bdde83433fca52b | 25–26 行 include 同一 host；40 行 start |
| tests/support/native_capture_driver_host.rs | f4e4ebdf30e5df9b0a806e483aceac5b86475e78 | 190–201 行定位并要求真实 absolute file；212–218 行用于实际 daemon Arg0DispatchPaths |

helper 查找顺序是：`HEPTA_COGNITIVE_TEST_CODEX_EXE` 明确路径；Bazel 环境的 `codex-rs/cli:codex` runfile；否则 `codex_utils_cargo_bin::cargo_bin("codex")`。解析结果必须是绝对路径并且是文件。没有自动下载、从 PATH 随便选一个可执行程序或在测试中临时运行 cargo 的回退。

`codex-rs/utils/cargo-bin/src/lib.rs`（10b2bf6ea20dea2b1f588cf52b437c3c8773bbb1）38–74 行先查运行时 `CARGO_BIN_EXE_codex`；普通 Cargo 路径再从当前测试可执行文件所在目录，去掉末尾 `deps` 后查同级 `codex`。93–117 行要求环境给定路径能解析到实际文件。Bazel 的声明 runfiles 边界不应被 Cargo 路径替代。

若错误确实在这个查找处发生，start 会在 212 行启动实际 Agentd task 前返回，但 51–189 行的临时目录、registry、stores 和 fixture 初始化已经发生；不能概括为整个测试完全没有运行或没有任何临时状态。此时也不能声称其后 physical driver/Observer/持久恢复断言已验证。

## 3. 为何原构建范围没有生成 CLI

根 justfile（a215a76cf407ace9715bca39c20497014e7dd4dc）1 行设置 cwd 为 codex-rs，88–93 行的 test 只经脚本调用 nextest；`NEXTEST_PROFILE=local` 是 nextest 执行 profile，不能误解成 Cargo `target/local` artifact profile。

`scripts/run-nextest.py`（1ed63abe84267b320cbfb0123a70aac5507f4595）222–272 行始终保留原 test package/feature 选择；scoped 路径只生成 `cargo metadata --no-deps` 并注入 `--cargo-metadata`。其中没有 `cargo build -p codex-cli --bin codex`，也没有注入 binary 路径。`HEPTA_NEXTTEST_FULL_METADATA=1` 只恢复 full metadata 策略，不能自行补 runtime executable。

`codex-rs/hepta-agentd/Cargo.toml`（75b207828f8d29d9eab70aed62ece44ddbf05337）26–34 行只定义 agentd 和 browser 两个 binary，113–126 行 dev dependencies 含 cargo-bin helper，没有声明 CLI executable 的构建前置。`codex-rs/cli/Cargo.toml`（d45ac40321acadbd50dd402641ad94e34fa5fc3f）2、9–11 行把 `codex` binary 放在 `codex-cli` package。给 agentd 的原 package 选择加 `--bins` 仍然只选 agentd 自身 binary，不会替代选择 CLI package。

与之相对，`codex-rs/hepta-agentd/BUILD.bazel`（214cf7e4816da92da7bf18a8a49f78a056791fdd）23 行已经有 `extra_binaries_non_windows = ["//codex-rs/cli:codex"]`。这证明仓内已有明确的跨包 executable 依赖意图；本次没有运行 Bazel，也未对宏实现补充新的执行验收。

## 4. 最小正常恢复方案

若 ROOT 原 gate 使用普通 native debug 构建，在原隔离 checkout 的 codex-rs 目录和原 Cargo target-dir 环境下，先正常执行 `cargo build -p codex-cli --bin codex`，记录实际 source head、构建 exit、artifact 路径/身份；然后继续原 `just test -p codex-hepta-agentd` 及原参数。这里的 cargo 命令仅是构建；测试仍由 just test 运行。

若原 gate 使用其它 Cargo build profile、target 或 target-dir，CLI 必须与其匹配；不要把 nextest `local` profile 当 Cargo profile。最可靠的自定义布局接线是以正常 Cargo build 返回的 artifact 绝对路径为依据，再用 helper 已支持的 runtime 路径入口；不能猜目录、复制旧 commit binary 或替换成无关已安装 CLI。具体 host helper 支持 `HEPTA_COGNITIVE_TEST_CODEX_EXE`；通用 cargo-bin helper 支持 `CARGO_BIN_EXE_codex`。普通同 target/debug 布局通常不需任何覆盖。

原 job 的缺失依赖失败保留。CLI 构建成功只关闭 executable availability 这一前置条件，后续原 integration 断言、完整 crate 结果和现有门槛仍需实际执行。没有理由把测试改为 ignored/skip，或绕过其真实 source-built binary 要求。

## 5. 持久修复建议与成本边界

这项依赖应进入构建准备流程，而不是 Rust 功能测试在缺 binary 时调用 Cargo。最小 CI/worktree 修复是显式 build CLI 前置。若要求干净 checkout 中单条原 `just test -p codex-hepta-agentd` 自动成立，则在 runner 的独立构建准备阶段登记 `codex-hepta-agentd → codex-cli/codex`，保留原 nextest argv/selection 和失败码。

准备阶段应在 scoped/full metadata 两个分支共同执行，否则 runner 225 行的 early return 会绕过前置。只对本仓正确 workspace 和明确 package 声明生效，避免把测试里另一个临时 workspace 或未知 package glob 当成本仓。正确处理 Cargo target-dir/target/build-profile 与 locked/offline/frozen 配置；不要把 nextest 特有参数或 agentd feature 名盲目传给 CLI。复用 archive/binaries metadata 的运行要尊重已有 artifact 身份，不能偷偷重编一套替代品。

无需新增普通 `codex-cli` dev-dependency：普通库依赖不是这份可执行 artifact 的显式交付合同，还可能增加构建图成本；本次也未准备 Cargo.lock 或 MODULE.bazel.lock 变化。若未来实际改变 Rust 依赖，再执行根 AGENTS 要求的 just bazel-lock-update。不要采用无必要的全 workspace 构建来掩盖一个具体 runtime binary 前置。

现有 scripts/test_run_nextest.py（cb540339db69ebc7a893129ff19406eb966af029）主要验证 metadata 策略、原 filter/feature 和失败传播，fixture 是单个 library crate，没有 consumer→另一个 package binary 的正常生命周期用例。长期修复应增加一个小型双 package 正常测试：先准备 producer binary，再运行 consumer 测试，保留原 selection/失败传播；另核 full metadata 开关、显式 manifest 和自定义 artifact 布局。这里所有测试均未运行，只有静态方案。
