# Gaussian migration48 R1：成功原件的独立复核

本次完整原件支持以下有限结论：固定生产父像上的 48 源文件组合，在 Linux、`--no-default-features` 条件下完成了原定的 13 条命令；52 个精确指定结构测试均实际通过。所选测试没有 ignored、跳过、失败或重试。原有测试专用重导出问题在这次新资格的实际源码中已修复并保持至结束。

这是对已存在成功运行的只读复核。本审查没有执行归档中的程序、Rust 测试、编译器或原生算法，没有重新派发工作流。自有重复资格在仍排队、没有步骤时已由主代理取消；它不是一次科学失败，也没有被用来补足主线运行的证据。

## 原始身份与完整性

| 对象 | 精确身份 |
| --- | --- |
| 成功控制提交 | `6b310df5e36154146468d0ee2351ad34fa7842e6` |
| 本次固定主线读取点 | `47fdfaeba6d0ded3531f61427654b7a1766bfb77` |
| 固定生产父提交 | `dcf5832b31b24b0d8463a5d5b29901f5515d0f44` |
| Actions run / attempt | `53312152658 / 1` |
| Job | `165101523880` |
| Artifact | `18472237350` |
| 原 ZIP 大小 | 28,738,558 bytes |
| 原 ZIP SHA256 | `9e528381f312e18de950ce6843a3f07349dd031d4405c19d53bcb10594f6d53c` |
| 原 ZIP 成员 | 125 项；合计 108,358,219 bytes |

GitHub [原运行](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53312152658)的 API 显示资格步骤、归档上传及最终 job 均为 success。下载通过授权的 artifact API，未公开临时签名地址。本次核原 ZIP 整体大小和 SHA256 与 API 一致，逐成员完整读到 EOF、核 ZIP CRC 和 SHA256，并检查重名、越界路径及符号链接。完整清单见 `ARCHIVE_VERIFICATION.json`。

原件内的 protocol、输入源码 capsule、delivery manifest 和执行 workflow，与固定主线所读文件逐字相同；引入提交与固定主线的 manifest 相同。当前身份与实际内容是审核依据，不能以沿用的历史 provenance 布尔字段替代这些核对。

## 52 项实际执行与完整库清单

| 分类 | 数量 | 解释 |
| --- | ---: | --- |
| 完整库 listing | 611 | 实际列举所得，不是执行数 |
| 原定且实际选中 | 52 | 协议、listing、PASS、JUnit 的名称集合完全相同 |
| 保留兼容项 | 25 | 原协议分组 |
| 新组合项 | 27 | 原协议分组 |
| 表达式排除 | 558 | 未列入所选执行 |
| 未选 ignored | 1 | 不是所选测试的跳过 |
| 所选 ignored / JUnit skipped | 0 / 0 | 所选 52 项没有被忽略或跳过 |
| 所选 failures / errors / retries | 0 / 0 / 0 | 真实命令显式 `--retries 0` |

唯一 ignored 条目是：

`multimodal_f32_input::tests::e64::saved_e64_unit_words_pass_existing_stem_and_one_shared_call_per_packet`

其原 listing 标志为 `ignored=true`、`filter-match=mismatch`、理由 `ignored`，且不在 52 个协议名称中。该标志只描述 nextest 的该条目选择状态，不能用于断言某个 helper 是否曾被其他测试嵌套调用。

独立解析得到 52 个唯一 PASS 名称、52 个唯一 JUnit testcase 和 52 条 Rust 子测试成功结果。JUnit 的 failures、errors、skipped 均为 0，未含失败重试条目。日志 summary 的 559 skipped 精确等于 558 个表达式排除项加 1 个未选 ignored 项。不能把它解释成所选测试被跳过。

## 源码门与唯一新增自动修正

本次完整核对了 26 个原父像的内容和身份、22 个新增路径、48 个 overlay 内容，以及基线 58,632 项、施加输入后 58,654 项完整源码库存。37 个路径允许格式化或修正，11 个上下文文件不可变；三个阶段的全部内容、库存、差异和摘要交叉一致，非允许路径没有变化。

实际阶段结果为：

- `fmt_initial`：无源码变更。
- `scoped_fix`：仅 `cell_gaussian_lineage_tests.rs` 的一个测试局部修正。
- `fmt_final`：无源码变更。

