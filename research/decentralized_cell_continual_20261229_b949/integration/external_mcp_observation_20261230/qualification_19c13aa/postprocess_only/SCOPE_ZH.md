# 原 Agentd 27 项源码的独立后处理对象

本对象只补原 run `52915063172` / job `163821457064` 因单数日志解析误拒绝而未执行的 `just fix → just fmt`。原 workflow failure 与原 `.cases.json` 不变。新作业执行 0 项 Rust 测试、0 次 CLI 构建，不重启原作业，不覆盖原结果。

工具 checkout 是固定父 `6fec25dedb550ddb4dd90821d057feab31dd2c3e` 的唯一直接子提交，精确仅 5 个 CI 新文件。它复用已核对的三处单数修复 helper、原始证据和原标准有界日志 runner。第二个独立 production checkout 固定原受测 `19c13aa380ad337943be7a5924effd766420032a` / tree `9f3329fbd0198e4968abe551876d750880ed8b89`；后处理前必须 clean，原 locks、formatter、justfile、profile 与工具版本一致。两个 checkout 之间不复制或修改 Rust 源码。

在任何后处理开始前，先完整核 40 个归档输入的字节数、SHA256 和 Git blob，再按真实日志后验函数复验 4+18+4+1 完整名称、唯一 run、命令零退出、原 source 前后、同源 CLI 原回执及四次后读、原 lock 身份。原 CLI 的 binary 本体未归档，因此新环境仅核原身份回执，不声称重新使用原 executable。

然后只执行固定四 crate 的 `just fix --locked -p codex-hepta-neuron -p codex-hepta-agentd -p codex-hepta-infer-worker-host -p codex-app-server-client`，成功才执行 `just fmt --base cd2e213602ab13db218fd2ca5eb43e29c934fc1c`。没有成功后的测试。保留失败、超时、未启动、完整 stdout/stderr、所有派生文件身份和完整 binary patch，不自动 commit/push。

运行环境为独立 GitHub-hosted Ubuntu 24.04，Rust 1.96.0、just 1.51.0、uv 0.11.3 和原 nextest 0.9.103（不调用 Rust 测试）。6600 秒共享时限包括 setup 与两次后处理，120 分钟 job 给归档留余量；单命令原始日志限 64 MiB。`CARGO_BUILD_JOBS=2` 仅是编译并发配置，不声称 CPU cgroup 或 2 GiB 内存上限，更不称 ROG 执行。

10 项 Python 编排控制核真实归档及许可边界；其中命令序列测试使用 mock，只能证明控制器顺序，不能算真实 fix/fmt、Rust 或 owner 执行。实际后处理以新的 GitHub run 原件为准。修改后的源码不继承未经执行的测试通过记录。
