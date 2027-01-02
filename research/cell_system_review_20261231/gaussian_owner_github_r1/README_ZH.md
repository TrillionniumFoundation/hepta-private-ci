# Gaussian 原 CellJournal 与 worker：固定 680b / 43 源 GitHub 资格 R1

本目录是待执行的独立 CI 封套。当前完成的是源码文本、AST、YAML、shell 语法与身份复核；Cargo、正式 HIA 构建、新 native 调用及 workflow dispatch 均为 0。它不继承 current120 的 4+1 结果，也不代表当前 main 已组合通过。

## 固定输入与权限边界

生产基线是 `680b6f780c9f2d2f9d8b8817a6c809cb2caf8abf`，其 `codex-rs` tree 是 `bc6bfdf1f5be91ebd688dc77a025228402d74afb`。输入胶囊完整包含 43 个末态文件和 26 个最早父像，1,602,863 字节，SHA256 `a3891f7f9e2ae326d7a8bff5d813bfacc9d7dcbbb0f0b3feb3eb4fd7ef26cd6b`，Git blob `f1892ffdd772c12767f929d7fd6b301fecc4708e`。17 个新增文件必须原路径不存在；26 个已有文件必须逐字匹配完整父像。其余整个 tracked source namespace 仍按原 Git tree 逐字核验。

43 文件是已分别冻结的 typed forecast、原 journal 完整状态、worker normal-return 保管与 trusted host port 的组合。此次没有改变源码胶囊或重新生成旧原生参考。完整 19,512 字节 checkpoint、原 writer/file/witness、epoch/revision/fence 与 nonClone dispatch 继续属于原 owner；worker 返回完整计算事实不产生业务 ACK。正常返回的 observed_at 是 host 收齐 I/O 的时刻，不能写成 child exit 时刻。

仓库公开，因此此封套仅含源、命令模板及固定上游引用。执行时生成的完整路径、run identity、进程观察与原回执属于该 run 的原 artifact，不能把这些实际值追加到公开源码对象。部署、参数选择、风险/费用准入、主机丢失恢复以及自然 OOM 恢复均不在这次资格范围。

## 唯一新执行身份

拟用 key 为 `a77714-gaussian-original-owner-680b43-r1`。workflow 增加 main push，但路径仅匹配本唯一 workflow 和新 `gaussian_owner_github_r1/**` 目录。push 下 `EXPECTED_CONTROL_SHA` 绑定 `github.sha`；保留的 `workflow_dispatch` 必须显式输入同一 commit。在准备与内门中继续核 `GITHUB_SHA == EXPECTED_CONTROL_SHA`。只接受第一次 run attempt。每个 run 使用全新源码 checkout、Cargo home、target、native 输出、Bazel cache 与 evidence 目录，不共享旧 CI 或远端作业的缓存和 executable。发布 ref 和一次 dispatch 由 root 完成，本交付没有修改 ref 或启动 CI。另一次手动 dispatch 或以后再次改动本专属路径的 push，都不是对已执行身份的自动重试授权；需在原任务中明确新的冻结身份。此次 R1 是未执行控制的首次可触发版本。

R0 完整控制 diff 仍为 `CURRENT120_R1_TO_GAUSSIAN_OWNER_R0.patch`；本次只读触发修订另见 `CI_CONTROL_R0_TO_R1.patch`。原 R0 manifest `f4058369eb9e0ffc040d6aba74f709acf18d7829` 保留且从未发布/派发。参照是已公开的 `current120_github_r1`；其旧 R0 PATH 失败及 R1 自身运行结果保持独立。新 `qualify_ci.py` 有 23 个顶层函数逐字保持，其中 8 个是原 held-leader / WNOWAIT / PGID 清理函数；`source_guard.py` 有 11 个不变函数；`launch_ci.py::bind_command_path` 也逐字相同。这些是本轮机械比较结果，不是新执行结果。

## 顺序与真实来源

