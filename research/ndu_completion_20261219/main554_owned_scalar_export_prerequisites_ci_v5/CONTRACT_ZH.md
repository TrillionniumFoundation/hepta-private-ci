# V5：补齐真实测试前置，再执行原 TEST → FIX → FMT

状态：SOURCE_ONLY。作者仅做保存文本、AST、JSON/YAML、完整差分校验；未导入或运行控制器、fixture、Rust、CI、模型或 H。Root 审阅后的新独立 marker 才可启动。本包不改普通 Git refs。

## 原失败与新范围

原 V3 run 53277051667 / job 164990857742 已真实终结 FAILED_OR_INCOMPLETE。just test 返回 100；JUnit 有 1054 个实际运行病例，1031 通过、23 失败，另有 35 项原配置跳过。23 项均保留原始失败及 nextest 原配置的一次重试。12 项在 GenerationFixture::load 的规范环境读取处失败；11 项找不到真实 codex 可执行文件。四个新增 scalar_export 回归实际通过。原 FIX/FMT 未进入。不能把这次前置源码准备或后续新运行回写为旧 V3 成功。

验证 checkout 仍是完整 main 554cf8e37c88f82c3cb5f9df3b9216c7403ff2b1，加原 V3 十个审过的真实后像，含两个新增文件的 Git 树/物理 absence 与 O_EXCL。原 patch packet 0a20870ac77b819d90d54fb17d9bb84d4c6e0d70 不变。生产分支上的 AuthBus 六文件不自动进入这次完整 baseline+十后像；它们属于独立 V4。两项结果不能相互借用资格。

原三正常阶段及顺序完全不变：

1. just test --locked -p codex-hepta-agentd -p codex-hepta-infer-worker-host
2. just fix --locked -p codex-hepta-agentd
3. just fmt

原 nextest retries=1、全部测试选择、无 --all 的真实 dirty diff、agentd 的正常 FIX tracked-Rust 作用域、FMT 的 BEFORE_FMT 实际 dirty 集合保持原字。无过滤失败、空 fixture、伪造环境路径、旧 run 重试或将新 key 当未知任务重放豁免。

## 前置的源码来源

固定 main554 的 blocking-ci.yml 明确在 scoped agentd 测试前运行 hia/prepare_agentd_fixture_inputs.py。该脚本沿用原 generation tokenizer fixture 与真实 tokenizers 引擎的七个合法输入、两个拒绝输入，再进行 inspect 和 Python host probe。所有六份 Python/JSON 来源逐字固定；两个 helper 内的 helper/pins SHA 与实际完整来源相等。

scripts/hepta_ci_runtime_binaries.py 对 infer-worker-host 明确要求 codex；真实 owner 为 codex-cli/cli/Cargo.toml。V5 复制其 metadata/compiler-artifact 身份协议，使用同一个 cargo build --locked -p codex-cli --bin codex --message-format=json-render-diagnostics。原 helper 不作行为修改。

不直接调用 hepta_ci_dependencies.py --run：其 clean HEAD 前提不适用于本任务刻意保留的真实暂存后像。V5 既不删除该守卫，也不临时提交后像使 fmt 获得空差分。正常前置协议在既有受控命令监督器中显式接合。

## 单次实际顺序

BASE → declare FIX scope → 十后像物化/暂存 → STAGED → FIXTURE → CARGO_METADATA → CODEX_BUILD → AFTER_PREREQUISITES → BEFORE_TEST → 原 TEST → AFTER_TEST → 原 FIX → 原 FMT。

新前置只有三个外层受控命令。fixture 内部正常子进程结构是原 engine gate 一次、其内部七次合法和两次非法 tokenizer 调用、一次 inspect、一次 host probe；并非声称总共只有三个操作系统进程。Cargo 编译器/链接器内部进程数也不计作外层 command 菜单数。所有子进程仍在原进程组与 GitHub job 的生命周期边界内。

任一前置命令失败、未知、流未完整、组未确认消失、保留失败、源或产物不一致，立即停止，不进入 TEST。原 TEST 的首错及内建 retry 原件均保留；没有整命令自动重试。

## 真实 fixture 绑定

新私有目录以当前真实 GITHUB_RUN_ID 和 attempt=1 构成 create-only 名称；不得复用碰撞目录。实际 TMPDIR/TMP/TEMP 是该目录的新 0700 tmp。原 preparer 建立短的独立 socket base 并真实探测 AF_UNIX 长度；不 chmod 共享目录，不借外部旧 fixture。

