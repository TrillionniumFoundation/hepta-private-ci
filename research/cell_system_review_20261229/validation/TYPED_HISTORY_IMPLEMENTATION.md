# LEARN01 子缺口：typed witnessed history 实现

## 状态与准确范围

本候选只把已有 CJ03 历史读取接口泛化到现有 sealed CellKernelV1 所决定的 checkpoint 类型。历史结果保留完整 K::Checkpoint，包括 Temporal V2 的 i128 低位及 Mixed 的具体 variant；Sparse 保留默认泛型和原 activation_q24() 调用方式。

这是 typed 历史读取，不是泛型训练算法、历史信用恢复算法、训练准入许可或完整 LEARN 闭合。历史值仍是观察数据，不能因为有当前见证就被当作 current checkpoint 或当前训练权限。

基线为已交付 C：613d138b3ffeaf1e316ef00050c392cf33efefb9。动手前核对了实际 root 源码：历史实现、测试挂载文件、原历史/容量测试、journal/codec/transition/kernel、V2 实现及 V2 journal tests 均与该固定提交字节一致。没有切换 checkout。

本轮只完成源码审查、apply_patch 实现、测试编写及静态差异/身份核对；未运行 Rust、fix、fmt、测试或 push。C 阶段的通过结果不继承为本候选的通过结果。

## 原缺口与最小改动

原 cell_journal_history.rs 的第 57、77 行结果类型没有泛型，snapshot 默认是 Sparse；第 83 行方法位于仅包含 W 的 CellOwnerJournalV1<W> impl。owner、initial_owner、apply_record 已支持 K，但该公开历史读取入口无法对 Temporal/Mixed owner 使用。这是本轮确认的源级接口缺口，没有伪造“原代码实跑失败”记录。

生产修改只有以下内容：

- CellHistoricalCheckpointV1<K: CellKernelV1 = SparseConfig> 的 partition_snapshot 改为 CellOwnerSnapshotV1<K>。
- CellWitnessedHistoryV1<K: CellKernelV1 = SparseConfig> 的 checkpoints 保存对应 typed 历史对象。
- witnessed_history 位于 CellOwnerJournalV1<W, K> 的泛型 impl，返回 CellWitnessedHistoryV1<K>；内部 replayed 类型同步传递 K。
- 引入现有 CellCheckpointV1 trait，使历史完整性/材料计数继续调用具体 checkpoint 的 digest() 与 bounded_encoded_bytes()。
- activation_q24() 仅在 CellHistoricalCheckpointV1<SparseConfig> 特化中提供；没有为 Temporal、Mixed 或 role wrapper 伪造 Sparse accessor。

没有新增 trait、类型擦除、checkpoint 转换、数值投影缓存或 codec。public re-export 沿用现有定义；Cargo、依赖和其它 crate 均未改动。

## 保持不变的运行契约

源码差异未修改历史扫描算法或任何条件分支。仍从原 locked journal 文件重建临时 owner，重放全部记录，包括目标 commit 之后的 suffix；每条记录走原 apply_record/validate_commit 和绑定 kernel。

| 契约 | 本候选行为 |
|---|---|
| 精确 commit 身份 | 仍检查 frame anchor、scope、operation、semantic request、revision 增量、receipt/checkpoint digest 与 source frontier |
| 全日志与见证 | 原 header/帧链/长度/current head 验证及最后独立 witness 读保持不变 |
| 健康隔离 | storage/integrity/witness 故障仍 fence owner；query/material-limit 错误仍不 poison |
| 只读 | 不新增写入、truncate、sync、CAS、recover 或 inference；原文件游标恢复路径不变 |
| 容量 | 1–64 查询、原 MAX_FRAME_BYTES/MAX_JOURNAL_BYTES/max_records、1 MiB 输出材料上限完全不变 |
| 材料计数 | 仍为原 commit payload 长度加具体 checkpoint 的 bounded_encoded_bytes()；V2 按完整状态计量，没有降为 Q24 投影 |
| current 与历史 | 返回历史当时的 frontier/epoch/revision/checkpoint；observed_current_head 只是本次完整扫描的当前头观察 |

Sparse 调用者省略泛型参数时仍得到原类型及 activation_q24()。Typed 调用者从 partition_snapshot.checkpoint 读取自己的具体类型；Mixed 必须显式匹配 variant。

## 新测试与原负例复用

新增独立 sibling 文件 cell_journal_typed_history_tests.rs，仅在既有 cell_temporal_v2_mixed_tests.rs 末尾挂载三行。这样可复用现有真实文件/witness fixture、V2/Mixed encoder/model fixture、typed open/commit、三种 kernel partition table，不扩展公共测试 API。

