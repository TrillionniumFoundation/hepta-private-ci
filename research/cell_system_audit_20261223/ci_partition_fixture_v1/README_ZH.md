# CI 工作区分片与响应体停滞 fixture：原始执行及最终源码

代码已发布于修复分支提交 `231234fac8869abf7f0dfbfc781faf0a6b7539d8`。本目录保留以 `ef28ec33229ae57aeae60a04e986197756711277` 为基线的两项独立修复、原始失败、验证及格式化证据。六个代码提交中前四个交付 MEM 闭环主机，后两个是本目录的 CI 修复。各组件在各自冻结源码上验证；尚未声称整个最终组合头已经通过完整 CI。

## 已验证的变化

工作区完整测试由原先只在第一个作业执行，改为 2–4 个作业各自保留完整包集合、`just test --locked --workspace`、相同运行时 fixture 构建计划与 coverage digest，再使用 Nextest 的 `--partition hash:i/n` 分配测试身份。单作业、非完整工作区的包级切片，以及 plan、fmt、clippy 的原分配规则保持原样。具体实现见提交 `fc93c7c76a1d82a5f6e189dd86b328c03b4f5867`。

原始 Python 运行尝试 50 项，其中 48 项通过、2 项因隔离投影缺少同基线已有的 `scripts/hepta_ci_scope.py` 而报错。补入精确原 Git blob 后，只重查原先两项，两项通过；候选源码没有变化。结果是两段原始执行覆盖了 50 个不同测试方法，第一次失败记录仍在。Cargo/just 在这些脚本测试中是明确的 mock，临时 Git 图与 scope-helper 子进程是真实执行。真实四作业 CI 仍待观察。

`connect_environment_times_out_when_registry_response_body_stalls` 只改变测试服务器：在最多 4096 字节内接收完整 Content-Length POST，发出截断响应体，并在客户端返回前保持连接。客户端原 50 ms 超时未改；服务器 2 s 上限用于限制 fixture 清理。生产网络实现与依赖锁没有改动。具体实现见提交 `231234fac8869abf7f0dfbfc781faf0a6b7539d8`。

这项 Rust 修复在 ROG Linux 上实际执行：目标用例 1/1 通过、513 项过滤；受影响 exec-server crate 511/511 通过、3 项跳过，均禁用重试。全 crate 的 Nextest 执行时间为 9.373 s；包含调用封装的命令为 10.720 s。第一次目标运行含编译，命令为 203.172 s，不能把它当作单个测试的运行时间。原有依赖警告完整保留。

## 最终源码与格式化

Rust 候选经过 scoped `just fix`（119.776 s、零源码改变）及 `just fmt`（0.103668 s）；最终 46985 字节，SHA256 `7ff31f41312cb5c3b7cbed4f98268cbe036937db953066d830c38110f4f1bf6b`。完整差异只把两个 assert 宏按格式展开；原作用域外源码和 16 个控制文件未变。

两份已通过上述 Python 检查的源码随后运行 `just fmt`，0.264365885 s，退出 0；两份 Python AST 一致。最终脚本 34867 字节，SHA256 `70232003d19ff41509278535441c3986531ff95a0aa35d0ae59872f6da47904e`；测试模块 41235 字节，SHA256 `c42e3cfa1168a21761e6e749cc50984a8069eeb7c020ef483861b33b560c3807`。已封存 Rust fixture、16 个控制文件及原 HEAD 均未变化，dirty 路径精确为这三份源码，`git diff --check` 为 0。fix/fmt 之后没有重跑测试。

## 可复查原件

`EVIDENCE_INDEX_V1.json` 给出原归档、分片及最终源码身份。Rust 原始归档 887681 字节，SHA256 `6f82be4be889bd1b67771df8d13413603f6f0f1661ed2eb2ae615eea908035a0`，包含 257 个成员；按 part000、part001 的字节顺序拼接可恢复原件。Python 原始交付归档保留第一次失败、精确补入的既有 helper 及两项补查。Python 格式归档 78305 字节，SHA256 `dd48e44385474b2100203dbb467ee2183f38d1caf2b4b1ad9a21b1d749c84e0d`，包含 18 个成员。独立 root 检查读取原始记录，没有增加 Rust、HIA、模型或科学执行。

原 CI 的 Windows shard 3 仍缺实际失败 TestRunner 的 stdout/stderr；现有 compact execution log 只给退出码。这里的 Linux 结果不能确定 Windows 原因。哈希分片也不保证各作业等时，且每个作业仍可能编译整个工作区，因此没有声称原一小时时限已解决或构建成本下降。

Nextest 官方说明：<https://nexte.st/docs/ci-features/partitioning/>。测试归属由 binary ID 与测试名决定；分片验证的是覆盖分配，运行时改善须以实际 CI 观察为准。
