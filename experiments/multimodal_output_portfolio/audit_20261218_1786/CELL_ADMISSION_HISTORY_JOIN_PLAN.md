# Cell 历史 admission 与真实训练行的接点

源码基线：`09c83d7406bae8e0b063f4b094f0c233a5d60326`，tree
`189de9a87ff0bc978220626d25322cb2ec7f5c06`。本轮限定实现位于
`/workspace/scratch/1786ac297790/ndu-cell-history-admission`；本文件区分基线事实、
新增源码和下一步方案。没有运行拟合、抽样或新的科学实验。

## 1. 本轮补上的数据缺口

原 durable Cell journal 在 admission 帧中已经保存完整 `NeuronModelRequestV1`，
包括 config/model/generation、encoder/head/weights/input digest、全部 Q24 特征和
输出宽度。`cell_journal_codec.rs:88–134` 写入这些值，`207–255` 用原冻结 definition
校验并恢复它们。成功 commit 后，`cell_owner.rs:353–374` 清除内存中的 pending；
原 `witnessed_history` 仅导出 commit checkpoint 和 receipt，因此已提交操作缺少公开的
owner 派生原输入读取路径。

新方法为：

```rust
CellOwnerJournalV1::witnessed_admission_history(
    &mut self,
    queries: &[CellHistoricalCheckpointQueryV1],
) -> Result<CellWitnessedAdmissionHistoryV1, CellExecutionError>
```

每个返回项包含原 `CellHistoricalCheckpointV1` 和
`admission_at_commit: CellInferenceAdmissionV1`。它从完整 replay 中、被查询 commit
应用前的真实 owner pending 取得请求；随后由原 `apply_record` / `check_commit` 验证
commit 确实消费这个 admission。后者本来就核对 operation、semantic request、snapshot、
model input digest、deadline 和实际 tick（`cell_owner.rs:194–212`）。导出路径还显式核对
原请求与原 receipt 的 operation / semantic / input digest。

`admission_at_commit` 中模型请求是原冻结请求；队列字段是 commit 前最后一次持久化的值，
不是从恢复时钟估计的值。旧 tag 2 的 None 保持 None；tag 3 的 Some 保持原观测。
这里不把 None 解释为零。receipt 中的 late-abstain、实际费用和实际所选 candidate 均保持原值。

## 2. 访问、容量和兼容边界

| 边界 | 本轮实现 |
|---|---|
| 访问主体 | 已持有独占 `CellOwnerJournalV1` 的可信 host；没有增加 RPC、全历史导出、源权限发行或训练权限。 |
| 查询身份 | 继续要求精确 commit frame anchor、Cell scope、operation ID 和 semantic request digest；不得以之后的共享 head 代替原 commit。 |
| 完整性 | 共享原扫描，验证被查询点之后的所有帧直到当前 head；最后要求独立 witness 与该 head 相同。 |
| 只读语义 | 不推理、不派发、不 truncate、不 sync、不 witness CAS、不自动 recover；恢复原文件游标。存储或完整性失败会 fence 内存 owner。 |
| 容量 | 1 到 64 项、原 64 MiB journal 上限、原 1 MiB source-material 上限。新增完整 admission canonical bytes（包含所有 feature）及 admission 前 checkpoint；单项也经过相同累计检查。该材料上限不是 heap/RSS 或任意外部序列化格式大小的测量。 |
| 老日志 | 使用原 tag 2 / 3 解码，没有改变 magic、帧、协议或迁移规则；不为缺失请求、缺失费用观测补值。 |
| 敏感数据 | 返回包含原始特征与历史状态。拥有 journal 的 host 必须在共享或训练前另行检查当前 Memory Replay 用途与撤回状态；历史 witness 不产生当前源使用许可。 |
| 返回值性质 | 公开且可复制的观测，不是签名，也不是可被下游单凭其字段信任的训练来源凭据。 |

代码复用原 history 扫描，保持旧 `witnessed_history` 的类型和结果不变。新回归使用实际
admit / commit / reopen 流程；覆盖不同原特征、多个分区、后续 reset 和 pending、错 query、
损坏 suffix、旧 None 队列。原宽状态容量回归增加真实 512 维 feature，并验证同一批
18 项 checkpoint 单独可导出，而加上 admission 和前状态后明确拒绝。

云侧只完成源码 peer 和 `git diff --check` 等静态检查；Rust 原生验证由主代理的固定源码
Mac 流程执行。本文件不把尚未取得的原生结果记为通过。

## 3. 仍不能直接宣称存在训练三元组

基线 `AuthenticatedDecisionRecordV2`（`hepta-learning-ledger/src/model.rs:117–135`）
保存 episode、objective、run snapshot、policy、原 Generator 身份、candidate set、所选 action
和 propensity。它没有 Cell journal / operation / feature 字段。

`AuthenticatedOutcomeRecordV2`（同文件 `155–177`）保存同一 episode 的真实 observer、
terminality、可选 scalar value、units、观测时间及 correction lineage。Pending / censored
不能当作零 target。相同 episode 也不能由 Cell run ID 的字符串相等来推断。

