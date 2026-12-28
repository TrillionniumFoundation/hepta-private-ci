# 原生 Rust 验证记录

2026-12-14，通过 HeptaRuntime 在 ROG Linux 的独立 checkout 执行。工具链为仓库指定 Rust 1.96.0，nextest 0.9.111，使用仓库的 `just test` 入口。没有使用 Mac。

| 源码 commit | 实际命令 | 实际结果 | 测量范围 |
|---|---|---|---|
| `e5497a989f495fca0994bc7f1a4bfc66bc03dbc6` | `just test -p codex-hepta-neuron` | 6 个 binary，317 passed，0 failed，0 skipped；含当时 7 项新 ridge 测试 | nextest 测试 7.146 s；含编译与 runner 的进程 15.850994860 s |
| `e0ae2258d2485bb28199fad9496c095a86987cf2` | `just test -p codex-hepta-neuron head_ridge` | 8 passed，0 failed，310 skipped | 含增量编译与 runner 的进程 2.117403532 s |

第二次只加入相关特征、非对角 Gram 与 bias 的测试，生产求解代码与第一次相同。第二次没有声称运行所有 318 项；两个源码状态及完整日志分别保留。首次完整运行已经包含原生消费者和其他现有模块的测试。

之后执行 `just fix -p codex-hepta-neuron`（exit 0），再执行 `just fmt`；默认格式化只检查 dirty 文件，因此另外执行 `just fmt --base c88fb902634ee664a1598649d815648bb00eccfe`，覆盖本分支新增 Rust 文件。该步骤只有 `head_ridge.rs` 与 `head_ridge_tests.rs` 的格式变化，补丁保留为 `e0ae-fmt-base.patch`。按照仓库流程，没有在纯格式变化后重复测试。

原始日志保留 nextest 的配置键提示、已有未使用 patch 提示和 cargo metadata 提示。它们没有被删除，也没有被当作本轮修复范围。所有运行的持久终态均为 exit 0，完整 stdout/stderr 的保存字节与工具回执一致；文件 SHA256 见 `manifest.json`。

这组结果验证原生 crate 及新增有限求解接口；它不是大模型训练质量、跨独立运营者采用、或端到端训练加速的实验。
