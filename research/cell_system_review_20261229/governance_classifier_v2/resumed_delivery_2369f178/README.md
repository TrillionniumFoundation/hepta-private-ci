# GOV-02 classifier v2：最终源码与验证证据

## 交付结论

有限 GOV-02 修复已经实现并验证：机器执行终态 JSON 的内容识别纠正了 `versioned-development-plan` 文件名启发式的误分类，原 receipt、两个 publication manifest 和全部 372 个 frozen 文件身份保持不变。最终格式化三文件共 **426 additions + 23 deletions = 449 changed lines**。

**完整 Python CI 未全绿。** 最终命令实际执行 806 项：**799 pass、3 fail、4 skip**。新增 GOV 的 12 个测试方法全部通过；同一个未修改的发布基线能够复现另外三项失败。此交付没有隐藏、删除或修复这些失败，也不将它们计为通过。

Root 报告三份最终源码已发布于 `b8994a2f7039091abe3d0002fa8a277d9a361e58`。本包的实际测试基线是下面明确列出的 `b46b15eb…`，不把测试结果重标为该新提交或当前 main 的全树结果。

## 固定输入与范围

- Repository：`TrillionniumFoundation/hepta-private-ci`。
- 实际完整、独立检出的基线：`b46b15eb8009597e4dda0f06fd6603537869bed5`。
- 基线 tree：`ffe9a3ccd20aa854107941954ede7a2dab4b53f8`；GitHub 对象已核对。
- 最初希望使用的基线：`8062c188d558b116635b6491d886f3ea558ce719`。其远端 `scripts/` tree 与实际基线相同，都是 `2661df995939139e770bd27adac33042f36d7af5`；其他顶层树不全相同。
- Host：`rog`；Python：`3.14.4`。
- 本任务独占目录：`/var/tmp/hepta-gov02-v2-82bfb0d6061d-2369f178/`，独立 checkout 位于其 `repo/`。
- 从 Git 对象检出完整基线；未将 root 格式化树中的混合工作区字节称为完整基线。
- 本阶段未创建发布提交、更新 GitHub refs、执行 Rust 测试或科学实验。Python 回归本身按用例创建临时 Git fixtures；原 runner 的 `commits_created=0` 指源仓发布提交。

最初 setup 的 source remote 返回 `upload-pack: not our ref 8062…`。随后对仓库 GitHub URL 的正常 fetch 在 150.020657 秒超时，stdout/stderr 均为空。保留这些原始失败；不推断为凭据失效，也不声称取得 HTTP 错误状态。

## 改动为何符合现有规范

依据既有 `docs/DEVELOPMENT.md` 与 `docs/governance/DOCUMENT_SYSTEM.json` 的 implementation-contract 保留约束，只对命名规则 `versioned-development-plan` 添加通用内容分类。未修改规则注册表、规范、receipt 名称、manifest 或 downstream pins。

新增 `scripts/hepta_legacy_documents.py`，由 `hepta-docs.py` 的 legacy verification 与 inventory 共用。只有保留实现合同的配置明确为 true，且目标内容符合已读 native terminal-publication-v1 机器结果 envelope，才不把这个命名启发式视为历史计划。

识别要求完整、准确的 17 个字段集合、四类终态、严格 bool/int 类型、整数范围、协议版本、stdout/stderr 日志结构和 JSON 唯一键；拒绝缺字段、额外字段、错类型、重复键、非 JSON、不可读数据及路径逃逸。未增加 research、主机、job 或具体文件路径白名单。其他路径规则与 forbidden reference 检查继续生效。

内容分类不授予成功或资格：failed、cancelled、timed_out、日志错误、不完整发布等机器观察也须保留为执行结果。识别 envelope 不是真实性证明，也不是把任意 JSON 或中性文件名一概视为合法计划的机制。

## 最终源码

| 文件 | bytes | SHA256 | Git blob |
|---|---:|---|---|
| `scripts/hepta-docs.py` | 78369 | `63a97753f58571c66d947e6389332a6c82711d420f5e680400567ff74ed76924` | `d4c0fae36fc395263f0636434d8dc5212de00238` |
| `scripts/hepta_legacy_documents.py` | 4457 | `05007532bf7cd9dbb2edf5424a85239287d013622bd300dac01dcfbefbf1726e` | `0abd8865c322212b7216c713c362046b8a00022d` |
| `scripts/test_hepta_legacy_documents.py` | 10921 | `d198fe2238611450c4160880b781a7c4f27df4d691d6153242f89aea9fb140c4` | `3afce5257eaaa04f62b9bf54d6fc4d0b932cb2a9` |

Root 的 formatter 也处理 Python。预格式化 helper/tests 分别为 `f75012a6…81bf5` / `7e6ae430…86bfe`，其运行与字节身份单独保留。最终 native job 独立比较三文件 AST，全部相等；最终 source freeze 又校验了准确 SHA256 和 Git blob。Root 报告最后 fmt job `1a2c181ac1d-49c7-14f47` 对十份 staged source 均无改动，其回执 SHA256 为 `5910f7e6249a0a86769407f4ea8c356bf802303b743121fb42bf457e5b527a39`。

## 实际 gate

