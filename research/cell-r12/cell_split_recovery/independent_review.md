# Cell split 迁移准入的独立只读审阅

## 审阅对象和证据身份

本记录是独立代码审阅，不是测试执行记录。审阅者没有修改 Rust 源文件，没有运行新增回归、原生测试或故障注入测试。实际红绿执行、运行环境和收尾证据由实现者另行记录。

审阅工作区为 `/workspace/scratch/b1390e117dcd/router-oracle-fix`，基底 HEAD 为 `56fafd93fbd57580b78ce4e6e6e4fbd090829997`，其父基底为主干 `e76b324`。下面的 SHA-256 指向该工作区中已经加入准入修复、新增回归并完成格式化后的最终文件；这里不把本地工作区 HEAD 当作补丁已发布的远端提交。

| 文件 | 已审阅版本的 SHA-256 |
|---|---|
| [cell_split.rs](../../../codex-rs/hepta-runtime/src/cell_split.rs) | `ece03ccdc087214e50b72575c7fa16b4d3de12833970af94fc89f21a7c0c497d` |
| [cell_split_tests.rs](../../../codex-rs/hepta-runtime/src/cell_split_tests.rs) | `4c32cd919ef2d893d9d52c80967faa70a91d204dd7ca809ba04b28564d8a5621` |

格式化后相对基底，两份文件合计新增 121 行、删除 8 行：生产文件的差异为 18 行，新增回归为 111 行。格式化差异的独立只读确认见本文末尾。

## 结论

对上述版本的只读审阅没有发现需要阻断这份最小补丁的问题。集成仍应依据实现者实际取得的测试结果；本记录不替代那些执行证据。

### 根因与修改对应准确

原 `migrate` 把 quarantine、phase、generation 和 snapshot 准入检查放在迁移闭包内。任何此类拒绝都会进入公共错误收尾；只要不是 `InjectedCrash` 且 owner 尚未隔离，就调用 `persist(Migrating)`。

因此，对已经 `Committed` 或 `RolledBack` 的 owner 重复调用 `migrate`，虽然返回错误，仍可能改变 journal head 和持久化阶段。Committed 落盘信封的 writer fence 还会变成 predecessor，而内存 phase 仍可能保持 Committed。冷重开随后将 Migrating 视为未完成状态并隔离。这是返回拒绝却污染持久化终态的具体路径。

补丁把纯准入检查移到闭包之外，在任何 phase 修改、子迁移调用及 `persist` 之前返回。Quarantined 检查仍先于 SnapshotMismatch，原来的拒绝优先级保持。成功通过准入后，实际迁移与真实失败收尾继续沿用原路径。

### 崩溃与不确定发布的语义保持

- `CrashAfterPrepare` 仍在准入成功后才检查和消费。它返回的 `InjectedCrash` 仍由错误收尾排除，不增加第二次 journal 写入，因此保留 Prepared 的崩溃前像。
- 当前代码的不确定持久化错误实际名为 `CellSplitMigrationError::JournalDurabilityUnknown`。`persist` 在该错误发生时先将 owner 置为 Quarantined；迁移收尾的 `!self.is_quarantined()` 条件继续阻止再次写入。恢复仍要求持锁冷重开处理可见信封。
- 当前 control-plane 接口没有名为 `PublicationUncertain` 的 Rust variant；`to_organ_error` 把上述错误映射为 callback 错误。隔离后的 owner 会拒绝 rollback，外层 host 因 rollback 失败而隔离，已有 fail-closed 行为保持。这里审阅的是现有控制流，没有宣称另一个未存在的类型化接口已获验证。

### 回归设计覆盖了被修复路径

新增 `rejected_migration_preserves_durable_state_in_every_phase` 包含 Committed、RolledBack、Empty、Prepared、Migrating、Quarantined 六个阶段。每个阶段各设计错误 snapshot、错误 predecessor、错误 candidate 三次拒绝；五个非 Prepared 阶段另设计一次精确重复参数调用。

**23 次拒绝是对测试源码的设计计数（6 × 3 + 5），不是本审阅者独立执行了 23 次测试。** 该测试设计比较内存状态、phase、writer fence、journal head 和文件字节，并在冷重开后核对状态、phase、head 与文件字节。它直接覆盖“错误返回伴随 journal 降级”的原始问题。

Cold reopen 的预期保留既有规则：Prepared、Migrating、Quarantined 重开为 Quarantined；Empty、Committed、RolledBack 保留各自阶段。正常迁移与崩溃/持久化失败路径的实际测试是否通过，由实现者的执行记录说明。

### 相邻入口的限定检查

也定点阅读了 `snapshot`（prepare 入口）和 `rollback`。它们的正常参数或阶段拒绝没有 `migrate` 这种统一错误持久化收尾，未发现同类生产路径。`Rollback` failpoint 本来就在参数检查之前，这是明确的故障注入行为；本审阅没有据此增加一个泛化的新生产缺陷。

## 格式化后的确认

已完成只读确认。生产文件的 SHA-256 在格式化前后都为 `ece03ccdc087214e50b72575c7fa16b4d3de12833970af94fc89f21a7c0c497d`，字节未变。

测试前像 SHA-256 为 `1dc16a6c71fa288d5d4a8899cd9ee0447b9afcc9f6fb8ece22755078c88312cc`，与保存的红前像文件一致。将它和最终 `4c32cd919ef2d893d9d52c80967faa70a91d204dd7ca809ba04b28564d8a5621` 文件作只读差异比较，唯一变化是 `reopen_persistent(&path, plan, digest("handoff"), children())` 的参数换行、缩进及尾逗号。参数值、调用顺序和 `.expect("reopen after rejected migration")` 均保持，未发现语义变化。

因此上述审阅结论覆盖表中的最终格式化版本。此步骤没有执行或重跑任何测试；实际执行证据仍由实现者单独记录。
