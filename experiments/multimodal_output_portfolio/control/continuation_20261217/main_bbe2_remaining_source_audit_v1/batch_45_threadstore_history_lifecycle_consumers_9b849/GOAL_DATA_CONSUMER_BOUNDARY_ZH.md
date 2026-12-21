# B45 对全模态 NDU 目标的数据消费者边界

本批核的是已经存在的会话数据路径。它能持久化、投影、恢复和搜索会话，但“历史可读”与“模型实际消费该历史”是两个需要分别证明的环节。下表所有出处均在固定 9b849 全文件阅读范围，具体 bytes/SHA 在 SOURCE_IDENTITY_MANIFEST，逐段信用在 COMPLETE_READ_LEDGER。

| 层次 | 当前真实实现 | 对训练/推理目标仍须补的合同 |
|---|---|---|
| 原始记录 | LocalThreadStore→RolloutRecorder；Legacy/Paginated 的写入和 metadata 同步分开 | 绑定原始输入对象、模态、codec、版本、split、样本身份；不能只存可搜索 preview |
| 历史 canonicalization | rollout_migration/canonicalizer + legacy_event；处理 legacy turn、rollback、compaction、图像/音频引用 | 说明哪些字段是原始观测、哪些是合成；drop 策略不能隐藏；合成 TurnComplete 不能证明计算 job terminal |
| 投影 | thread_history_materialization→thread_history transaction；paired byte/ordinal checkpoint | 投影完成是可查询历史前缀，不是训练权重更新、encoder forward 或科学结果回执 |
| 当前分支选择 | thread_rollout_resolver→RolloutLineage；revert 选择新的 immutable rollout ID | 样本消费者须绑定具体 selected rollout/可见区间，不可只凭稳定 thread ID 吞入旧或不可见历史 |
| 正常分页 | read/segment_paging/turn_lookup，summary 或完整 items | summary 只含少量展示项；完整 items 与所有原始模态 payload 也仍需明确解析/可用性验收 |
| 更新增量 | single-rollout after_updated_at_ordinal；forked lineage 当前拒绝 | 需要显式 structured watermark 和每分支样本身份后才能增量训练；不能删掉拒绝来声称已支持 |
| 用户搜索 | rg rollout 文本 + SQLite 可见交集；occurrence search 只取用户文本/final-agent | 不是基础多模态 encoder，也不是四输出语义一致性评价或 NDU 训练采样器 |
| owner 与生命周期 | writer/lifecycle lock，PreparedFork reservation，typed dispatch lock/lease | 保持正常 owner/fence/UNKNOWN 语义；F44 回归只补有限初始化取消责任，不能扩成所有外部任务终止保证 |

## 与已经审过的研究图对齐

B43 原 GOAL_INTEGRATION 附录 Git `88000224068844965fc78577c296f2839c7e0ddd`、B44 GOAL_CHAIN_UPDATE Git `91f6cb1ba2ce96a79ab439b0c6a25f2ea3789c76` 已将实际 Python 与产品 Rust 消费者分开。研究模型读取预编码 bank 的四份 embedding/mask，通过可训练 adapter 形成 16 维初始 state；它的初态和每个物理叶均解码四个输出，并按 joint mean/min 和 refinement 费用评分。这里绝不能回退成“只产生一种输出”的错误说法。

本批 thread-store 没有调用上述研究 model/tree，也没有将采集的文本、图像、音频或视频送进 foundation encoder 并联合训练。它可作为未来合法数据来源的一部分，但需要一个显式 adapter：输入必须固定 exact selected lineage 与原始媒体对象，输出必须绑定真正数值 forward 的初值、权重版本、动作概率、chance law、实际 codec 产物、质量与费用。读取一个 SessionMeta 的 model_provider 或存下一个 history checkpoint 并不满足该合同。

全局 NDU 仍应在真实递归 public history 和条件 law 上评价；不能把用户搜索的文本片段、UI summary 或迁移合成事件当作新的递归奖励。用户提出的 portfolio management 需另行固定动作暴露、预算、风险/一致性定义及共享参数耦合，避免把 UI queue/reorder 当作 portfolio optimizer。

## 本批能交付什么

这 50 份完整源文给出真实的存储消费者、失败隔离、分支可见性和几类不能外推的成功状态，供 ROOT 将后续研究结果接入产品时使用。它未新增 encoder、未运行 NDU、未验证新的 θF、未更改静态 upper 的适用类，也未宣布 HIA 已支持整模型。F44 正常初始化 cleanup 回归会单独实现与执行验收；本批声明中所有现有回归仅指源码存在并已读。

正式 ROOT 覆盖仍为固定 1,793 / DD25 snapshot 1,795。作者候选 2,243 不等于已接受，不等于全仓完成，更不等于全模态训练推理闭合。
