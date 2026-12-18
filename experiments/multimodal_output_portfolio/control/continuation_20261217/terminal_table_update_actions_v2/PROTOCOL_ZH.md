# Terminal-table V2 独立工程门：短临时目录与真实 CLI 构建

## 1. 本次目标和固定身份

本候选针对真实失败原件揭示的工程输入与时间窗口问题，不修改产品源码或旧运行。
源码固定为 `8c4bc467385f24206fce64d2c05f9e4b4758f16b`，tree `14ce29df470d5c07352d0cdb875ffe1744d0fd5b`。
格式化 base 固定 `2bc2d45fb1d138c76a51160e2e8d8b911242f66b`；实际祖先距离仍为 14。
这是新的 `terminal_table_update_actions_v2/RUN_ACTIONS.json` 单次 push 入口和独立 workflow/concurrency。
工程 event SHA 在实际运行时核验，必须不同于源码 SHA；本候选不猜 event。
旧 private V1 run 50354880829 最后由 ROOT 观察为 queued；取消没有完成，不能写成已取消。
旧 owner 50333844087 与 cache 50335953407 的失败、原 profile retries、日志与 ZIP 全部保留。

## 2. 变更依据：实际运行而非预估失败

Owner 原 just test 编译成功，日志为 18m25s，之后 315/389 完成：288 pass、27 fail。
JUnit 的 27 个 failure 中，23 个明确 SUN_LEN 长路径，3 个明确缺少 codex，1 个只有 wiremock 零请求错误。
该 wiremock 原件不被未经证据归并为 TMPDIR 问题；本门仍执行它。
Cache 编译成功，日志为 19m46s，之后 201/236 完成：200 pass、1 个明确缺少 codex。
两门均在 1200 秒 command cap 后由正常父监督停止，exit143、group_absent=true；fix/fmt 未开始。
日志另记原 profile 6/1 skipped 与 74/35 因信号未执行；这些不被算作通过。
全部原 JUnit 只包含实际完成 case；不得把它们当完整 suite 的通过结果。

## 3. 实际短 TMPDIR

仅在源码/工具输入合同通过后，使用 stdlib `tempfile.mkdtemp(prefix="ht-", dir="/tmp")` 创建一次独占目录。
它不使用固定共享目录，也不复用任何旧工作目录；检查直接 /tmp 子目录、非 symlink、当前 uid、私有权限和路径长度不超过 24 bytes。
TMPDIR、TMP、TEMP 都绑定该实际返回路径；回执保存路径、uid、mode。
该目录只作为本 job 的临时数据根，生命周期由 CI job 清理；本 helper 不递归删除未知目录。
目录内容不进入 artifact，和旧门排除 work/tmp 的范围一致；实际命令 stdout/stderr、测试 JUnit 仍完整归档。
短根修复本次已观察 socket 路径增长来源，不主张任意未来 fixture 的 socket 路径都合法。

## 4. 真实构建与引用所需 binary

在同一固定 source、Cargo.lock、工具链和全新 CARGO_TARGET_DIR 执行：
`cargo build --locked -p codex-cli --bin codex`。
真实 `codex-rs/cli/Cargo.toml` 定义该 package/bin；原 cargo-bin helper 首先读 CARGO_BIN_EXE_codex，否则找当前 test binary 的 sibling。
build 成功后，只接受该本轮 target/debug/codex 的实际 regular executable，不接受 caller 提供的另一个路径。
对它流式读取完整 bytes，保留 size、SHA256、Git blob identity，并检查读前后 inode/device/size/mtime 一致。
随后执行该实际路径的 `--version`，保留原 argv、退出码、stdout/stderr、实际版本文本和成本。
仅之后设置 CARGO_BIN_EXE_codex 为该本轮实际路径，供原测试正常 helper 使用。
拒绝继承 CARGO_BIN_EXE_codex、release-source/dirty 和 Bazel runfiles binding。
CLI 内嵌 release identity 保持其真实 ordinary/unbound 语义；外部身份依据是本次实际固定 checkout、构建命令与完整 binary hash，不是签名或发布授权。
build 前及 test 前都保存 source snapshot；最终再次读取 binary 全字节，并要求与 test 前一致。
binary 本体位于被排除的 work/target，不上传巨型构建目录；摘要、成本和全部原 build/version 日志在 artifact 内。
没有复用旧 target、旧 binary 或旧测试结果。

