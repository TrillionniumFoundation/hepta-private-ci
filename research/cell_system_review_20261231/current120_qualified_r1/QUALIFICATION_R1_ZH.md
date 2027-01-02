# Current120 R1：固定源码的 HIA／Rust 集成资格

会话日期为 **2026-12-31（America/New_York）**。GitHub 原服务时间戳为 2027-01-02，原件逐字保留。本文在完成原 artifact 保管及两套独立读回后发布。

## 1. 结论与固定身份

固定 120 件覆盖源码的 R1 工程门实际通过：原 GitHub job 的 **20 个步骤全部成功**，原有界执行的 **13 条命令均退出 0**，HIA 三轮自举及 192 模块、2 平台组件构建完成，精确指定的 **4 项 Neuron 测试及 1 项真实 Codex 进程集成测试全部通过**。两套保存件读取器随后独立退出 0；读取器没有再次编译、执行 native 或重跑测试。

| 对象 | 原始身份 |
| --- | --- |
| 触发提交 | `55b05c53f17cdedb61f1c78bfde5c7cd0e12eb15` |
| GitHub run / attempt | `53257250874 / 1` |
| Job | `164927895338` |
| Artifact | `18451045936` |
| 原 ZIP | 9,494,713 B；117 成员；SHA256 `b258465c9e2c4b12af8a38adfc2d003bfb2e77301dcc5fc9f236f35746ce2dc8` |
| 固定源码基线 | `da321d218b4bb5444322873aa05080b9a8cb50c5` |
| Codex 基树 | `bc6bfdf1f5be91ebd688dc77a025228402d74afb` |
| 原 120 件胶囊 | 1,763,815 B；SHA256 `b1864a256d3bbf390c23c4ff63e9a24b9290c88b7b2377d0ef4cece12866bf88` |
| 官方 Hepta 源 | `dc7c2d68440cc030426054e19665b6f20a85290a` |

[原 run](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53257250874)与[触发提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/55b05c53f17cdedb61f1c78bfde5c7cd0e12eb15)仍是执行身份。资格属于这份基线加精确覆盖集合，后续并发 main、Gaussian 43 件集合及所有 feature 不自动继承。

## 2. 源码逐字核对

独立读取器重新计算 120 件内容的长度、SHA256 和 Git blob，全文合计 **1,654,669 B**，模式均为 100644。其中 75 新增、45 修改。原基线清单有 56,418 件；重建的完整预期清单有 **56,493 件、1,413,968,518 B**，其余 **56,373 条未覆盖基线身份记录逐字段不变**。

归档中的基线是完整身份清单，并不包含全部 1.4 GB 源码内容。因此独立读回实际重新哈希的是 120 份覆盖内容，并逐条比较全部基线身份；完整 checkout 内容检查则来自原执行中的 source guard。两种证据各有明确范围。

实际枚举的 **10 份** `*.source.json` 为 PRE、FINAL、build_codex、clippy、fmt_check、list_neuron、list_physical、metadata、neuron_tests、physical_tests。十份完整内容相同，其 canonical rows 摘要为 `16f39fdb809b35bd8b79a3362b9e81d0d3638fd27a978080fa93e71388f8a555`。序列化严格使用原 `json.dumps(rows, sort_keys=True).encode()`。

`SOURCE_BINDING.json` 中 cargo_builds/tests 为 0 是**执行前准备阶段**的记录，不是最终执行数量。本文保留其原字节，最终结论读取原命令回执、JUnit、日志和终态。

## 3. 原执行及实际测试

十三条原命令为 rustc_version、cargo_version、just_version、nextest_version、build_hia、metadata、fmt_check、clippy、build_codex、list_neuron、list_physical、neuron_tests、physical_tests。每条均有原 intent、child 身份、完整 stdout/stderr 摘要及实际退出回执；自动重试为 0。每个进程组结束前的两次扫描均只剩原 leader 的相同 PID/PGID/SID/start_ticks，状态为 Z，随后实际 reap。外层 cgroup 已观察为空并关闭，原 service 最终 inactive/dead、Result=success。

