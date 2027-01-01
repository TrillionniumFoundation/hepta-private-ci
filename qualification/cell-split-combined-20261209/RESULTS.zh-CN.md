# CellSplit 本轮原生结果与最终补丁核验

## 结论与固定边界

本轮在 Linux 原生执行中复现并闭合两个独立 correctness 缺口：持久化 CellSplit 未完整绑定 split plan / handoff identity，以及 rename 后目录同步失败仍可能被当作完成。严格 generation successor 的溢出边界随第一项修复验证。真正组合候选又独立通过 4 个故障注入用例和 32 个常规 runtime 用例。

所有阶段以 `7b19b2269f57776d464d0f5364dd601a2765ba2b` 为固定产品基线。各阶段源补丁、测试选择和结果分别绑定，不把不同工作树的通过数相加成一个全量通过结论。

| 版本 | 源补丁 SHA-256 |
|---|---|
| journal V2 / generation 候选 | `bb94ff5fd85794c40848e0c8b2fccf7879597fa1f99cc3ec9049ec8729921e69` |
| 独立目录持久性候选 | `a97714f81cb60a9ca5acaa3f927575d22c31a016d9b2c0f62d75712cb45bf3a8` |
| 实际执行行为测试的组合候选 | `f4625fc88727e64cdcb6316380033f044e07aea73e84b52ff6935ce69db1af2b` |
| 最终 fix/fmt 后组合补丁 | `99ec7bbee77ad40c043ce71bbc634ff4cd441aea696c4d986b9a59328591da1d` |

`source-manifest.json` 和 `README.zh-CN.md` 保留最初准备时的冻结原文。本文件追加真实执行结果；`POST_FORMAT.json` 与最终重建审查记录追加最终字节身份，不回写或改造旧证据。

## 原生红绿结果

执行日期为 2026-12-09（America/New_York）。均由真实 `just test --locked -p codex-hepta-runtime` / nextest 执行，显式 `--retries 0`。以下 skipped 是未被当前选择执行的用例或 ignored 故障用例，不计作通过。

| 阶段 | 实际结果 | 原始记录位置 |
|---|---|---|
| 基线 + identity / generation 复现断言 | 2 run，0 pass，2 fail，26 skip；exit 100 | 原件归档 `journal-v2/native-red-v3-result.json` 与 `.stderr` |
| journal V2 / generation 候选常规 runtime | 31 run，31 pass，0 skip；exit 0 | 原件归档 `journal-v2/native-green-v1-result.json` 与 `.stderr` |
| 基线 + 独立目录同步故障复现断言 | 3 run，0 pass，3 fail，27 skip；exit 100 | 原件归档 `directory-sync/native-red-v2-result.json` 与 `.stderr` |
| 独立目录持久性候选，故障选择 | 3 run，3 pass，27 skip；exit 0 | 原件归档 `directory-sync/native-green-fault-result.json` 与 `.stderr` |
| 独立目录持久性候选，常规 runtime | 27 run，27 pass，3 skip；exit 0 | 原件归档 `directory-sync/native-green-normal-result.json` 与 `.stderr` |
| 真正组合候选，故障选择 | 4 run，4 pass，32 skip；exit 0 | 本目录 `native-fault-result.json` 与 `.stderr` |
| 同一组合候选，常规 runtime | 32 run，32 pass，4 skip；exit 0 | 本目录 `native-normal-result.json` 与 `.stderr` |

首组红断言为 `audit_generation_exhaustion_rejects_self_transition`、`audit_reopen_rejects_rebound_plan`。独立目录持久性红断言分别覆盖 create/reopen、prepare 和 commit；组合又覆盖祖先目录同步的 create/reopen 路径。

故障选择使用 `-E 'test(cell_split::tests::audit_directory_sync_error_)' --run-ignored only --test-threads 1`；常规 runtime 使用 `--test-threads 2`。故障 shim 对实际目录 `fsync` 返回 EIO，并要求观察标记，测试检查错误传播、owner quarantine、禁止 uncertain-owner 后续改写以及 reopen 恢复路径。未把 shim 的本地编译自检当作产品行为通过。

最早的 identity runner 因工具路径或 diff 预检中止，目录故障 runner 的首次 C 编译因共用 `/tmp` quota 中止；这些阶段没有产生可用的产品断言结果。记录中保留其原因，以上红结果只引用随后真正运行断言的 v3 / v2 原件。未通过修改产品源码、放松断言、调长 60 秒门或自动重试消除红结果。

## 限定 fix/fmt 与最终字节核验

行为测试之后执行了两轮限定操作，均记录在 `POST_FORMAT.json`：

| 次序 | 命令 | 结果 |
|---|---|---|
| 第一轮 | `just fix -p codex-hepta-runtime` | exit 0；新增测试中的函数指针数组触发 `type_complexity` 警告 |
| 第一轮 | `just fmt` | exit 0 |
| 第二轮 | 将测试内原函数指针类型写为局部等价 `PlanMutation` alias 后，`just fix -p codex-hepta-runtime` | exit 0；`native-fix-v2.stderr` 不再包含该警告 |
| 第二轮 | `just fmt` | exit 0 |