## 5. 完整源码闭包和验收

原 64 个选定 source tuple 保留；新增 CLI Cargo.toml、CLI build.rs、cargo-bin 与 build-identity 四件原 source pins。
共 68 pins、1,087,588 bytes；它们补充完整 Git tree，不冒充整个编译闭包只有这 68 件。
保留全部 codex-rs、.cargo、scripts，并将 docs/modules 的 checkout 扩为完整 docs，以覆盖新增 CLI 构建的数据输入。
原两个 MODULES 编译输入仍逐字固定；完整 NUL source tree、base diff、26 个 changed Rust、owner guard 均保留。
Rust 1.96.0、Python 3.12.16、just 1.51.0、nextest 0.9.143 及全部 actions commit pins 不改。
命令顺序为 build codex → 原两crate just test --locked → 原两crate just fix → just fmt --base。
保留 68 项 Bellman 预期、14 个必要 Bellman 叶、3 个必要 Agentd 叶和 6 条 numeric 原行要求。
Agentd 总项数仍未知；实际完整 JUnit 必须无 failure/error，必要叶必须唯一、非 skipped 且通过。
原 local nextest profile 不修改，既有 retry 不加倍、不筛掉失败测试。
测试成功只绑定 postprocess 之前的固定源码；fix/fmt 的真实差分必须取回审阅，不在本门重跑测试。
`postprocessed_content_tested=false` 始终保留。

## 6. 新的明确有限资源合同

ROOT 根据真实 18–20 分钟冷编译接受以下新工程候选预算；旧门预算不变。
GitHub job 90 min；运行 helper 的 step 79 min。
共享绝对 command window 为 4500 s，包含 binary build、CLI version、tests、fix、fmt 和普通 Git/工具子命令。
单命令上限：build 1800 s；test 1800 s；fix 600 s；fmt 120 s；其他 30 s。
每次调用只获得其单项上限与当前绝对剩余时间的较小者，原 5 秒准入余量保留。
final capture 另限 90 s；owned process group 的 TERM/KILL 清理窗口仍为 2 s。
4500+90 秒小于 79 分钟 step；余量供清理与回执发布，step/job 才是平台硬上限。
Python hash、snapshot 与发布不被伪称全部受 command timer 的硬中断；最终硬取消可能使终态回执或 upload 不完整。
CARGO_BUILD_JOBS=1、NEXTEST_TEST_THREADS=1、RUST_TEST_THREADS=1 不改；这是软件线程控制，不宣称 OS 单核 quota。
不新增物理内存或 aggregate CPU cap 主张；rusage 保留 self/reaped_children 原观测，不能据它证明所有后代的总成本。
所有已启动命令保留真实退出码、原日志、实际 elapsed 和 owned group 清理结果；只检查自己的 group，不宣称任意脱离 group 的全树已不存在。
新预算为有限验收条件，不承诺本轮必成功，也不提前接受任何自然任务质量收益。

## 7. 发表和执行边界

本包只有读取、纯文本变换、哈希与 create_blob；未 AST、import、编译、测试、fmt、H 或 ref 操作。
ROOT 全文审阅后决定是否唯一发表新 RUN；不修改当前 queued V1 或其他人的运行。
原失败全 ZIP SHA/CRC、57/30 pins 的 before/final 恒等、空 patch 均另有独立接收记录。
修复目标仅为工程门可真实执行；不把其准备状态升级为 private V2、完整 CellUpdate 或全模态训练目标已经通过。