| 测试 | 实际结果 |
| --- | --- |
| `phase_pair_mixed_six_kernel_dispatch_rejects_all_30_cross_kind_checkpoints` | PASS；六核间 30 种错配拒绝 |
| `phase_pair_mixed_single_partition_retained_wire_is_typed_compatible_both_directions` | PASS；单分区 retained wire 双向类型兼容 |
| `phase_pair_clone_cold_restore_rejects_wrong_bindings_and_witness_without_writes` | PASS；冷恢复拒绝错误绑定与 witness，保持无写入 |
| `phase_pair_gate_rejects_stale_config_clock_and_altered_advice` | PASS；拒绝过期配置、时钟与改写 advice |
| `original_retrieval_ack_reaches_one_real_turn_and_cold_history_cannot_send_again` | PASS；原检索 ACK 到一轮真实 Codex 进程，冷历史不能再次发送 |

完整二进制及模块限定名在本目录原 JUnit 和 `ROOT_SAVED_GATE_REVIEW_R1.json` 中保留。Neuron listing 有 590 项：4 选中、585 被表达式过滤、1 个既有 E64 ignored；本次执行的是所选 4 项。physical 单独执行 1 项。旧 2,395 项没有在这次重跑。JUnit 的实际测试时间分别为 0.033 s 和 0.782 s，不能当成整个构建门耗时。真实 Codex 子进程属于受控集成夹具，不能据此宣称自然任务收益。

## 4. HIA 构建与产物保管范围

原正式构建为 `native-selfhost`，完成 B1、B2、B3。三代 compiler image 的 SHA256 均为：

`515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a`

全部 **192 模块及 fd_transfer、fd_sync 两个平台组件**的原编译报告均为返回成功、ABI 状态 0，源未变，未加载禁止的 compiler modules。根读取器逐条核对其输出路径、大小和摘要与原 NATIVE_OUTPUTS 清单对应。

原 NATIVE_OUTPUTS 有 **2,356 条身份记录，合计记录 252,596,867 B**。大编译产物未作为完整二进制上传；归档保管的是身份与执行报告。Codex、测试 binary 的身份同样属于原运行记录，不能写成全部大型二进制已在 Library 留存。这里证明固定构建流程和选定运行的实际结果，不推出全 Codex 已 HIA 重写或通用后端语义精化完成。

## 5. 成本、失败与限制

固定资源门保持 12 GiB 内存、swap=0、CPU 200%、2 核 affinity、TasksMax 4096、墙时 7200 s，并保留 target/Cargo/native/evidence 容量限制。原 gate 在结果发布前 wall 为 **1958.3463981390003 s**，外层对应 1958.48094163 s；它们不包含全部下载、上传及研究时间。

原 service 的 `MemoryPeak` 与 `CPUUsageNSec` 均为 **[not set]**。公开摘要采用 null，不能将日志字节数或 wrapper 的 2.6 M 提示当成完整后代峰值内存。

R0 原 run `53255245302` 因隔离 CARGO_HOME/bin 未进入 PATH，启动 just_version 时 ENOENT，HIA 构建及实际测试为 0；原 43 成员归档、完整日志和失败保留。R1 只修 PATH 和四工具身份绑定，120 源、qualifier、测试清单及资源限制保持。R1 成功不会覆盖 R0 的失败成本。

## 6. 独立读回和交付

`review_current120_saved_source_r1.py` 独立核源码与 listing，实际退出 0、约 3.756 s；`review_saved_gate_r1.py` 独立核全部原命令、进程终态、构建记录、JUnit 和 PASS 日志，实际退出 0。两者均为只读验证，没有候选导入、编译或 native 执行。

本公开目录包含两套 reader、实际结果、原始小件、原 ZIP 成员完整身份清单及本报告。私人完整 ZIP 和控制记录保存在 Library：

- `Hepta_Current120_GitHub_Original_R1.private.zip`：`libfile_fde3_f-4e33bc486e388191a72a1233be0b5bf9_8da960a3c0b48191a74898256d846263`
- `Hepta_Current120_GitHub_Original_Control_R1.private.json`：`libfile_fde3_f-291688e2aac8819192352fbb30042139_8da960a3c0b48191a74898256d846263`
- 独立源码复核完整包：`libfile_fde3_f-af36128c6c1c8191b045d5c9f8337d5b_8da960a3c0b48191a74898256d846263`

原控制记录含完整 job/log 和实际 custody，不公开复制到仓库；其 SHA256 为 `9784948099cd1f1bdc233bc07f9bc86993bc840c096bebc6928834b940485f18`。根 reader 要求这份原控制件与原 ZIP 的精确摘要。公开投影不是替代原件的新运行。

本次关闭的是 **固定 Current120 覆盖源码的 4+1 集成资格**。Gaussian 新 worker owner 的实际同源资格、宽域 ACT 新原生输出、完整 F2 科学消费者采用、真实新任务净收益及跨代改进仍分别推进。

