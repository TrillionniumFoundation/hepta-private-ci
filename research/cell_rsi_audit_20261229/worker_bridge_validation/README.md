# Typed Cell worker bridge：负例、真实运行与源码身份

## 结论和范围

已修复 `SequenceReaderHostV2` 与 generic Cell runtime 之间的 Sparse-only 类型限制。Temporal V2、role-bound mixed cohort 现在可以走原有真实 worker、FinalUse、control WAL、metrics WAL、Cell journal 和 readback 路径。原 `dispatch_prepared_cell<W>` / `recover_cell_step<W>` 保留为 Sparse 默认 wrapper，包含下游显式 `::<W>` 调用；typed cohort 使用新增的 `dispatch_prepared_cell_with_kernel<W,K>` / `recover_cell_step_with_kernel<W,K>`。

这是一项具体的运行集成修复，不是七类认知能力、生产 Agentd cell loop、跨构建恢复或 RSI 成立的证据。授权与 source/role 选择仍为测试 fixture；新增测试在同一测试进程内关闭并重新打开实际文件。

改动仅涉及三份生产源码、一份测试登记及一份新增测试：

- `codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs`。
- `codex-rs/hepta-infer-worker-host/src/cell_sequence_reader_v1.rs`。
- `codex-rs/hepta-infer-worker-host/src/cell_sequence_input_v1.rs`。
- `codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_tests.rs`。
- `codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_typed_tests.rs`。

未修改 Cargo 依赖、锁文件或数值算法。Bazel 原 `compile_data` 已包括 reader/input；新增测试使用既有模块/glob 发现方式。本轮没有声称运行 Bazel 或非 Linux 平台。

## 固定环境

ROG 独立源码：`/home/qian-qi/hepta-cell-rsi-0cac303a-20261229/source`。

独立 target：`/home/qian-qi/hepta-cell-rsi-0cac303a-20261229/build-target`。

源码基线：`2b59076f64d65e5068fddbbae5590b07c517368f`。

工具链：`rustc 1.96.0 (ac68faa20 2026-05-25)`；`cargo 1.96.0 (30a34c682 2026-05-25)`。使用包的默认 features、`--locked`、`CARGO_BUILD_JOBS=6`、`RUSTUP_TOOLCHAIN=1.96.0`，通过仓库要求的 `just test` / nextest 运行，没有直接调用 `cargo test`。

第一次冷构建缺少稀疏 checkout 中的 `docs/modules/MODULES.json`，触发 `hepta-fleet` 的 compile-time include 错误。补充该原始受跟踪目录后继续；这次 checkout 缺文件不计作 typed bridge 的失败证据。

## 先失败，再验证修复

| 阶段 | 原始 job | 结果 |
| --- | --- | --- |
| 原生产源码 + 初版 typed 调用回归 | `1a2c4da4fae-49c7-1c569` | exit 101；5 个 E0277/E0308，准确指向 reader encoder、prepared token、dispatch/recover 的 Sparse 限制 |
| 原生产源码 + 最终命名的 typed 入口回归 | `1a2c4df6ec1-49c7-1c5f2` | exit 101；E0277、E0308 与缺少 `*_with_kernel` 的 E0599；共 7 个诊断，含类型推导连带错误 |
| 修复后全部 cell_bridge 用例 | `1a2c4e1598b-49c7-1c62d` | exit 0；8/8 通过，70.422 秒；6 项原 Sparse 用例 + 2 项新增 typed 用例；181 项由该定向 filter 排除 |
| 完整 worker-host crate | `1a2c4e38cc6-49c7-1c67b` | 189 项执行，188 通过，1 失败，0 跳过；唯一失败是既有真实 Agentd 用例缺 `codex` binary |
| 构建所需 Codex CLI 并只重跑失败用例 | `1a2c4e7630f-49c7-1c6f7` | exit 0；CLI 构建成功；1/1 用例通过，0.581 秒，其余 188 项由 filter 排除 |
| `just fix`、`just fmt` 和 diff 检查 | `1a2c4eba661-49c7-1c773` | exit 0；无范围外自动修改；完整输出终态已确认 |

准确覆盖口径是：**189 个唯一用例均有本轮成功结果，其中 188 项在全 crate 首轮成功，剩余 1 项补齐构建前置后成功**。不能将完整 crate 首轮记录改写为一次 189/189 全绿，也不能把定向回归的 8 项重复加进唯一测试数。

负例和正例的命令分别为：

```bash
just test -p codex-hepta-infer-worker-host --locked --retries 0 \
  -E 'test(cell_bridge::typed::)'

just test -p codex-hepta-infer-worker-host --locked --retries 0 \
  --test-threads 2 --success-output immediate -E 'test(cell_bridge::)'

just test -p codex-hepta-infer-worker-host --locked --retries 0 \
  --test-threads 4
```

唯一完整 crate 失败的错误是 `NotFound { name: "codex", env_keys: ["CARGO_BIN_EXE_codex"], ... }`，来源于 `native_app_server_tests.rs::real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone`。没有修改该测试、伪造 binary 或跳过其真实进程路径。执行以下前置和精确重跑：

```bash
# 在 source/codex-rs 下，沿用上述独立 CARGO_TARGET_DIR。
cargo build -p codex-cli --bin codex --locked
just test -p codex-hepta-infer-worker-host --locked --retries 0 \
  --test-threads 1 --success-output immediate \
  -E 'test(=native_app_server::tests::real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone)'
```

