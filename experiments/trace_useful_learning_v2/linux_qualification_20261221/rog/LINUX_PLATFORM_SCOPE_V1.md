# Linux 平台验收范围与证据口径

本说明在 ROG 首次新 worker 门槛运行期间写入，仅定义待核的真实功能范围，不声明尚未产生的 PASS。

## 固定对象

完整源树 `ee850c3f8d29da5bac7260d9399b173acfb3f6f8`，codex 树 `0040786aab89b22d17cdd5331437fe5abdd838ad`，完整清单 SHA256 `c3c21cd72e3373f4ef8e5b105f0eb38f9e226a0afba47446757b3e3f9716ecf3`。这是 main69 + restore/Circuit 组合，不包含之后的 §9A/§9B。所有测试使用未改动的仓库 `just test` 入口、Rust 1.96.0、just 1.51.0 与 cargo-nextest 0.9.137；依赖位于本任务私有 Cargo home。工具和全树身份以真实准备记录为准。

实际 CLI 为 desktop job `1a29b89855f-d253-73d2` 从同源构建的 Codex ELF，1,456,902,288 B，SHA256 `eea066652ac0eafea2e681a1728ffcd7750ab3f1bfd9dd46477f85bfd192c97a`。ROG 经传输哈希与 loader 依赖检查复用此真实二进制；本任务不称它是 ROG 构建，不称它包含 §9A/§9B。测试 harness 不替代该 CLI。

## 必须实际执行的 Linux 成功路径

以下测试在 `sequence_reader_provider_v1_tests.rs` 的 `cfg(target_os = "linux")` 子模块中。非 Linux 的 `unsupported_host_does_not_fall_back_to_a_source_fingerprint` 只能验证拒绝分支，不能满足本验收。

| 核验 | 实际测试函数 | 合格证据与边界 |
| --- | --- | --- |
| 实际执行映像选择 | `actual_executable_selection_is_stable_and_source_fingerprint_is_not_an_executable_claim` | 独立调用 Linux `sha256sum /proc/PID/exe`，实际 runtime bootstrap 拒绝错误映像摘要；稳定映像与源 fingerprint 明确不同。摘要为功能绑定身份，不是训练质量证据。 |
| 文件加载与数值执行 | `actual_loaded_artifact_and_executable_run_numerical_reader_and_recover_both_wals` | 真实 selected-head 文件载入后修改路径不改变已加载对象；两组输入得到 Q24 输出 10,485,760 与 5,592,405。真实 control/metrics WAL 重开并恢复原 receipt，重复执行被拒绝且字节不变。 |
| Host 一次执行与冷读 | `actual_host_executes_once_and_cold_readback_has_no_issuer_or_wal_write` | 真实 Unix socket fixture issuer，acquired=1/executed=1/recovered=1；重开后的 cold_socket_contacts=0，原 control/metrics/fence 字节保持。 |
| Cell 绑定与数值结果 | `real_cell_inputs_change_numeric_output_and_commit_original_bound_receipts` | 真实 Cell 输入影响输出，原 bound receipt 提交、version vector 保持；持久 intents 先于 backend 边界时钟采样；完成后冷读不再 dispatch 或采样时钟。 |

`HEPTA_SEQUENCE_PROVIDER_EVIDENCE` 应有两组数值事实，含 actual executable/artifact/runtime/source 身份及正的 sampled_process_rss_bytes；`HEPTA_ASYNC_HOST_EVIDENCE` 和 `HEPTA_CELL_ASYNC_INPUT` 应与对应断言一致。通过不能仅按标记文本计数，须同时匹配真实 Nextest 测试项、退出码与完整日志/JUnit。失败或 normal Nextest 重试都保留。

这些 provider/host/bridge 恢复测试是同一测试进程内 drop 后真实重开磁盘 owner，不是跨进程完整运行恢复的证明。独立 A/B 进程的来源/恢复证据来自随后指定的 Agentd restore 父测试，不能互相替代。固定参数的小型 causal reader 与两个确定输入不是新 foundation model，也不是 BP 时间优势实验。RSS 是该测试进程的真实采样，不能冒称模型独占内存；Cell clock 的确定性注入是功能 fixture，不是生产延迟测量。

## Authority 与恢复边界

测试使用明确独立的可信 fixture key、grant/lease/authority context。它们验证现有 owner、一次使用、撤回与 WAL 的功能合同，不证明真实部署已经存在长期 issuer 或 Fleet 资源预留。恢复 sidecar 不能因此获得签发权。原 restore→Circuit A/B 方案的 B 是从 A 持久模型恢复后启动新的 Circuit run；B 中 Automation 再打开时 private frame 仍在内存，不是跨进程恢复悬挂 run。Fleet lease 是可信测试 fixture，不能写成新资源真实预留。模型 published、冷载与 runtime installed/adopted 也必须分开。

## 正常测试配置与历史失败

仓库 local Nextest 继承 retries=1，以及 30 秒 × 2 的单项 slow-timeout；不改测试配置。命令保留 `--test-threads 2 -- --nocapture`，但实际 Nextest 已发出 warning，说明 no-capture 模式忽略该线程参数。报告实际调度和所有 retry/FAIL/TIMEOUT，不能只保留末次成功。

desktop 原 worker job `1a29ba3e518-d253-75f6` 在 Nextest 结果前 cancelled/−15，封存在 SHA256 `b55924e876e137af6a388bb3c91b3fc36c6e83da4bd5d1139eb31a8dbcc74381` 的取消证据包中。其原 Nextest metadata 与后来正常 metadata 原字相等，均指向已观察为缺少 deps/.fingerprint 的同一 target。当前 ROG 是独立授权的新冷构建，不声称已修复未知取消原因或复用了消失的编译缓存。

## 本次只读核对的源映射

相对 `codex-rs/hepta-infer-worker-host/src/`：

| 文件 | SHA256 |
| --- | --- |
| `sequence_reader_provider_v1_tests.rs` | `0e64abe93b3693d9a7d0dcbe9f8740c70a44ae5550baafb98f914bc97e042314` |
| `sequence_reader_provider_host_tests.rs` | `5099b840f5ac19faa5de747701bd0e18d96112663e9d54eb3dde117662106e66` |
| `sequence_reader_provider_integration_tests.rs` | `1c18c6f689497c09bee273eb7f22788f1bc001d413d7562d0ddd1cd387802993` |
| `sequence_reader_host_v2_tests.rs` | `d8b4831896bb0b40aae667cb7a3a4bc346c17f198aa74b5ac5084ccd2806c6b1` |
| `cell_sequence_bridge_behavior_tests.rs` | `d0f3fc171535924796940a4925519af989451d96afd03360f6f52007e12b71a1` |

实际 Nextest 配置 `codex-rs/.config/nextest.toml` 为 `e3877c879be3d52d2913bffab31aa9b2e11d51061d01e9b01355ae9906e6e8d1`。本说明不修改上述任何生产/测试文件。