现有 `DecisionReplayBindingV1`（`hepta-agentd/src/shared_terminal_source_binding.rs:32–51`）
把原 Decision 与 owner 提供的 Memory Replay source 绑定；`239–260` 验证同一个原 Generator
的角色、controller、credential chain、key、scope 和 authority epoch。它未包含 Cell commit
或 model request。旧签名不能被解释为替它证明了新增 Cell 关系。

因此，新历史 API 已提供真实 `(feature, committed Cell receipt)`；Ledger 已提供真实
`(Decision, terminal Outcome)`。两者之间尚缺来源可核验的关系。数值行结构、相同 digest
字符串或调用者自行填写 episode 都不能填补这条关系。

## 4. 下一项最小可实现的 join

适合的组合位置是 `hepta-agentd`，它已经依赖 Neuron、Memory、Ledger 和 artifacts
（`Cargo.toml:55–77`），无需反向给 Neuron 数值核引入 owner / 数据库依赖。

1. 在真实 Cell 决策进入原 Generator 的 Decision 发布流程时，保留确切 commit query。
   增加一个独立域的有界关系声明，绑定原 Decision event、Memory source support、
   journal header、commit anchor、scope、operation、semantic digest、完整 typed model request
   digest、冻结 Cell definition 与训练 profile。由已经激活的原 Generator 身份签署；
   不发行新信任，不重写旧 Ledger 行，不把旧 V1 relation 签名复用到新字节。
2. 将这条关系作为明确 schema 的 Memory owner 内容或真实 producer 的持久记录保存。
   `MemoryRevisionRecord.content` / `content_sha256` 是真实现有字段
   （`hepta-memory/src/cognitive_model.rs:316–327`）。这一步应发生在实际 producer，不能
   从训练端事后为无关系的历史 Decision 自动补造映射。
3. 训练行 freezer 从 Memory 的 `read_shared_experience` 获取当前 Replay source
   （`shared_experience.rs:274–349`），从同一 LedgerWriter 的
   `read_dataset_records` 获取 frozen dataset 中仍活动的原行
   （`hepta-learning-ledger/src/production.rs:595–640`），再调用本次历史 API 读回原 Cell。
   验证新增关系的原 Generator 身份和所有原字节绑定；从 owner 数据中派生行，拒绝 caller
   在合法 evidence 名下另填 feature / action / target。
4. 仅对同一 episode 中唯一、活动、满足单位和时间规则的 terminal Outcome 生成已选 action
   的 scalar target。实际 Cell receipt 所选 candidate 必须与 Decision 相符；late-abstain
   不得改回原本意图动作。冻结候选 ID → head action row 映射，显式定义 FixedQ32 → Q24
   的范围和舍入规则。未选 action 不复制该 target、不填零、不声称有全动作监督。
5. 在行冻结后、拟合后、发布前以及后续 load / use 边界重核 Memory 和 Ledger 的当前性。
   现有 Memory `revalidate_shared_experience`（`353–370`）会再次读当前 owner state；仅检查
   receipt 时间窗不能发现后续撤回。保存原 signed relation 以便复核，不能只保存一个 digest。

这条路径可得到有界、可追溯的固定 feature / 已选 action / terminal scalar 行。下一块 masked
ridge 算法可以消费数值行，但它本身不认证来源。历史 API 最大 feature 维度为 512，而当前
head 学习合同最多 64；不兼容时应拒绝，不能截断输入来通过。

## 5. 数值头、CellUpdate 与一般 NDU 的实际分界

`CellHeadV1` 输出 action logits 加 value / uncertainty 两行
（`hepta-neuron/src/cell_head.rs:25–40,143–194`）。当前 F32 gated worker 输出的却是
drive / prediction 两个 state-width 向量。Cell 的 candidate 还通过 activation index 读取稀疏
状态。因此，训练 action rows 并不自动训练 gated drive / prediction，也不自动构成同一个
部署 ABI。下一源码块必须选定实际消费者并验证 shape / generation / encoder / head profile；
没有来源依据的矩阵拼接不能当作接线完成。

当前 `CellUpdatePortV1` 只有 metadata proposal 合同，仓内实现仍只有测试用 learner。
`CellParameterBundleOwnerV1` 是内存中的 bundle metadata CAS，并非 durable 参数字节仓库。
真正可复用的 durable payload publication 是 Agentd 的 `LearningArtifactOwnerService`
流程；`shared_terminal_publication.rs` 已对 tabular payload 做编码、字节 hash、manifest、
registry 和 pinned load。CellHead 还需要自己的 canonical payload codec / pinned loader，
以及实际 head 的采用路径，不能只返回新 weights digest。

内存观测也不能混用：`shared_terminal_process_memory.rs:1–4,84–100,148–177` 记录的是
Linux `/proc/self/status` 的进程 RSS / HWM，明确包括以往和并发工作，并非 fit 独占 working
bytes。它不能直接填入 `CellUpdateCandidateV1.peak_working_bytes`，更不能用缺失值补零。

上述 terminal scalar 监督在明确 profile 下可以支持 selected-action 条件均值 head。
它尚未提供每步 reward / cost、discount、联合 transition law、未来 policy 和一般 NDU 的
递归 target。原 owner terminal CE 路径还是单状态、零 continuation 的经验 law；本轮没有
把它改称全局 NDU 学习，也没有以 Z 的 covariance 解冒充 head 参数梯度。