实际使用的源码构建 CLI SHA-256：`f20923a452d2ce0a5a043e4784053bebfe56039c8bda3de1cc39af0f2fdb1ab0`。CLI 构建耗时 2 分 40 秒；构建和验证均未依赖已有任务的 checkout 或 target。

## 新测试实际覆盖的行为

`temporal_v2_worker_recovery_preserves_exact_state` 与 `role_bound_mixed_worker_recovery_preserves_exact_state` 共享真实路径 fixture，但分别实例化 bare Temporal V2 和 role-bound mixed kernel。

1. 通过原有加载器和实际 worker 对两段不同序列计算，得到 drive `10_485_760` 与 `5_592_405`。
2. 第一步正常提交；第二步完成真实数值计算并写入两份原始数值 WAL，再通过拒绝的 post-dispatch host clock 留下尚未 commit 的 Cell pending。
3. 另外一个 partition 也实际执行。在 mixed 用例中，原 Cell journal 同时承载真实 `TemporalV2` 和 `Sparse` checkpoint，而非仅包含一张未执行的 mixed 定义表。
4. 关闭并重开 Cell owner，使用原 worker/control 事实恢复第二步；保留真实 20 微秒 queue 样本，检查已完成重试不再采样 clock。
5. 验证两份数值 WAL 字节不变、没有新 issuer socket 接触、完整 cohort version vector 不变，再次冷打开后两个 partition 的 snapshot 完整相等。

Q61 断言使用独立的正整数表达式计算预期值：

```text
F = 2^37
expected = (86_400_000_000 * 10_485_760 * F + 10 * 5_592_405 * F)
           / (86_400_000_000 + 10)
         = 1441151880680718721
expected mod F = 137361113473 != 0
```

因此测试会发现把 checkpoint 投影至 Q24 后再伪装为 Q61 的实现。它检验真实值与精确恢复；不声称这是一般连续时间误差证明或 RSI 理论证明。

两项新增回归均实际打印：

```text
HEPTA_TYPED_CELL_RECOVERY numerical_executions=3 sequence=2 q61_low_bits_preserved=true new_issuer_contacts=0
```

## 清理、身份与最终文件

所有测试结束后执行：

```bash
just fix -p codex-hepta-infer-worker-host --locked
just fmt
git diff --check
```

Clippy 成功结束，但依赖和既有 worker 测试仍有原有 warning；本记录不声称仓库达到零 warning。没有自动修改范围外文件。按照 `AGENTS.md`，fix/fmt 后没有重跑测试。

三套完整 SHA-256（负例生产源码、全 crate 测试前源码、最终文件）在 [source_identity.json](source_identity.json)。本地最终五文件逐项核对，均与 ROG 最终 manifest 完全一致。清理前后差异如下：

| 文件 | 全 crate 测试前 → 最终 |
| --- | --- |
| `cell_sequence_reader_v1.rs` | 字节不变：`ab935d968643015a842a5a0db10dcb5c6ed02f8604516cd9af724a7c208520a1` |
| `cell_sequence_input_v1.rs` | 字节不变：`24bbb83d5800d64880e09a95aacbfb8f8b1975769af7ba91086951982c22d9aa` |
| `cell_sequence_bridge_tests.rs` | 字节不变：`94e23d0b1751f22f7bc6c9a66100a059f327eb7810daeb7de1442cd6f0b25165` |
| `cell_sequence_bridge_v1.rs` | rustfmt 排版变化；最终 `49401bf94629abf1950a00674d1ff7b50ae4b6bfcf9a5b3446385e32c0c6fff1` |
| `cell_sequence_bridge_typed_tests.rs` | rustfmt 排版变化；最终 `a79e39a286e22e4685377132689a51fa879071999ed6c3bc21ec3ce51734e403` |

reader/input 的源码字节参与 `CellSequenceReadoutV1` 的模型 recipe identity，因此这两份文件在测试后保持字节不变尤为重要。它们相对于旧基线确实已改变，新模型身份必须重新选择；这里保留的是 Sparse 源码调用兼容性，不是将旧 binary/profile/journal 静默重标为新身份。bridge 和新测试的最终格式化版本没有重新构建/执行，不能将本轮测试可执行文件的身份标记为最终源码产生的 binary 身份。

## 可审阅的日志

本目录保留关键日志的原文片段，不将 warning 清理成全绿输出：

- [baseline_errors.log](baseline_errors.log)：原类型限制的诊断，原日志字节 30000 至 38610。
- [baseline_final_api_errors.log](baseline_final_api_errors.log)：最终 typed 入口命名下的负例，原日志字节 26500 至 33894。
- [bridge_results.log](bridge_results.log)：8 项真实 bridge 回归，原日志字节 25000 至 33470。
- [crate_first_run_excerpt.log](crate_first_run_excerpt.log)：完整 crate 中唯一前置缺失失败及最终计数，原日志字节 39000 至 59608。
- [native_prerequisite_retest.log](native_prerequisite_retest.log)：该前置补齐后的精确成功重跑。
- [fix_fmt_excerpt.log](fix_fmt_excerpt.log)：crate 的 clippy warning、成功终态与三套源码身份。

原始完整日志继续保存在上述 ROG 独立任务目录：`typed-before-source-complete.log`、`typed-before-final-api.log`、`typed-after-bridge.log`、`typed-after-crate.log`、`typed-codex-prerequisite.log`、`typed-native-prerequisite-retest.log`、`typed-fix.log`、`typed-fmt.log`。这些运行结果仅支持本次限定的 typed worker 集成结论；实际 seven-family/RSI live loop 的剩余边界见相邻 [SEVEN_CELL_SOURCE_MAP.md](../SEVEN_CELL_SOURCE_MAP.md)。
