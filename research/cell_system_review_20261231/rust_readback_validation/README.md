# Cell owner readback 与历史资格：实际 Rust 验证

三阶段补丁的最终组合通过 **410 / 410 项测试，0 skipped，7 个测试二进制**。测试是在 macOS ARM64 上对精确源码投影执行；这不等于全工作区或 Agentd 消费者已经通过编译。

## 源码身份与分阶段结果

| 阶段 | 输入 | 实际结果 | nextest 耗时 |
|---|---|---:|---:|
| 1 | `8e5869608ec18e94b997001865ef5b191c901176` + 泛型只读 reopen 的 5 文件补丁 | 394 passed / 0 skipped | 33.545 s |
| 2 | 阶段 1 + 显式 split-genesis 只读 reopen，合计 6 文件 | 397 passed / 0 skipped | 35.773 s |
| 最终集成 | `cd0a961152013bdd93da42261c04750ce4fcb0ea` 精确三 crate 源码 + 阶段 1/2/3 的最终 13 文件 | 410 passed / 0 skipped | 36.207 s |

阶段 3 增加从原 typed Cell owner 读取的 Sparse 历史 eligibility；Temporal 和 Program 内核明确拒绝这种资格提取。时间字段名为 `checkpoint_monotonic_micros`，表达原 Cell tick 时间，不表示外部动作 dispatch/commit 时间、墙钟、反馈可用时刻或执行权限。

固定初始版本的三个 crate 共 253 个 Git blob 逐一核对。上游 ProgramCell 增量独立比较后确认恰为 5 个文件；更新后为 256 个上游 blob。两个直接库依赖 `hepta-infer-core`、`hepta-types` 的 Git tree，以及根 Cargo/lock/toolchain 在该增量中未变。`UPSTREAM_CD0A_PROOF.json` 保存确切对象身份，`FINAL_SOURCE_MANIFEST.json` 保存阶段 1 五文件、阶段 2 六文件、阶段 3 七文件与最终十三文件的 SHA256 映射。

最终测试前后十三个候选文件摘要相同。所有格式化、Clippy 修复、字段 rename、文档纠正及 ProgramCell 集成都发生在最终 410 项测试之前。最终测试之后没有修改源码。

## 实际命令与环境

按仓库 AGENTS 使用 `just test --offline -p codex-hepta-neuron`，运行原 `scripts/run-nextest.py`；没有把直接 `cargo test` 当作该验证。编译器为 `rustc 1.96.0 (ac68faa20 2026-05-25)`，host `aarch64-apple-darwin`，LLVM 22.1.2。构建并发数为 4，增量编译关闭，独立 target 目录没有混用他人的工作树。

阶段 2 执行 `just fix --offline -p codex-hepta-neuron`，57.623 秒，exit 0；随后 `just fmt`，10.303 秒，exit 0。阶段 3 对新组合执行相同 fix，31.766 秒，exit 0；fmt 2.739 秒，exit 0。完整脱敏 stdout/stderr 分别保存在 `phase2.lint_fmt.*.redacted.txt` 与 `phase3.lint_fmt.*.redacted.txt`。

两项 Clippy warning 均来自未修改的 `cell_temporal_split_fault_tests.rs`：`type_complexity` 和 `cloned_ref_to_slice_refs`。本次没有将这些已有 warning 描述为新补丁错误，也没有为了清除 warning 扩大改动范围。

## 投影改变了什么

原工作区有 190 个成员。为在隔离目录验证目标 crate，成员列表缩为 `hepta-neuron`、`hepta-infer-core`、`hepta-types`；仅删除不适用于这个闭包的根 `patch.crates-io` 与 `patch."ssh://git@github.com/openai-oss-forks/tungstenite-rs.git"` 表。三个 package 自身的 Cargo manifest 和代码保持原版本及明确候选补丁。其余根 TOML 解析值逐项相等。

投影 lockfile 为独立解析结果。对其中 27 个包逐项比较 name、version、source 和 checksum，全部与原 1525 包 lockfile 中的对应记录一致，差异为 0；`LOCKFILE_COMPARISON.json` 保存该核对。这个闭包没有依赖版本漂移，仍不能替代完整工作区的兼容性验证。原 Cargo/nextest 配置、投影配置、两个差异文件与 lockfile 均保留；`PROJECTION_VERIFICATION.json` 记录机器核对结果。`WORKSPACE_PROJECTION.diff` 是完整的根 Cargo 变化。

nextest 只移除了 10 个引用未选中包的 override。涉及 app-server、app-server-protocol、core、learning-ledger、operations、supervisor、windows-sandbox；每个删除块的 package 谓词都不匹配所选三个包。其余 profile、timeout、retry、test-group 字节严格保留，重建后的配置与实际投影字节相同。完整原配置、实际配置、删除块和 diff 都在本目录。

## 保留的失败与修正

最初全 codex-rs 稀疏 checkout 在 600 秒内未完成；并未将 wrapper 的 exit 0 误写成 checkout 成功。后续精确三 crate checkout 成功，再逐 blob 核对。

初次 nextest 配置因未包含包的 override 谓词而拒绝运行；移除上述无关 override 后，离线依赖解析暴露缺少 `block-buffer` 缓存，随后正常获取依赖。实际编译还发现新 split 测试的 glob 导入令 `assert_eq` 宏歧义，已显式导入 `pretty_assertions::assert_eq`。所有失败 stderr 均在私密证据包中，未删除或作为测试通过结果统计。

阶段 1 初始安装守卫曾因本地基线副本比 Git blob 多一个尾部 LF 而失败；随后直接核对真实 Git blob，修正守卫，没有改动候选逻辑。最终源码及传输清单按字节核对，避免把换行差异掩盖成相同来源。

## 证据范围及未验证项

`PHASE1_TEST.json`、`PHASE2_TEST.json`、`FINAL_INTEGRATION_TEST.json` 和三份完整脱敏测试 stderr 记录实际结果。私密原始证据在共享 `durable/private_execution_evidence/` 及 Mac 独立证据目录各保存一份；`PRIVATE_ORIGINAL_MANIFEST.json` 和共享副本清单记录原件摘要。公开投影去除了 HOME、临时目录和 nextest 运行 UUID，未删除失败测试行。

未运行整个 190 成员工作区的测试，也未在 Linux 或 Windows 上复验。`hepta-agentd` 的消费者兼容性仍未验证：固定 Cargo 清单显示 43 个非 optional 本地直接依赖，其中 29 个 Hepta 包；其 lockfile 的本地依赖上界闭包含 167 个包，这个上界包括 dev/target 条目，不能冒充平台解析后的最小闭包。`AGENTD_DEPENDENCY_SCOPE.json` 给出精确路径清单。只读 Git 对象盘点显示初始 codex-rs 的 10506 个 blob 仅缓存 268 个，Agentd 自身 175 个 blob 均未缓存。没有用这次投影的通过结果替代缺失的消费者编译。
