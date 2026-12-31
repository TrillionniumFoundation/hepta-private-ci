# Registered numeric32 ingress：真实 Rust 验证记录

本目录记录固定基线 `42b63cadef56d2daf1ea12cbfdb1168d15951467` 上 7 个候选文件的首次执行与随后规范化。首次编译及 6 项测试全部通过；scoped fix 与最终 fmt 均退出 0。此证据对应候选源码包，不能将尚未包含该增量的基线提交本身称为已实现 numeric32 ingress。

## 源码与执行身份

| 项目 | 固定值 |
| --- | --- |
| 基线提交 | `42b63cadef56d2daf1ea12cbfdb1168d15951467` |
| 基线 tree | `e8cbea63b5465b52143710f80c3fc09b6f0e2d76` |
| 首次被测源码包 SHA-256 | `6467a786af54bd406e4661f3237a4db3d5cd71cfe6aa881f35fbaccbf646e0d9` |
| 规范化源码包 SHA-256 | `3046ecb7b17a9cd109f688e7c4746b682dc2f09bdfaa686e22730daccae14527` |
| 真实执行入口 | HeptaRuntime `rog`，已有 Rust 工具链与项目 Cargo 缓存 |
| 首次测试 durable job | `1a2ca8634fa-13a23-18b6` |
| fix / fmt durable job | `1a2ca87ced0-13a23-18dd` |

两个完整源码包均保留逐文件内容、字节数与 SHA-256，参见 `sources/identities.json`。测试前后 7 个源码文件的 SHA 保持一致。规范化仅改变 4 个新增 Rust 文件，`lib.rs`、fixture README 与协议文件保持原字节。

## 已执行的门

| 命令 | 观测结果 | 总墙钟时间 |
| --- | --- | --- |
| `just test -p codex-hepta-neuron --lib --locked --retries 0 --cargo-profile ci-test --success-output immediate -E 'test(hcsn_numeric_ingress::tests)'` | 6 passed，387 skipped；首次执行即通过 | 14.265 秒 |
| `just fix -p codex-hepta-neuron --locked --profile ci-test` | exit 0；1 个多余 clone 被移除；已有 2 项无关 warning 保留 | 20.437 秒 |
| `just fmt` | exit 0 | 0.376 秒 |

实际命令由仓库 `just` recipe 进入既有 nextest / Clippy / format 脚本；没有修改 wrapper 或扩大权限。按项目 AGENTS 约定，fix / fmt 后没有重复运行已通过的测试。规范化包与被测包分别留档，不能把两者混称为同一字节版本。`normalization/changes.diff.gz` 保留完整差异；`normalization/test_edit_review.json` 记录测试中 `profile.clone()` 改为移动 `profile` 的唯一词级变化，其余为格式整理。

## 六项行为证据

| 测试 | 可观察范围 |
| --- | --- |
| `registered_q32_conversion_reaches_real_staging_but_no_pending_or_dispatch` | 已注册输入经转换到达真实 Cell staging；缺少匹配 provider 时不创建新 pending、不 dispatch |
| `registry_and_source_schema_are_required_without_widening_input_budget` | registry、原始 schema 与输入预算约束被实际检查 |
| `malformed_envelopes_and_stale_context_do_not_change_owner_or_witness` | 非法封套及陈旧上下文被拒绝，owner / witness 状态不变 |
| `original_source_and_conversion_are_bound_even_when_q24_values_are_equal` | 转换后 Q24 数值相同仍保留原始来源与转换身份约束 |
| `existing_pending_retries_require_exact_input_and_survive_cold_reopen` | 已有 pending 的重试要求原始输入精确一致，冷重开后约束仍有效 |
| `wrapper_preserves_checkpoint_semantics_but_rejects_old_body_lineage` | wrapper 保留 checkpoint 语义并拒绝旧 body lineage |

这些测试关闭注册输入封套到真实 Cell opaque preparation 的有限缺口。它们没有证明匹配 provider 的真实推理、完整 HIA 执行、agentd 的生产路由接入、live Cell split 或 RSI 闭环已经完成。已有 pending 的重试测试也不能充当新 provider 执行证据。本轮没有重跑此前已通过的 HCSN 数值 oracle。

## 证据完整性

`01_initial_test_results.json` 与 `02_normalization_results.json` 保留实际命令、退出码、源码身份及日志身份；`DURABLE_JOBS.json` 保留两次 HeptaRuntime 的终态，均为 succeeded、exit 0、日志完整并持久化。`logs/` 保存完整原始 stdout / stderr 的确定性 gzip，包括空日志，未用节选替代原始记录。`logs/identities.json` 给出解压后字节数与 SHA。gzip 容器为归档重新编码，原始日志字节不变，因而容器大小可能与远端结果 JSON 中原始 gzip 大小不同。

`SUMMARY.json` 提供机器可读范围与结论；`MANIFEST.json` 覆盖除其自身以外的全部归档文件。归档核对同时验证所有文件哈希、解压后原始日志哈希，以及两个源码包内全部逐文件字节数与哈希。
