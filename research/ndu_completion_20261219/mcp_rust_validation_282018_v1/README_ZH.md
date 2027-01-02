# MCP 正常 Rust 门：SOURCE_ONLY

本包仅准备新门。作者未导入控制器、执行 fixture producer、运行 Cargo/just/Rust、启动 CI、调用 H 或移动普通 Git refs。原 final327 全仓 CI 是独立进行中的任务，本包不会派发第二个全仓 suite。

## 冻结源码与正常调用

测试完整提交为 `f7c5e634e53093a3ef98ea9855291c8f8da553fa`，tree 为 `2685631298fe848b03121e57314f82887ae5c41c`。实际父提交与 formatter base 均为 `997f0df8c5ac31682e6be14da39af9f1e38ecbcb`，tree 为 `88ca725229f9dd5d0584e2b2a9853d356c217d89`。两个原 Git commit 与 root tree 的正常 GET 原文随包保留；八个 MCP 已发布文件均在固定新提交全文取得并与原候选逐字核同。此门完整 checkout，不覆盖生产文件，不伪造 index 或 HEAD，不使用旧 binary。

三个正常阶段依次为：

1. `just test --locked -p codex-mcp-server -p mcp_test_support`
2. `just fix --locked -p codex-mcp-server -p mcp_test_support`
3. `just fmt --base 997f0df8c5ac31682e6be14da39af9f1e38ecbcb`

cwd 始终为新完整 checkout 的 `codex-rs`。正常 `just test` 仍调用原 `scripts/run-nextest.py` 与 local profile；default features、过滤、retries=1 默认值及原覆盖项、原 skip 条件未更改。这里只新增参数中的两个 package 选择。helper 的准确 package 名称是 `mcp_test_support`，不是按目录猜出的 crate 名。

TEST 必须成功且完整留证后才允许 FIX，FIX 成功后才允许 FMT。正常修正后的字节单独保留；不称 post-FIX/FMT 已测试，不自动重测。四个 sender 回归和两个真实 MCP binary/mock SSE 回归目前只是本次固定源码中的定义，不能预先声称已通过。

## 真实 binary 与 fixture

原已审控制器包是 `8cf4eaebeb02347c98ccd9f255a8e056cdae0a43`。本包保留它的原 real-tokenizers fixture producer、原 7 valid + 2 invalid fixture 准备、完整 archive/INPUT/SHA 核验和原五个 runtime binary，仅加第六个 `codex-mcp-server`。

新增实际命令是：
`cargo build --locked -p codex-mcp-server --bin codex-mcp-server --message-format=json-render-diagnostics`。

完整 Cargo metadata 先确认 `mcp-server/Cargo.toml` 中的唯一 package/target 与 private target directory。随后仅接受该 package_id、该非 test bin target、相同 source_path 的 `compiler-artifact.executable`，并逐字读取实际可执行文件作 SHA/身份核验。路径必须在本次 create-only target 内且是有执行权限的有界普通文件。没有自造 stub、文件名猜测或沿用旧 target。

同一路径传给：

- `CARGO_BIN_EXE_codex-mcp-server`
- `CARGO_BIN_EXE_codex_mcp_server`

固定源码 `codex_utils_cargo_bin::cargo_bin("codex-mcp-server")` 依次查这两键，若首个设置值无效便返回错误；正常非 Bazel fallback 仅在没有两键时查询 test binary 旁的文件。本门以实际 artifact 显式绑定两键。`McpProcess::new_with_env` 继承父环境、设置自己 CODEX_HOME/RUST_LOG，并保留原测试明确覆盖。原 nextest wrapper 的 subprocess 调用继承此环境。两个新键已精确加入原 command 环境 allowlist，其余字段未放宽。

Cargo 可能在 TEST 中重新构建同路径 binary，因此每次 TEST 边界保完整前后 pin 与变化事实，不谎称所有前后字节必相同。测试源、lock、工具链和原构建合同仍严格不变。完整 binary 文件本身不计入上传 evidence；保存的是完整 Cargo 原输出与每个 binary 的逐字读取 SHA/身份。

## FIX/FMT 范围

两个 package 共享一个物理父目录：`codex-rs/mcp-server/`，其中 `tests/common/` 是 nested `mcp_test_support`。FIX 只允许该固定 Git tree 中已跟踪普通 Rust 文件改变，拒绝新增、删除、重命名、权限变化及跨目录变化。原额外文件数量/字节上限不变；额外 before 原件由已冻结 Git object 读取，明确不是此前物理磁盘采样。

FMT 允许已冻结八个 committed Rust 文件，以及 BEFORE_FMT 实际 dirty 的 Rust 路径。它仍运行原 formatter --base API；不手工省略文件、不使用 --all，不更改 HEAD/index 来影响适用范围。

## 原生命周期和资源

`validation_io.py`、`validation_suite.py` 逐字不变。其余五 Python 的改动只有 schema/描述/私有前缀、新 MCP binary、两个 env 键与 MCP FIX 范围。原完整 stdout/stderr、意图先写、返回和双 EOF、进程组清理、PDEATHSIG、首错/次错、有限失败保全、source before/after、index/diff/status 原件均保留。资源上限不提高，详见 RESOURCE_ZH.md。

source-control checkout 与完整测试 checkout 相互独立。唯一 launch marker 必须新建，只有一个 source_commit 父，并只改 marker 路径；父事件、控制器/config/workflow SHA 全绑定，run_attempt 必须为 1。当前 LAUNCH.template.json 的 source_commit 是明确占位，必须由 root 在实际 source staging 完整回读后填入该父，才能创建 marker。作者不做这一步。

## 来源与当前结论

- 原 combined 控制器：`8cf4eaebeb02347c98ccd9f255a8e056cdae0a43`，完整 before 源随包。
- MCP 候选：`7c372cf31e03453721faf5d685992e9fc286d680`，生产八份 after 原文及新提交全文 pin 已接合。
- 48 个固定构建/调用合同在 f7c5 完整读回；原 44 件均与 combined 原 pin 一致。
- 新正常门尚未运行。静态 source join、AST/JSON/YAML 仅用于验证控制材料，不能当 Rust 或 fixture actual。
