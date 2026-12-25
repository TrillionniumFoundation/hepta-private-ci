# 固定源原生资格执行与维护冲突

**固定 `2bc9037` 的前三个四项回归作业均在编译完成前取得 `cancelled / exit −15`，没有得到四项测试或受影响完整包的通过结果。** 后两个作业与另一维护账本中的精确取消、构建目录删除记录匹配。确认维护完成、原进程消失和资源条件满足后，新的明确执行 `1a297507bb8-d253-296d` 于 UTC 06:36 启动；本文件记录该时点的事实，不预告测试结果。

目录日期使用本轮研究的 America/New_York 日期标识。原始执行时间保留 UTC 或 Unix 毫秒，便于跨记录核对。

## 固定输入与资格范围

源码固定为 [2bc9037ac0111337f283b1df22600023d3ea4415](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2bc9037ac0111337f283b1df22600023d3ea4415)，完整 tree 为 `431565a50162cae89e31144fd08e948e16725483`。它包含必要测试编译修复，以及保持原 fsync、容量与错误返回语义的单记录 staging、pending budget 缓存和回放遍历优化。源码准备、真实 `just fmt`、配置及文件摘要已经验证；实现正确性仍须由实际 Rust 资格结果判断。

各后继作业均调用原仓库 `just test --locked --lib`，只选三个相关包的四个精确 filter：

| 包 | 精确测试名 |
| --- | --- |
| `codex-hepta-agentd` | `authbus_dispatch::tests::objective_input_tests::objective_input_capture_bounds_before_clone_and_preserves_durable_replay` |
| `codex-hepta-agentd` | `authbus_dispatch::tests::objective_input_tests::replay::objective_input_replay_keeps_real_provenance_and_current_explicit_permission` |
| `codex-hepta-infer-core` | `durable_control::neuron::tests::pending_receipt_budget_is_protected_from_other_appends_and_released_by_result` |
| `codex-hepta-infer-worker-host` | `neuron_microbatch::tests::full_metrics_wal_rejects_batch_before_backend` |

`--test-threads 1`、`--retries 0`、仓库 launcher 的 `--no-fail-fast`、原 `NEXTEST_PROFILE=local` 均保持。四项各自仍为原 60 秒 watchdog；整体监督预算为 1800 秒，`CARGO_BUILD_JOBS=1`、nice 10。使用 Rust/Cargo 1.96.0、just 1.58.0，以及固定 CI lane pin 的 nextest 0.9.111。历史 TIMEOUT 使用 0.9.137，结果比较必须保留版本与环境差异。

## 三个不同身份的完整终态

| 作业 ID | 权威终态时间 UTC | 最后观察到的阶段 | 完整 stdout / stderr |
| --- | --- | --- | --- |
| `1a2972112f4-d253-2736` | 05:47:35.027 | 依赖下载；recipe 随后收到 signal 15 | 6,693 / 13,283 字节 |
| `1a29737bcb5-d253-2842` | 06:18:26.680 | `Compiling codex-hepta-types`；recipe 随后收到 signal 15 | 6,951 / 63,562 字节 |
| `1a297430458-d253-28a0` | 06:26:53.732 | `Compiling serde_path_to_error` | 7,545 / 23,028 字节 |

三项均为 `cancelled=true`、exit `−15`、`timed_out=false`，并同时确认 `output_complete`、`output_durable`、`terminal_publication_confirmed`。完整日志没有测试 runner 启动或逐项测试结果。`Compiling` 记录也不证明所列 crate 已构建完成。公开终态见 [TERMINALS.jsonl](TERMINALS.jsonl)，完整私人流的精确摘要见 [STREAMS_MANIFEST.jsonl](STREAMS_MANIFEST.jsonl)。

三个精确 `cancel-request.json` 分别早于对应 exit 107、70、84 毫秒，job 与 launch 身份均匹配。请求字段没有 actor 或 reason，不能据此判断具体调用者。第一个作业的独立 unit journal 将子进程 −15 映射为监督器 exit 1，两者不矛盾，也不构成另一个 Cargo 编译错误。[CANCEL_BINDINGS.jsonl](CANCEL_BINDINGS.jsonl) 保留时间、匹配结果与原件 SHA256，省略 nonce。

## 两次目录删除已有直接维护记录

