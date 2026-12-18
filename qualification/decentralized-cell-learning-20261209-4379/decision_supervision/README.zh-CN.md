# 最终 Outcome 之前的 Decision 监督视图

## 当前资格范围

本目录的小型 Rust 组件已经在固定 Linux 源码工作区完成实际验证：**五个新测试全部通过，scoped fix 和原 just fmt 均 exit 0**。实际测试输入为 `SOURCE_FREEZE_V2.json` 与 `INTEGRATION_V2.patch`；当前格式化后的源码身份和回执见 `EXECUTED_QUALIFICATION.json`，可应用当前补丁为 `INTEGRATION_FORMATTED.patch`。`SOURCE_FREEZE.json`、`INTEGRATION.patch` 保留未执行初稿的完整身份。

原 `LedgerWriter::freeze_dataset` 需要真实 outcome watermark。动作模仿的数据可以先于最终反馈存在，因此新增接口 `read_current_learning_decisions_v1(maximum_records)` 在同一个既有 owner 内构造有界的只读视图。它只选择当前 objective 下活跃的 `AuthenticatedDecisionV2`，按原 ledger sequence 排序，不制造 Outcome 或奖励数值，不更改任何 reward dataset 的准入条件。

私有的 `OwnerLearningDecisionV1` 将输入承诺与教师标签分开。输入只有既有 run snapshot、objective、policy、candidate IDs 和完整性承诺；教师 chosen action、精确 chosen propensity、postdecision support 和事件身份留在标签或 lineage 一侧。这里没有构造未选择动作的概率，也没有把 digest 当成正文特征。 原 V2 Decision 的准入仍要求一个经签名且非零的 chosen propensity 字段；它是否等于真实行为概率另由 producer/source 合同支持。这个只读视图没有新增外部 teacher 的 unknown-propensity 记录类型。无法取得外部 agent 的真实行为概率时，不得为了进入该 ledger 把它填成 1；一般纯 BC 采集仍需独立、明确表示 Unknown 的监督来源合同。

私有的 `OwnerLearningDecisionProjectionV1` 绑定逻辑 ledger identity、trust distribution 与 generation、objective、完整 frontier / witness 以及最大历史记录数。所有历史记录都计入 1..4096 的上界，超出就拒绝，不取前若干条冒称完整数据集。任何 ledger 追加、信任分布变化或来源失活都使旧视图不能通过当前性复核。

该视图继承现有 writer admission 和恢复的信任假设；它不重新鉴权已经持久化的历史签名。它没有 JSON/Serde 构造入口，没有转换为 `DatasetSnapshotReceiptV3` 的方法，也不授予 Memory Replay、训练、奖励、采用或外部效果权限。已复制出去的字节不能通过 revalidate 被物理召回；真实正文来源和每次使用时的权限仍需其 source owner。

## 文件与编译前提

`source/` 是五个完整目标源码文件；`prior_source/` 是其中三个已有文件的精确前置字节。前提是 `3ffe1e370c2759322f6598b1221e11e7521f4c8e` 加上先前已发布的 Episode projection 小组件，不能把补丁宣称为直接基于未修改 main 的差异。新模块复用该组件的 `LearningEpisodeInputV1`。完整 source SHA 与前置 SHA 在当前 V2 freeze 内列出。

目录额外保存的三个 Cargo.toml 是已发布 Episode 包中相同的原始 workspace / crate 清单，只供原格式化脚本恢复 Rust 2024 edition 上下文；这份有限源码快照不是一个可以独立 cargo build 的完整 workspace，真实编译仍使用上述隔离工作区。身份见 FORMAT_CONTEXT_ORIGIN.json。

改动不涉及 Cargo 依赖、锁文件、原 reward freeze、原签名角色或任何 HIA 分支。发布路径仍只有本 qualification 目录；实际验证在隔离的精确源码工作区完成，实际输入身份、命令、退出码和原始日志已保存于完整执行归档与 execution_receipts/。

## 五个针对性验证

1. 只追加两个真正通过原签名 owner 的 Decision、没有任何 Outcome，视图可读取；原 `freeze_dataset` 仍返回 `OutcomeWatermarkRequired`。
2. 改变教师动作与 postdecision support 不改变输入视图；真实标签和事件身份保持分开。
3. 一次无关 ledger 追加使旧 cut 失效；即使 objective 不变，trust rotation 也使旧视图失效；改变 objective 后不能继续读旧 objective 的决策。
4. 在一个合法混合反馈 fixture 中，原 unlearning owner 撤回 Decision 后，旧视图失效且重建视图不再包含它。该测试使用的真实 terminal fixture 只服务原 unlearning API 的合同，不用于让第一个纯 Decision 测试通过。
5. 整个 ledger 超过指定上限时拒绝，即使 eligible Decision 的数量没有增加；不静默截断。

实际只运行了这五项新测试：`just test -p codex-hepta-learning-ledger -E 'test(decision_supervision)'`，随后按仓库要求执行该 crate 的 fix 和格式化。nextest 共 5 passed、145 skipped，过滤跳过不记作通过；没有重复先前 438 项或新增的九项 Agentd 测试，也没有在 fix/fmt 后重跑测试。四份源字节全不变；仅测试文件由原 rustfmt 换行，字符串、注释与所有非空白 token 保持。23 份既有源码 SHA 护栏保持，没有无关文件改动。

## 与完整在线学习仍有的距离

这是 owner 内的一份当前只读数据视图，不是已经接入训练 daemon 的纯 BC 数据集。下一步仍需与真实 Memory Replay 的 source 关系、正文 encoder profile、决策监督 learner、候选验收和唯一采用接线。原 ledger 仍是每个 episode 一个 Decision；外部 agent 的多步工具轨迹还需要真实的 step / run 关系。没有真实新用户数据、学生独立执行、任务收益或耗时优势被本目录的接口定义证明。