| 检查 | 结果 | 证据 |
|---|---|---|
| 最终完整 Python discovery | exit 1；806 项，799 pass / 3 fail / 4 skip；29.909 s unittest time，30.279048 s 外层时间 | `04_full_python_ci.stderr`、`VALIDATION_04.json` |
| 新增 GOV 回归 | 12/12 pass，包含在上述完整命令中 | `GOV_REGRESSIONS_FROM_FULL_CI.json` 及原始完整日志 |
| 最终 self-test | 27 cases，exit 0，0.061587 s 外层时间 | `05_self_test.stdout`、`FINAL_FREEZE_05.json` |
| development profile | exit 0，2.618979 s；historical evidence 未重跑 | `04_development.stdout` |
| diff check | exit 0 | `VALIDATION_04.json`、对应空 stdout/stderr |
| 原始 pins | 前后各 372/372；0 errors；原 manifest 和 protected source 身份不变 | `PINS_BEFORE_04.json`、`PINS_AFTER_04.json` |
| 改动范围 | 恰为上表三文件，无额外 untracked 文件 | `04_changed_paths.stdout`、`04_untracked.stdout` |
| 源码冻结 | 三文件准确 bytes/SHA256/Git blob 均匹配 | `FINAL_FREEZE_05.json` |

12 个 GOV 测试覆盖终态成功和失败的同结构证据、改名后的机器结果、真正的改名计划、缺失/损坏/额外/重复数据、严格类型和范围、路径与 symlink/escape 边界、未开启保留策略、其他路径规则，以及仍应失败的 dangling reference。测试数量为 unittest 方法数量，不是内部 subtest 数量。

原始 editing manifest SHA256：`08fe5268eb3a909a6aa6d03e646eabb8612a34fdcc98f1e6144de15ab03e91db`，290 entries。native-bridge manifest SHA256：`df489929e0f23680a86f82e2b21f1210f735e6727c634a41c076cceb88fd3c99`，82 entries。372 个唯一文件均逐项复核长度和 SHA256，并匹配固定 `8062…` GitHub tree 中的 blob 身份。前后快照的 label 不同，故快照文件本身 hash 不同；其被保护文件记录相等。

## 三个真实、已复现的完整 CI 失败

1. `test_hepta_cognitive_migration_checkout.CognitiveMigrationCheckoutTests.test_unpinned_windows_checkout_reproduces_the_native_ci_failure`：模拟 CRLF checkout 的实际 schema oracle 为 `77e33210f96e36214ecfe42477face33002dfbce0b9a454d77b4be15b0358760`，测试硬编码历史值为 `0d4c6e5e3e1c7f5cd356f779db66da8ab281525b4e7250455617d482d5ea6aa5`。
2. `test_hepta_lane_d_scope.LaneDTruthBoundaryTests.test_descriptive_caller_wording_does_not_mint_execution_or_block_read_only_source`：修改 caller symbol 后，预期的 `SystemExit` 未抛出。
3. `test_hepta_module_registry.ModuleRegistryTests.test_repository_drift_is_machine_readable`：此固定基线的 bound crate count 为 51，扫描数为 53。

归因命令在恢复后的干净 `b46…` 基线上实际只运行这三项，三项全部失败，前后 `git status --porcelain` 都为空。其原始日志为 `04_baseline_three_cases.stderr`。这证明三项可在未加 GOV patch 的同一基线上复现；未宣称完整 baseline suite 另行全跑。Root 将 Lane-D、CRLF 和已知 registry/GOV-01 边界分别处理，此交付不修改这些源码或归属。

## 必须保留的 receipt 勘误

预格式化完整命令同样是 806 项、3 fail、4 skip。原 `VALIDATION_03.json` 的自动字段误记 `skipped=0`，因为 runner 仅解析 OK summary。原始 FAILED 日志明确写了四项 skipped。

**原 JSON 和原日志均原样保留。** `PRE_FORMAT_RECEIPT_CORRECTION.json` 单独给出修正，准确成功数是 799。最终格式化 receipt 的 skipped 字段已正确记录为 4。旧 executor 的 session 15436 无终态可取，未计为通过；以前返回但已失去 raw logs 的结果仅保存在标明来源的观察摘要中。

## Native jobs 与归档使用

| Job | 作用 | 终态 |
|---|---|---|
| `1a2c16a52cf-49c7-14cba` | 最初 setup | failed，exit 1 |
| `1a2c17afc9d-49c7-14e54` | 固定 GitHub commit fetch 重试 | failed，exit 1 |
| `1a2c17eb9f5-49c7-14ee9` | 预格式化完整验证 | failed，exit 1 |
| `1a2c182c694-49c7-14f6a` | 干净基线归因 + 最终格式化验证 | failed，exit 1 |
| `1a2c18871b4-49c7-15051` | 最终 self-test + source freeze | succeeded，exit 0 |

`DELIVERY_INDEX.json` 是所有源/证据 blob 的映射；`SHA256SUMS` 覆盖最终三源码和归档文件，索引自身的 hash 由交接元数据给出，避免自引用。已执行 runner 是独立证据快照，保持原字节；它们不是生产源码 patch 的额外变更。原始失败的 stderr、固定输入、pins 和源码身份可直接复核，不要求重新执行训练或科学实验。