1. 以固定官方 action commit checkout 完整 680b 源、control capsule 和官方 Hepta `dc7c2d68440cc030426054e19665b6f20a85290a`。固定仓库原磁盘准备脚本运行后，实际空间不满足 60 GiB 时拒绝。
2. 冻结实际 Ubuntu/Python、完整源码、完整 compiler Git tree 与四个命令工具的真实路径/字节。使用 Rust 1.96.0、just 1.58.0、nextest 0.9.143、DotSlash 0.5.9。新增 Bazel 为官方 9.2.0 Linux x86_64 artifact，65,942,537 字节，SHA256 `7668a95db1250f12c40407251e4e203b4ec8bf39bc495d2f485b2d8c99048694`。
3. 单次原 `cargo fetch --locked` 与原仓库 V8 checksum helper 完成冷准备；后续 Cargo 全部 `--locked --offline`。没有 wrapper 或 job 自动重试。Bazel lock recipes 可能自行获取它们所需的固定 external source；这些请求仍在新有限内门中。
4. 执行原 `just fmt`。此次候选确实改 Neuron 与 utility Cargo features，因此依根 AGENTS 运行原 `just bazel-lock-update` 与 `just bazel-lock-check`。私有 Bazel wrapper 只接受这两个 `mod deps` 模式，显式 batch / JVM 1 GiB / 本任务缓存；不接受 build、test 或其他遥控参数。它不修改原仓库 recipe 或 module 规则。
5. 保存真实 fmt/lock 末态及完整 diff，正式运行原 `hia/build.py` 的 native-selfhost B1/B2/B3。必须真实得到 193 个 locked modules 和 fd_transfer、fd_sync 两平台组件；原 bootstrap SHA 保持 `515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a`。新 forecast 与原 frame 均须原精确 borrowed ABI / calloc-free-only owned profile 和对应 archive/receipt；无 seed-only 或其他 producer 回退。
6. 按原规则对 Neuron、infer-worker-host 做 scoped `just fix`、fmt/check。只允许最初 43 路径及 AGENTS 必需的 MODULE.bazel.lock 变化；Cargo.lock 和其他源码不能改变。全部实际变更与完整末态保存。若其中 HIA 输入发生真实 fmt 变化，必须在新目录正式重建一次并绑定新的 report/receipt；最多两次构建，首次失败不能被这个分支重试。
7. 原 scoped Clippy、4 个正式注册路由测试、同源普通 worker final-bin 构建。使用标准 `cargo rustc ... -- -C strip=debuginfo`；不改写或修补 ELF，不复制旧 worker。产品仍不超过 512 MiB。
8. 使用原 664 字节 C fault fixture 构建测试专用共享对象；其精确 calloc(43560) 注入只进入隔离测试子进程，不成为生产 preload。
9. nextest 先完整 list 两个库：28 个要求名字必须精确出现；完整库 inventory、ignored 和 filter 排除另记。保存实际两份 test ELF 的完整哈希，但不保管其庞大原字节。
10. 在测试前，把本轮已完成的正式 native 目录、普通 worker 和 fault 原字节压缩、逐成员读回与 CRC 核对。然后按原 `just test` 执行 28 例、两线程、0 retry。测试失败仍保留其全部已完成生产产物。早期构建失败则保存 stdout/stderr 与已产生的原 build report；未完成构建产物不被称为已准入或已完整归档。
11. 以原 JUnit、PASS logs、summary、源码/工具/产品后验守卫及 cgroup 终态联合验收；RESULT 先存在不等于通过。完整原 artifact 上传成功也必须成立。

## 28 个必现用例及未闭合范围

`REQUIRED_TESTS.json` 与协议完全一致：11 个 journal 结构/冷重开用例、7 个 worker 生命周期用例、2 个 trusted host port 用例、6 个 typed forecast codec 用例、2 个正式 forecast native 用例。28 是必须发现且执行的选择集合，不是该两库所有测试的数量。

两项正式 forecast 测试计划产生 3 个正常和 3 个拒绝 ABI 调用；两个新 host port 测试计划产生 3 和 1 个原 worker 调用；两项新增 normal-return 保管测试各产生 1 个原 worker 调用。其余原生命周期测试另有调用与拒绝，不能把 28 JUnit 条目换算成 native 总次数。完整日志保存实际范围。

冷重开后的 Observe 必须从上一个完整保存 frame 构造下一请求；结构 fixture 的 nonce-only 绑定仅是结构用例，不冒称新的 worker capture。明确取消在原 journal 持久化 Cancelled 事实并保持旧 checkpoint。SIGILL 夹具只证明该进程错误与保管路径，不能写成自然内存失败或主机冷恢复已通过。

## 有限资源与成本口径

本次是新 GitHub Ubuntu CPU profile。内门 wall trigger 7,185 秒，systemd RuntimeMaxSec 7,200 秒，outer wait 7,240 秒，整个 workflow 240 分钟。cgroup 限制 12 GiB、swap 0、CPUQuota 200%、TasksMax 4096；内门将 affinity 固定到实测可用的前两 CPU。没有声称 aggregate CPU 时间预算已另受验证。

target 45 GiB、Cargo home 6 GiB、native 输出 4 GiB、独立 Bazel cache 4 GiB；持续可用空间必须至少 8 GiB。初始 60 GiB 是准入门，不是所有独立最大值可以同时达到的空间保证。原流每份 32 MiB，整个 evidence 512 MiB，完整产品 ZIP 256 MiB。每条命令另有固定 wall 上限，但累计总门优先。所有参数详见协议，超界拒绝，不能运行后放宽。

产品限制保持 worker 512 MiB、每次计算 5 秒、清理 2 秒。封套的 8 秒原进程组回收是 CI 命令监督，不改变产品清理语义。源码 prepare/复制/工具冷下载、正式构建、压缩归档和验证时间分别有原阶段证据；不能把 worker execute elapsed 当成全部采用/恢复成本。

## 当前证据状态

`STATIC_RECONCILIATION.json` 是本轮实际静态验证：228 条检查、5 个控制 Python AST、workflow YAML 和 Bash 语法、43+26 完整内容身份、28 名字及原监督函数比较。候选模块没有被 import，Rust/HIA/native/CI 均为 0。

完整 source capsule 和上游文档已经有独立 Library 保管；本目录交付仍需 root 全文审、发布 control commit 与唯一新 run 才能产生真实资格。通过固定 680b 也不自动覆盖后续 main 并发变化；发布活动源码前必须按实际新父检查并保留原有贡献。