完整 422 字节实际差异保存在 `SCOPED_FIX_ACTUAL.patch`。唯一语句变化是把无后续读取的初始状态复制改为所有权移动：`let mut altered = state.clone();` 改为 `let mut altered = state;`。此后仍在 `altered` 上设置同一溢出字段、保留同一完整副本、执行同一方法并检查同一错误和未变状态。没有移除断言或更换测试输入。对应的 `derived_migration_checks_overflow_without_mutating_retained_state` 确实属于这次选中的 52 项并通过。

测试专用重导出在输入和三个最终保存阶段均保持：

```rust
#[cfg(test)]
pub(crate) use view::GaussianPredecessorObservationV2;
```

最终源码 capsule 为 680,622 bytes，SHA256：

`6a526fc88c77892003966b4c9078ffd540cae0ec026e5bf841e4f0a2a75fe503`

本审查不将该源码自动推广为其他 feature 组合已获资格，也不把当前有限资格等同于生产采用。

## 命令、测试产物和资源收尾

原顺序中的 13 条命令均实际执行并返回 0：工具版本、初始格式化、离线 metadata、scoped fix、最终格式化和格式检查、scoped Clippy、普通库构建、精确测试列举、精确测试执行。实际 argv 和超时与协议逐一相符，所有保留 stdout/stderr 的完整字节数及摘要均交叉核对，源码与产物门没有以重跑掩盖失败。

被执行的唯一库测试 ELF 为 24,080,192 bytes，SHA256：

`2877336cacb2df6b4f85eb750bf24a0b41da634cdbeec0e2cc4cd412a6064ef0`

它与 listing 的路径、测试前产物身份和嵌套 `CLOSED_TEST_PRODUCT.zip` 内的完整 ELF 一致。嵌套归档的两个成员也完整读到 EOF、核 CRC 和 SHA256，没有加载或执行 ELF。最终源码门、产物检查和归档身份记录均完成。

所有 13 个命令的原进程组回执均记录 held original leader、原组关闭以及已回收；每个命令最后两次原组扫描只包含与所持 leader 的 PID、PGID、session 和 start ticks 相同的 zombie leader，随后回收。外层回执为 accepted、exit 0、cgroup observed empty、cgroup closed，单元终态 inactive/dead、Result success；原件不存在 FAILURE 或 CUSTODY_FAILURE 记录。GitHub 上传步骤和最终 job 也成功。

原控制明确未认证 `descendant_escape_isolation_qualified`，本审查不把观察到的原组关闭扩张成任意后代逃逸行为的证明。资源边界仍为原冻结的 2 CPU、12 GiB、零自动重试、7,200 秒 systemd 上限等，没有为了这次成功更改原门禁。

资格过程记录为约 370.86 秒，外层约 372.69 秒，JUnit 报告所选测试阶段约 0.621 秒。这些分别属于不同计时区间，不是整个 Actions 流水线耗时，也没有构成性能比较。

## 重复任务取消与证据边界

自有提交 `e5be67b15161cfa6edf8d7c1959c5696e5a1e011` 对应的 run `53315664685`、job `165112540925`，先经 API 观察为 queued、steps=null，之后由主代理取消。本审查再以 API 独立读回 completed/cancelled、steps=null。

两条路线的 52 测试、13 命令、资源、48 路径、11 个不可变上下文、26 父像和修复后的重导出文件相同；整个初始 capsule 并不逐字相同。主线 R1 已保留原失败 scoped fix 的四个其他修正，自有候选从更早的格式化阶段起步。具体差异路径保存在结果 JSON 中。因此本审查只认证主线实际保存的输入和最终源码，不声称取消的另一份 capsule 已被执行。

保留原 R0 失败、自有静态候选、主线 R1 成功和重复任务取消这四类独立记录。这里闭合的是固定无默认特性的 48 源文件、52 项结构资格；没有证明 HIA/native78、Gaussian 可写目标激活、worker 调度、生产迁移采用，或真实 RSI 收益。这些仍应由各自协议和真实原件判断。

## 复核文件

`SUCCESS_AUDIT.json` 保存完整名称集合、阶段身份、命令结果、嵌套产物身份及边界；`ARCHIVE_VERIFICATION.json` 保存外层全部成员的大小、CRC 和 SHA256；`SCOPED_FIX_ACTUAL.patch` 是原归档的实际字节，不是重建补丁。

本次仅运行读取 JSON/XML/ZIP 和计算摘要的独立审查脚本。原 ZIP、完整日志、API 读回、最终源码 capsule 及审查脚本保留在任务私有目录 `/tmp/hepta-cell-47e68e3d09e0/migration48-success-private`，供主代理继续逐字核验。该审查脚本没有运行归档内程序。
