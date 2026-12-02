# Cell owner 当前见证导出

**本候选在真实 `CellOwnerJournalV1` 上实现当前已提交状态的只读导出，新增 5 项行为测试通过，完整原生包 287/287 通过、0 跳过。** 基于组合 PR #7961 的 `b934ffe19ac3b58b17f65055a6530ccb2f0ff0e7`，没有把 Cell V1 状态转换或重贴为 Neuron V2。

实现：[cell_journal_export.rs](../../codex-rs/hepta-neuron/src/cell_journal_export.rs)；行为测试：[cell_journal_export_tests.rs](../../codex-rs/hepta-neuron/src/cell_journal_export_tests.rs)。[DESIGN.md](DESIGN.md) 在首次原生运行前记录了范围、观察点和计划门。

## 1. 实际调用链

调用者提供已知操作的查询键：

```rust
let evidence = journal.witnessed_checkpoint(
    &scope,
    &operation_id,
    semantic_request_digest,
)?;
```

这三个参数只选择 journal 实际持有的 partition 与原 receipt。方法不接受外来 snapshot、checkpoint、receipt 或资源数字。实现先检查健康状态与目标 partition 的 pending admission，再通过内部真实 owner 的 `snapshot` 和 `lookup` 读取状态；它核对完整定义摘要、scope、动态 source frontier、bundle 和当前数值 checkpoint digest。最后才读取独立 witness 并要求与该 journal 自己的当前 head 一致。

旧 `lookup` 继续提供完整历史和幂等 readback。`reset_at_frontier` 本来就保留历史 receipts，因此仅仅查到旧操作不能说明它仍是当前状态。新出口要求 receipt 的 `checkpoint_after` 精确等于当前 checkpoint 的 digest，并拒绝初始或 reset 后没有 checkpoint 的状态。动态 frontier、writer epoch 和 revision 取自实际 owner snapshot，未从冻结 admission table 复制旧值。

| 条件 | 结果 |
|---|---|
| 日志处于未解决的提交状态 | `CommitUncertain` |
| 目标 partition 存在 pending inference | `InferencePending` |
| 初始/reset 状态没有数值 checkpoint，或选择了历史 checkpoint 的 receipt | `CommitConflict` |
| 查询 scope 不属于该 owner | `ScopeMismatch` |
| operation 不存在，或 semantic digest 与保存的操作不符 | `OperationConflict` |
| 独立 witness 读取失败 | `OwnerUnavailable` |
| 独立 witness 与当前共享日志 head 不同 | `CommitUncertain` |
| 目标当前 commit 完整匹配且 witness 一致 | 返回实际 owner 数据的只读副本 |

其它 partition 可以有 pending inference：它们的 admission 已属于被见证的共享帧历史，目标 partition 的数值状态仍是当前已提交状态。出口只声明目标一致性，没有声明全部 partition 都已完成推理。

## 2. 两种身份和观察点

返回的 `CellWitnessedCheckpointV1` 保留四项：

| 字段 | 含义 |
|---|---|
| `journal_header_digest` | 编码后的冻结 journal admission header 的摘要，即共享帧链起点的身份 |
| `shared_frame_anchor` | 全部 partition 共享的日志帧序号与链摘要，包含 admission、queue-cost、commit、reset |
| `partition_snapshot` | 目标的 scope、完整 definition digest、动态 frontier、writer epoch、revision 和当前数值 checkpoint |
| `receipt` | 与这个数值 checkpoint 匹配的原始已提交 receipt，保留原模型读出、policy 与资源字段 |

共享帧序号不等于 partition 的 sparse tick 序号，共享链摘要也不等于数值 checkpoint digest。测试实际推进另一个 partition 的 admission，证明全局 anchor 会变，而目标数值状态与原 receipt 不变；两个已提交 partition 也可共享同一全局 anchor，并具有不同数值 checkpoint。

**成功的最终 `witness.current()` 读取是观察点。** `&self` 借用使当前调用期间的本地 owner 状态保持一致；独立 witness 的提供者必须由宿主认证、正确划定 scope 并提供当前读取。若 witness 在外部共享，读取后可以立即推进，甚至早于本次调用结果被消费。因此本结果没有持续新鲜度保证，也没有新增伪造的墙钟时间戳。