新模块显式导入 pretty_assertions::assert_eq，避免上一阶段 glob 宏导入歧义。新增两项 meaningful tests，尚未执行：

| 测试 | 断言 |
|---|---|
| v2_history_retains_fractional_state_across_updates_reset_pending_and_reopen | 先产生 Q24 全零而 Q61 低位非零的已提交状态；后续更新、reset、新 pending、冷重开及提交后，读取仍完整等于旧 captured 历史；旧 operation 在 current export 中按真实状态返回 CommitConflict/InferencePending，不能成为 current |
| mixed_history_keeps_sparse_v1_and_v2_kinds_after_later_commits_and_reopen | 一个 shared journal 中捕获 Sparse/V1/V2 精确 commit，反转查询顺序，再更新全部 partition 并重开；完整历史对象和各 variant 保留，V2 的非零低位不丢失 |

共用测试断言比较完整 CellWitnessedHistoryV1，并在读取前后比较：journal 字节、witness 文件字节及当前锚点、非 EOF 文件游标、所有被查询 partition 的 live snapshot 和 pending admission。模型执行/读取及 encoder 计数也检查无额外调用。测试使用 fixture model port；文件 journal 和 witness 是已有真实存储实现。

原 cell_journal_history_tests.rs 与 cell_journal_history_capacity_tests.rs 未修改。非法查询/重复查询、损坏或不完整 suffix、变化或不可读 witness、材料超限、失败后的 fencing/可继续提交等负例仍由同一泛型实现的 Sparse 默认实例覆盖；本次没有复制负例或降低门限。

## 文件集合与预测试冻结身份

相对 C 源码 blob，Rust 源码/测试合计 +303/-9，即 312 changed lines，小于 500。注意 root 的本地 Git index 仍可能把 C 新文件显示为 untracked；下面差异数按 C blob 与实际文件字节比较，不把既有 C 内容计为本阶段新增或删除。

所有 Rust 路径均在 codex-rs/hepta-neuron/src/：

| 文件 | 本阶段差异 | 当前行数 | SHA-256 |
|---|---:|---:|---|
| cell_journal_history.rs | +13/-9 | 284 | 833bac8c589afc077c06adb09efc86d7d27b0c1e33148daf774a967b17dc08e3 |
| cell_journal_typed_history_tests.rs | +287/-0 | 287 | d39fa3fce47ea954515543304470be5d894c58449053e990651c22f6e4fd5a5d |
| cell_temporal_v2_mixed_tests.rs | +3/-0 | 289 | 79f8353815c300d02baf15f09c538454728950f2f1aa77db449c926ea8664be3 |

三文件 source bundle SHA-256：

    b9cb9eb54cc624d5e54c741e4ed43fae76e3f3c3d8fdbf39aa25f135ccabae5b

算法与前阶段一致：按完整仓库相对路径排序，连接每项 path + NUL + 小写文件 SHA-256 + LF，再 SHA-256。集合不包含本说明文件；修复/格式化后须生成新身份，不能沿用这个预测试哈希。

本阶段写权限及实际写入仅为上述三件 Rust 文件和本文件。原 mixed tests 的 286 行前缀与 C 字节一致，末尾仅增加新模块挂载；没有改动其既有测试逻辑。

## 验证交接

根任务已经准备的单阶段流程为：冻结 baseline → just test -p codex-hepta-neuron --locked --retries 0 → 三个直接消费者 all-target check → just fix → just fmt → 保存前后源码与日志，同 stage 不重跑测试。本轮没有启动这些命令，也没有报告任何新增 Rust pass 数。

静态审查已核对泛型传递、trait 方法解析所需导入、Sparse 特化、测试模块/夹具可见性、旧 receipt 在 reset 后仍保留的实际行为、读取前后完整对象断言，以及写入范围/源哈希。实际编译、测试和 lint 结果由 root 新阶段日志决定。角色包装 kernel 的 typed history 由同一泛型路径承载，但本次未新增独立 role-bound history 测试；不把此前 role journal 测试算成本次验证。

原缺口固定源：[cell_journal_history.rs @ C](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/613d138b3ffeaf1e316ef00050c392cf33efefb9/codex-rs/hepta-neuron/src/cell_journal_history.rs#L54)。保留的重放/提交路径：[cell_journal_codec.rs @ C](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/613d138b3ffeaf1e316ef00050c392cf33efefb9/codex-rs/hepta-neuron/src/cell_journal_codec.rs#L346)、[cell_journal_transition.rs @ C](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/613d138b3ffeaf1e316ef00050c392cf33efefb9/codex-rs/hepta-neuron/src/cell_journal_transition.rs#L14)。