原固定 wheel 仅有一个完整 URL，3250221 B / e2ef6063d7a84994129732b47e7915e8710f27f99f3a3260b8a38fc7ccd083f4。无 pip 解析、版本更新、账户切换或凭据读取。运行时 25 件、原六源码、实际 Python 字节和生成的四 assets 均由原 producer 留存；它只能声明 qualification-only，不取得 hosted model 身份。

V5 保存原 bundle、完整 gzip 及完整外层双流，独立解压到有界内存并核对恰好 42 个归档原件的类型、名单、mode、全长度、SHA。通过后 fixture 工作目录应恰好有这 42 件加 archive/bundle 共 44 个普通文件。实际 Python 及全部文件 before/after、socket 祖先的设备/inode/mode/owner 均接合；目录内容变化不伪装为严格 mtime 不变。

TEST 的 INPUT/SHA/SOCKET/HIA_VALIDATION_TMP_ROOT 来自原已完成 producer 的真实 environment，且再与原资格输入 SHA、实际 socket path 接合。TMP 也为这次私有目录。完整 TEST 边界观察先保存，再允许下一副作用。

## 真实可执行文件绑定

Cargo metadata 必须给出当前 validation/codex-rs/target、唯一 codex-cli 包、固定 cli/Cargo.toml 和真实 codex bin target。编译输出必须有匹配 package_id、kind、src_path、非 test profile 的 compiler-artifact；拒绝缺失、歧义或目标目录外的 executable。

只对该实际文件完整读取、哈希并核验读前/打开/读后 fd 与路径身份。正常 Cargo 硬链接 nlink>=1 可以存在；未将源码输入的 nlink=1 错套到编译产物。环境 CARGO_BIN_EXE_codex 和 HEPTA_COGNITIVE_TEST_CODEX_EXE 仅由此真实路径生成，不靠默认猜测或占位脚本。TEST 前后同字同身份复核。产物全字节哈希与完整 metadata/compiler messages 留存，但不声称整个可执行文件已上传。

## 资源与原始证据

原整体 work 2400 秒、每子进程 AS 8 GiB、16 GiB 可用磁盘门、全部流共 32 MiB、全部证据共 64 MiB、最终保留预留 2 MiB、5 秒 drain + 5 秒 wait、30 秒失败保留窗口、42 分钟控制 step 和 45 分钟 job 均不增加。AS 是每进程界，不是全组物理内存 cgroup 保证。

新增命令独立上限：fixture 600 秒、metadata 30 秒、binary build 1200 秒；每次仍 min(该上限, 原 work 剩余时间)，不是把这些数再加到总期限上。原 TEST/FIX/FMT 上限仍 1800/480/120 秒。冷缓存能否在原期限内完成是实际待验问题，不承诺通过。

额外读取界：单 fixture 文件 16 MiB、gzip 24 MiB、完整展开 tar 40 MiB、失败普通文件观察总量 32 MiB、binary 全读 1 GiB。以上只是更窄准入界，原 64 MiB 证据总帽仍优先。正常最多 90 个外层 command 尝试；失败收尾最多 97，原 128 上限不变。

仍保存各 INTENT、RETURN、真实 stdout/stderr 前缀/EOF、原 JUnit、完整前后 HEAD/index/status/binary diff、完整十目标、原正常 FIX 额外固定 Git 前像及物理后像。新增 fixture 复制按每次成功写入更新长度/SHA，读/写首错与 close/fsync 次错分别保留。任何保留 latch 均阻断下一命令。

失败发生在 fixture 完成之前时，只读取本次成功独占创建的目录，按固定允许名单与全部帽尽力保存已产生普通原件。超过界或保留失败明确 incomplete。完整成功 archive 覆盖原 fixture 输入；较晚文件 population 只是元数据观察，不声称另做了完整瞬时快照。原 preparer 未捕获的内部 TimeoutExpired 不保证提供完整内部临时双流；外层流、已有普通文件与该异常原文仍是实际证据。不能把外层完整流扩写成所有内部进程全原日志。

## 发布和接纳

Root 在生产隔离分支按真实 CAS 分批新增 V5 控制源；原 V3/V4 源和 actual 不改。marker 在各 stage 均缺席。完整最终源码和十生产后像逐字回读后，Root 才可填唯一 source_commit，并创建只含精确 V5 marker 的单 parent commit。该 workflow 仅监听它，attempt 必须为 1。

接纳需新 run/job、完整 artifact、所有前置与三阶段真实成功、全源/产物接合和没有保留缺口。TEST 只资格化 BEFORE_TEST 的精确 source_state 与当时实际输入；后续 FIX/FMT 字节不是自动已测试版本。失败、UNKNOWN、未执行均保留原状态。