这是公开、可复制、可由外部构造的数据类型，**DTO 本身不是签名、真实性凭证或 capability**。消费端仍需认证数据来自哪个 owner，并按其消费协议重新建立新鲜度或验证真实日志/独立 witness。修改返回副本不会修改 owner 保留的状态或 `Arc` 共享读出；测试实际编辑返回数据并再次从 owner 读取，确认原值保留。

此方法不写日志、不做 witness CAS、不暗中调用 recover，也不编码或运行模型。丢失确认后必须先走已有显式恢复路径，才能导出恢复出的原 receipt。没有生成新的训练收益、资源测量、权限或奖励。

## 3. 原生验证

真实测试源码为 `8abbc6f3fce9344ca75770bbfa2d896ada61bcee`。在独立工作树与独立 target 中，使用原 `local` nextest profile、原 60 秒默认超时、原 1 次自动重试和原临时目录策略：

```sh
just test -p codex-hepta-neuron --offline --test-threads 4 \
  -E 'test(cell_journal::tests::export::)'
just test -p codex-hepta-neuron --offline --test-threads 4
```

| 运行 | 实际结果 | nextest 时间 | 整个命令 |
|---|---|---:|---:|
| 新出口的 focused 组 | 5 通过，282 明确过滤 | 2.976 s | 36.652 s，含独立 target 首次构建 |
| 完整组合包 | **287 通过，0 跳过** | 10.436 s | 13.962 s |

原 `every_partial_frame_boundary_recovers_only_the_predecessor` 在完整包中通过，用时 7.396 秒。169 个已记录源码、构建和 profile 输入在两次测试各自前后全部保持 SHA-256 一致。实际 `codex-rs` 工作目录与 target 的编译器元数据均为 Rust 1.96.0；设备压力样本、默认 profile 原文及摘要、命令和原始日志均保留。

测试覆盖当前 commit 的冷恢复、其它 partition pending、旧 receipt、reset 前后动态身份、错误查询键、独立 witness 不可用/缺失/变化、读取后外部变化的观察边界、真实 lost-ack 后只允许显式恢复，以及返回副本编辑隔离。原 API 的历史 readback 行为保持不变。

完整包通过后，`just fix -p codex-hepta-neuron --offline`、`just fmt --base b934ffe19ac3b58b17f65055a6530ccb2f0ff0e7` 与 `git diff --check` 均 exit 0。最后检查耗时分别为 22.754 秒、2.194 秒和 .015 秒。生产实现字节保持不变；formatter 只展开新测试的排版并按名称调整测试 module 声明顺序，两个测试文件的 SHA 因此变化。完整差异保留于 [finish/source_diff.patch.gz](finish/source_diff.patch.gz)，原 patch 的必要空格 context 行通过 gzip 无损保存，原字节摘要见 `finish/source_diff_archive.json`；已经逐项审阅。未把 169 个输入误报为最后格式化后仍全部相同，也没有在 fix/fmt 后再次执行测试。

原生入口与日志：[run_native.py](run_native.py)、[focused 回执](native-focused-1/receipt.json)、[focused 完整日志](native-focused-1/test.stderr.log)、[完整包回执](native-full-1/receipt.json)、[完整包日志](native-full-1/test.stderr.log)。最后检查见 [run_finish.py](run_finish.py) 与 [finish/receipt.json](finish/receipt.json)。

准备阶段首次 `git add` 因新增证据目录超出继承的 sparse checkout 而失败；调整本独立工作树的路径范围后继续，原 stderr 已保存于 [setup_staging_failure.json](setup_staging_failure.json)。那次没有启动测试。发布前原始 patch 的必要空格 context 行还触发了文本 whitespace 检查，原失败见 `publication_staging_failure.json`；改为无损归档而没有改写 patch 字节或放宽文本门。没有用“原先不存在新 API，因而不能编译”冒充漏洞反例；实际原生测试没有失败或被替换的运行。

## 4. 仍然开放的接线

本阶段增加了真实 owner 上可以执行并已测试的当前见证出口。普通 daemon 的创建/调用路径、Cell scope 到 Neuron V2 subject/config/generation 的宿主持久映射、新 generation 的 journal/witness 生命周期，以及跨用户 PoUW 消费和计奖仍需各自实现与验证。

现有 Cell anchor 不会被复制成 Neuron V2 witness，旧 V1 状态不会通过重贴标签迁移。没有授予 FinalUse、release、外部动作或 reward 权限，也未改动持续运行的 24 小时 WSP 实验。此候选仅以叠层 PR 提交审查，未合并主线。
