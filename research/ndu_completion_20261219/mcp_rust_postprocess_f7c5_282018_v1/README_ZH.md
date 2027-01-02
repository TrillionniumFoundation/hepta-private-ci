# MCP 原成功 TEST 的独立正常后处理：SOURCE_ONLY

## 唯一目标与原事实

新 operation 为 `ndu-mcp-postprocess-f7c5-282018-r399-v1`。它只接续原正常 FIX、FMT，不重新进入 TEST、fixture producer 或 runtime-binary producer。源码当前未执行，CI 未派发，普通 Git refs 未修改。

原 GitHub run `53302934492` / artifact `18469550824` 的完整 ZIP 为 14,988,831 B，SHA-256 `4ead045ead46dd4e5bbd56cf0993203da4da6a3eacd6b267cffbd007261699fc`。本次从既有 Library 正常恢复同字原件，逐件读完 327 成员并检查 CRC/长度/SHA；这只是保存数据接合，0 Rust、0 controller、0 CI。独立 root 的原 1,093 项接合也已保留，不在这里重跑。

原 `053_TEST_MCP` 实际命令为 `just test --locked -p codex-mcp-server -p mcp_test_support`。原返回 exit 0、两个 outer stream 完整、所属进程组已确认消失；stderr 原文记录 30/30 PASS、0 skipped。测试前后八个目标和完整 Git 状态一致。原 owner 因 `successful nextest command produced no JUnit` 失败，原 FIX/FMT 从未进入。

**原控制器不能恢复成 PASS。** 原 README/owner 要求 TEST 后成功保留 JUnit 才继续；该实际产物缺失，本任务不补造或重建。新任务是另行授权的 postprocessing-only successor，以原 TEST 的完整实际返回/流和其原 clean source 作为来源。它的成功状态只叫 `MCP_POSTPROCESS_COMMANDS_COMPLETED`，不是原测试门通过，也不是新 postimage 已测。

## 同一源码身份，两个正常阶段

新完整 checkout 固定为：

- commit `f7c5e634e53093a3ef98ea9855291c8f8da553fa`
- tree `2685631298fe848b03121e57314f82887ae5c41c`
- formatter base `997f0df8c5ac31682e6be14da39af9f1e38ecbcb`
- base tree `88ca725229f9dd5d0584e2b2a9853d356c217d89`

不是最新生产树的重复测试，不应用 overlay，不重写 HEAD/index，不搬用旧目标目录。

唯二正常阶段完全保留原 argv、cwd 及单阶段上限：

1. cwd 新 checkout 的 `codex-rs`，`just fix --locked -p codex-mcp-server -p mcp_test_support`，2,400 秒。
2. 同 cwd，`just fmt --base 997f0df8c5ac31682e6be14da39af9f1e38ecbcb`，600 秒。

原 justfile 中 FIX 是 `cargo clippy --fix --tests --allow-dirty {args}`；这里的 `--tests` 是编译/检查测试 target，不是调用 nextest 或执行测试体。正常依赖编译/build scripts 保留。FMT 仍是原 `scripts/format.py`。两命令都不增加 retries、filter、feature 或自造 binary。

原 Linux setup、toolchain Rust 1.96.0、just 1.51.0、nextest 0.9.111 版本观察及 paired V8 build archive setup 继续使用原来源。nextest 只做版本观察，没有 TEST 调用。无 model、optimizer、HIA、训练调用。

## 原始 TEST 来源消费

`TEST_REFERENCE.original.packet.json` 为 1,495,240 B / `b8931441880c36507eb22abcb316a09a151cc7269e0b5c00f692e01f89165db8`，含 88 件原字节 base64，包含完整 RESULT、原控制/config/workflow、TEST 意图/返回/完整双流、五份 clean snapshots、前后八份目标、测试前后 15 条原命令意图/返回/流。原 RESULT 自身为 624,462 B / `f393c9cf48c7df5819a0b5f3b88f9f3b6ec7563721ce977ab5959c970b2df4d2`。

`ORIGINAL_ARCHIVE_JOIN.json` 为 51,482 B / `ffa92c2bf87a366f989d558bae4dd5c150f0117dd1ee77401a8467e21a678288`，完整列出 327 件原成员的长度/SHA/CRC 与本次保存数据接合范围。它不是补造原 CI 的记录。

新 `validation_reference.py` 在任何 FIX/FMT 前逐个解码和核验完整 packet，保当前成员、完成成员和每项检查；原失败对象被原样保留。它核原 67 条命令完整返回、固定 TEST 实际 argv/双流、原前后 clean source、原 8 targets，然后把新 BASE 的同 Git commit/tree、clean index/status 与八个完整字节 pin 接合。不会要求跨主机 inode、cache 或进程相同。

两份输入及控制源码都有 before/use/after pin。由于保存来源 packet 超过 1 MiB，只有这次新输入的显式读取上限为 2 MiB；原 helper/input 前读帽及整个 evidence 帽未放宽，after 复核仍要求完全同 pin。

## FIX/FMT 允许效果与留存

原 `validation_io.py`、`validation_process.py`、`validation_effects.py`、`validation_suite.py` 均逐字不变。suite 的 JUnit 方法保留原文但本 successor 不调用；不会静默修原错误路径。

FIX 仅允许固定 f7 Git tree 中 `codex-rs/mcp-server/` 的已跟踪普通 Rust 文件改变，包含 nested `mcp_test_support`。新增、删除、rename、mode、跨 scope 一律拒绝。原 catalog/extra 数量与字节门不变。原八 targets 全读；FIX 新发现的其它允许文件保留固定 Git object 全 before 和实际 after，明确 before 是不可变 Git 对象而不是未发生的 pre-FIX 物理读取。

FMT 只允许原八 committed Rust paths 和 BEFORE_FMT dirty Rust paths。完整状态/index/diff/实际全源记录保留；不手工省略 formatter 的正常输入。FIX 失败不进入 FMT；任何留证失败、源漂移、超时、流不完整或 group 未闭合均保失败。未处理或未知状态不重派。

## 根节点的发布/派发边界

新 workflow 只由新 marker 路径触发，contents:read、ubuntu-24.04、两个独立 checkout、全新 target/evidence、run_attempt=1。作者只准备源码。root 完整回读分批 source staging 后，才把模板唯一占位 `source_commit` 填为真实父，以一个 marker-only child 发起一次运行。

marker 存在、source pin 不同、旧 TEST 来源不相等或 BASE 不干净均在正常阶段前拒绝。原失败 archive 和新 task identity 不覆盖。最终必须同时检查 GitHub job/owner exit、完整 RESULT、source_after、双流/清理和两 phases；不能只取 RESULT 中的一句状态。

最终 FIX/FMT 的全 postimage 可供 root 单独审阅发布；这里不声称这些新字节已通过 TEST。
