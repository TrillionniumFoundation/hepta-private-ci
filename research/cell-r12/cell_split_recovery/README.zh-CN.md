# CellSplit：拒绝迁移不得改写持久化终态

已修复现有 Rust `CellSplitMigrationOwnerV1::migrate` 的一个真实状态一致性缺陷，并完成修复前失败、修复后通过的实际回归。修复已推到基于 main b49 的专用分支 [`fix/cell-split-admission-20261213-b139`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fix/cell-split-admission-20261213-b139)，提交为 [`a8a8bb48`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a8a8bb48dc720a55f4417d852a89b0d94545e88e)。同一两文件修复也进入 R12 研究分支，提交 [`bcfcf971`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/bcfcf9712bf6d4b9b4f940581f03d9a1c448cf07)。这两个发布不等于已经合并或部署 main。

专用修复已建立 [draft PR #8565](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8565)。创建后的 GitHub 观察显示三个工作流排队，不能记为 CI 通过；主机上的 37 项实际验证与远端 CI 状态分别记录。见 [PR 身份](pull_request.json) 与 [CI 观察](ci_observation.json)。

2026-12-13 22:54:53（纽约时间）的[后续只读查询](ci_followup.json)显示：`blocking-ci` 仍排队，`v8-canary` 与架构收敛工作流正在运行，三者均无结论；PR 仍为 draft/open、未合并。main 仍是 b49，修复头仍是 a8a8bb48。该观察不改变上述 37 项主机验证，也不增加 CI 通过项。

## 缺陷与最小修复

原代码将 quarantine、phase、generation、snapshot 的准入检查放在一个有持久化错误收尾的闭包中。对已经 Committed 的 owner 发出重复或错误调用，本应直接拒绝，却会在错误收尾写入 Migrating 信封、推进 journal head，并将落盘 writer fence 改回 predecessor；内存阶段可能仍是 Committed。冷重开就会把已完成的迁移当作未完成状态而隔离。RolledBack 等阶段也会受错误收尾影响。

修复仅将这些纯准入检查移到闭包之前，成功准入后的迁移与失败恢复路径保持原样。没有新增依赖，没有伪造执行回执，也没有改变迁移或分化的权限。

新增回归在六个实际持久化 owner 阶段中运行：Committed、RolledBack、Empty、Prepared、Migrating、Quarantined。每个阶段检查三个错误参数组合，五个非 Prepared 阶段再检查精确重复调用，共 23 次拒绝。每次都比较状态、phase、writer fence、journal head 和文件原字节，再检查冷重开结果。

## 实际测试结果

| 步骤 | 真实结果 |
|---|---|
| 首次正常编译 | `/tmp` 配额不足，退出 101，未运行测试；不计为缺陷已复现 |
| 使用任务独立 TMPDIR，在原生产代码运行新增回归 | 1 个测试失败，退出 100；实际触发 Committed journal 被改变的断言 |
| 修复后运行同一回归 | 1 个测试通过，23 次拒绝与六次重开完成 |
| runtime 常规 library suite | 33 个通过，4 个忽略 |
| 显式运行既有 directory-fsync EIO 故障资格测试 | 4 个通过；真实目录 fsync 注入 EIO，并要求观察标记 |
| 最后运行 `just fmt` | 退出 0；生产文件字节不变，测试文件只改变调用排版；按 AGENTS 未再运行测试 |

合计 **37 个不同测试通过**。新增回归已包含在常规 33 个中，没有额外重复计数。四项故障测试覆盖 create/reopen、prepare、commit 与目录祖先；常规测试另覆盖 CrashAfterPrepare、回滚及旧写者。

执行使用已有 HeptaRuntime Linux 主机 ai395 的 Rust 1.96.0、nextest 0.9.151 与 just 1.40.0。测试检出为精确 main e76 加这两份源码；随后 b49 的增量只涉及三个 Matrixd 测试文件，与本修复及其依赖无关。专用发布分支从 b49 起步，只有上述两份 Rust 文件发生变化，没有把旧研究树覆盖主线。

## 特殊失败语义与证据范围

`InjectedCrash` 继续保留 Prepared 前像。实际持久化结果不确定错误为 `JournalDurabilityUnknown`：owner 先进入 Quarantined，失败收尾不得再次写入，恢复仍要求持锁重开。当前接口没有名为 `PublicationUncertain` 的 Rust variant，不能把本次测试描述成验证了该类型。

这是现有迁移 owner 的局部恢复修复。它不证明通用 Cell 已进入默认 Agentd 启动链，不证明跨机迁移效用、七类协作或 RSI 完成。全工作区、全平台和生产部署未在这组测试中执行。

## 可复核材料

- [执行说明](EXECUTION.md)：实际命令、环境、退出码、范围和源码摘要。
- [完整证据包](evidence.zip)：27 个原始日志、回执、补丁及最终源码文件，另含原 manifest。原字节未改写。
- [原文件清单](manifest.json)：逐文件大小与 SHA-256；日志保存在证据包内。
- [格式化差异](format-only.diff.gz)：无损压缩的原始格式差异；只有测试调用换行、缩进和尾逗号。
- [独立只读审阅](independent_review.md)：对最终源码和恢复语义的审阅，没有重复运行测试。
- [发布身份](release.json)、[原本地提交](commit.json)、[测试检出状态](final-tree-status.json)：区分本地候选、实际测试输入和两个远端发布提交。

证据包 SHA-256：`4976b8581c131e07eb03cf6ba377874481762bac531191ead8b710a30180c894`。生产文件最终 SHA-256：`ece03ccdc087214e50b72575c7fa16b4d3de12833970af94fc89f21a7c0c497d`；测试最终 SHA-256：`4c32cd919ef2d893d9d52c80967faa70a91d204dd7ca809ba04b28564d8a5621`。