依赖中的既有 warning 仍可见，因此不宣称所有依赖零 warning。没有因 Clippy 改动范围外产品源码。遵循仓库流程，fix/fmt 后未重复行为测试；`tests_after_fix_fmt = 0`。

独立审查以四个基线 Git blob 分别重建格式化前、后的完整文件，验证两条 `git apply --check` / apply 路径及 SHA，最终四文件与工作树和 `POST_FORMAT.after` 逐字节相同。静态差异为：

- `cell_split.rs` 仅调整 `SNAPSHOT_VERSION` 的 import 顺序。
- `cell_split_persistence.rs` 和 `CELL_SPLIT_MIGRATION.md` 逐字节未变。
- `cell_split_tests.rs` 仅增加等价函数指针 alias、两处 assignment closure 的格式化 block、折行和尾逗号整理。测试名称、cfg/ignore、断言、值、调用、分支和阈值保持不变。

复制的独立核验原件为 `RECONSTRUCTION.json`、`REVIEW.zh-CN.md`、`pre-to-post.diff`。最终四源文件的 `git diff --check` 退出 0。实际行为结果仍属于格式化前源；最终源另有 fix/fmt 和静态等价核验，不伪称重新执行过行为测试。

发布暂存时，把 `.patch` / `.diff` 原件本身作为新文件加入索引后，全量 `git diff --cached --check` 返回 2：32 条诊断均精确对应这五个归档文件中内容为单个空格加换行的 unified diff 空白上下文行。源文件和其他资格文档的限定检查退出 0。保留原件语法与 SHA，不为清除这类归档诊断改写冻结补丁；最终发布清单分别记录两类检查结果。

## 兼容性与持久性边界

1. Journal V2 将完整有序 plan 与独立 handoff identity 纳入记录和 envelope witness，并在 reopen / journal CAS 时核对。合法并发 writer 的更新仍由既有锁与 head CAS 处理；checksum 不能防止拥有任意存储写权限的攻击者。本次未增加无必要的 same-head witness CAS。
2. Journal V1 缺少可从文件自身独立恢复的 plan / handoff identity，因此明确拒绝，保留原字节，不从调用者新传入的身份自动升级。恢复需独立确认原始状态及另行授权的新 generation。内存快照仍为 V1。
3. generation 必须存在可表示的严格后继；`MAX - 1 → MAX` 有效，`MAX → MAX` 饱和自转换被拒绝。
4. Unix create / reopen 同步完整目录祖先链。建立该状态后，同一个存活 owner 的后续 rename 只同步实际改变的父目录；live owner 期间目录命名空间必须稳定，这也是旁路 lock 文件指向同一 writer domain 的前提。目录或文件系统无法完成同步会报错，不确认成功。
5. rename 后同步失败为 `JournalDurabilityUnknown`：新文件可能已经可见。既有 owner 被 quarantine，错误处理与 rollback 不继续改写该不确定结果；reopen 在锁内先校验身份与状态，再完成目录同步，失败继续拒绝返回可用 owner。
6. 非 Unix 保留原有 atomic-file 行为，本补丁不声称非 Unix 具备等价目录持久性。Linux fault injection 不是物理断电试验；也未验证所有文件系统、设备写缓存或恶意目录替换场景。文件系统及设备仍须履行同步契约。

上述结果验证的是 runtime 状态迁移与错误恢复边界，不构成模型性能提升、候选自主选择、拓扑激活、科学任务独立功效或 RSI 完整闭环的证明。

## 另一工作树的 49-crate gate

本轮另一个工作树（7b19 + journal V2 候选）的 49 个 Hepta crate gate 实际为 **3582 run / 3574 pass / 8 fail / 28 skip，exit 100**，不是本最终组合补丁的全量通过结果。其 8 项失败仍由主执行者在独立环境 / fixture 分支复核；本限定补丁不混入那里的 fixture 修改，也不把待核失败改写为已闭合。

该全量 gate 的原始 JUnit、stderr、运行意图和源差异随下述归档保留。它与历史 494 clean-main 或 043f overlay 的统计分别记录，不能相互替代。

## 原件归档

`native-pre-fmt-originals.tar.gz` 含 54 个原始文件，压缩文件为 286,384 字节，SHA-256：

`4ff4bc63817963b05ca2142a9570c7bb7202531c1604c6d0ff07f7b07a4b4cad`

归档内部按 `journal-v2/`、`directory-sync/`、`combined/` 保存阶段身份；本目录另保留组合 native 原件及最终 fix/fmt 元数据。发布清单在仓库外生成，列明暂存文件的路径、mode、Git blob、字节数和 SHA-256，并绑定 base tree / index tree，以免清单递归包含自身或改动冻结 manifest。