精确读取的 `rog-cleanup-checkpoint-v149` 快照为 UTC 06:30:26，`task_complete=true`。它明确链接两份删除回执；本轮仅读取这些既有记录，没有执行其中命令、停止维护作业或改变控制。

| 匹配作业 | 回执 | 删除前构建目录已分配字节 | 记录结论 |
| --- | --- | --- | --- |
| `1a29737bcb5-d253-2842` | v137 | 6,301,265,920 | 与原终态、目标目录、固定源匹配；目录已删除 |
| `1a297430458-d253-28a0` | v146 | 4,095,873,024 | 与原终态、目标目录、固定源匹配；目录已删除 |

两份回执均记录固定 `2bc9037` 的 Git 状态、11 个源码文件和 7 个配置文件摘要保持，并写明 qualification cancelled, not passed。第三次运行中的独立只读观察确认，真实 rustc `--out-dir`、Cargo metadata 的 build/target directory 和白名单 `CARGO_TARGET_DIR` 均指向约定目录；取消后 UTC 06:28:34 的观察确认目录已不存在，原 supervisor、child 和进程组也不存在，源码仍干净。

这些证据解释了后两次构建产物为何没有留给后继复用。它们不提供具体的人或模型调用者身份；当前账本也未找到第一个 `2736` 作业，不能把它一并归因。任务相关字段的公开提取见 [CACHE_AND_CLEANUP_PUBLIC.json](CACHE_AND_CLEANUP_PUBLIC.json)。

## 新执行的准入与剩余检查

新执行 `296d` 在启动前和远端实际进入编译前均核对同一维护账本：`task_complete=true`，没有明确 hold 或待删除记录。原 `28a0` 的 supervisor、child 与进程组均已不存在。实际前置观测为可用内存 38,057,373,696 字节、磁盘空闲 304,324,739,072 字节，源码干净；目标目录原先不存在，因此明确属于清理后的冷构建。新 driver 的原 argv、固定源和精确测试规格经 AST 对照不变。若再次取消，将保留原件并停止重复执行，协调任务优先级；不会改变监督器、取消机制或权限。

较早的缺 nextest 作业保留 failed / 101 原件。随后固定 `733dfa5` 的真实构建发现两个缺 `pretty_assertions` import 和私有字段访问，仍为 failed / 101、测试未开始；最小修复已发布为 `b25aa630`。它使用现有 workspace dev dependency，并在整体 `cfg(test)` 的支持模块中保留同锁观察语义，未公开生产字段。

早期固定 b25 的作业 `1a296fbbc92-d253-2596` 有同 unit、同 Invocation 的 oomd 终止证据；因运行时缺终态发布，其历史 runtime outcome 仍为 unknown。这与上述三个具有可信 cancelled 终态的作业分别保留。历史四个原始 TIMEOUT 的 failed / 100 也不被后继准备工作改写。

固定最终源的 [`just bazel-lock-update`](../bazel_lock_2bc9037_20261220/RESULTS_ZH.md) 已实际 succeeded / 0，耗时 255.302 秒，锁 diff 为零；真实格式检查亦已通过。它们各自闭合对应工程要求，不证明 Rust 测试通过。

尚需取得原四项 `--lib` 的真实结果，以及 `codex-hepta-infer-core`、`codex-hepta-agentd` 两个完整包的真实结果。固定源静态审阅显示 infer-core 没有自动 integration target，agentd 有 22 个；`--lib` 未覆盖这些 agentd integration binaries。源码测试属性出现数为 infer-core 126、agentd src 298 加 tests 62，受 cfg 和宏影响，不能冒充 nextest 实际注册测试数。完整包检查保留原配置及逐项 overrides，不扩展到全 workspace，也不延长四项 watchdog。

## 原件与投影

本目录 JSON 均为明确的公开投影或清单。终态省略 nonce，维护投影省略私人路径和无关作业；原始完整 stdout/stderr、精确远端文件和工具 text 保留在私人交付原件中。[PRIVATE_SOURCE_MANIFEST.jsonl](PRIVATE_SOURCE_MANIFEST.jsonl) 标识每个保留输入的字节数与 SHA256；它描述本地保留文件身份，不把经过序列化的文件冒充另一份远端原字节。源文件完整性验证与测试终态资格核对分别成立。
