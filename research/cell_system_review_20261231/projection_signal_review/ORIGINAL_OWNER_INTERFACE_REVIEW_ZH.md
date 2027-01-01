# Temporal 分化信号：原 owner 接口独立审查

## 结论与审查范围

**原 journal 已保留精确聚合所需的 prediction；无需另造可写 owner、重跑模型或改变 journal codec。** 最小工程缺口是：通过同一个原 owner 验证完整 split cohort，取得逐项严格配对的原 receipt 和 typed checkpoint，再累加未取整误差和与活动计数。已有单 Cell 读取原语可复用，尚未找到完成整个 cohort 合同的现成聚合器。

审查固定于 [c8ea58d13037de322383c1380ee290b516aa3ade](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c8ea58d13037de322383c1380ee290b516aa3ade)；本报告涉及的 Neuron/Infer blob 与理论报告所用 7600a0b 相同。范围是固定符号、相关定义和调用路径，不声称穷尽所有分支。Rust、HIA、provider、live owner 写入均为 **0**。没有重复执行 BigInt 参考，没有新增 Rust 聚合实现；以下接口和测试均为待实现设计。

独立复核理论原稿 blob：`3ba196b4baccb1e3b1e9244a8f968ca048979b22`；原参考源码：`f2bd2fd831837cd9f9290d03f2189f3deb837753`；原结果：`67fcadc7ec0f9797ac8bf3162a250aaa20a9c4c8`。5 组见证、14/14 属于该原执行，不是本独审新运行。作者已接受并确认落实一项措辞修正：将“数值状态和对应 readout”限定为“**数值状态及逐坐标 Q24 activation 投影**”，避免暗示所有标量 signal 自动等价。

## 一、代数与真实类型范围

TemporalTraceV2 的逐坐标更新与选择相同有序坐标交换，前提是完整 Q61 状态、相同时间常数、每一步相同实际时钟增量和原 drive 的对应投影。数值等价不把 child 的新身份、generation、lineage 或 checkpoint digest 视为父身份，也不证明成本、NDU 或任务收益等价。

原 representation 宽度为 1..=256，两向量等长，元素绝对值不超过 H=8·2^24；Temporal V2 的 Q24 activation 也在此范围。误差是非负整数绝对差总和除以宽度后向下取整。最大未取整总和为 256·2H=2^36，处于非负 i64 范围；实现仍须 checked 累加并核对原上限。通用 Temporal kernel 没有 scalar Reader 的宽度至少 5 限制。

按真实 child width 加权已经取整的均值，与精确父误差最多相差 **1 个 Q24 LSB**；活动比例同理最多向下相差 **1 ppm**。不加权平均不同宽度的 child 均值没有此精度界。例子的 1、−2、−3 是 Q24 原始整数 LSB，不是实数单位。

强反例成立：trace 全零，分区 [0,1]/[2,3]，prediction A=[0,0,−2,0] 与 B=[−1,0,−3,0] 产生相同的全部 child signal 字段，却分别得到父 error 0 与 1。signal 未含 prediction，一般情形不能由这些 child signal 唯一还原误差。相反，signal 保留完整 activation，正坐标计数可以重算；当前 scalar SequenceReader 固定 prediction 全零，误差也能从 activation 重算。**不可识别性只针对一般 prediction error，不针对所有信号。**

依据：[temporal_trace_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-neuron/src/temporal_trace_v2.rs)、[cell_kernel.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-neuron/src/cell_kernel.rs)、[cell_types.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-neuron/src/cell_types.rs)、[cell_sequence_reader_v1.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-infer-worker-host/src/cell_sequence_reader_v1.rs)。本审查没有证据表明主干正在采用错误的 child 均值聚合。

## 二、已有原始材料与各自边界

| 原接口或数据 | 确实提供 | 不能据此声称 |
| --- | --- | --- |
| CellDecisionReceiptV1.representation | 原提交完整 drive_q24、prediction_q24；Arc 保留原不可变值 | public receipt 不是签名、当前使用权或可信来源能力 |
| 原 typed checkpoint | Temporal 完整内部状态、trace_q24()、本地 sequence 与时钟 | 单独的值不证明与某 receipt 配对或跨 child 同步 |
| witnessed_checkpoint | 同一原 owner 当前配对 snapshot+receipt、shared head、末次 witness 检查 | 不签发持续新鲜度；shared head 不是该 commit 的 exact frame anchor |
| witnessed_history | 指定原 frame 的 receipt 与当时 typed checkpoint；全 suffix 验证至当前 head | 历史不等于当前；多条真实历史不自动形成共同 cut/round |
| CellOwnerJournalReadbackV1 | shared lock 下完全 acknowledged 的 typed replay；分别 lookup/snapshot/pending | lookup 与 snapshot 分别成功不自动证明二者是一对 |
| NeuronFeatureReceiptV1 | 完整模型 drive/prediction 及 request/runtime/output 绑定 | 没有提交后的 Temporal activation；结构检查不认证任意远端 worker |

[cell.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-neuron/src/cell.rs) 在原 decide 路径保存模型输出的两向量，并由同一步 native kernel 产生 checkpoint。[cell_journal_codec.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-neuron/src/cell_journal_codec.rs) 已持久保存完整 tick，恢复时重建 representation 后走原 transition 验证。因此精确聚合不必扩充持久格式。

Feature receipt 更靠近模型输出端。仅采用它会再次面临“此输出是否确实提交、对应哪一个 checkpoint”的问题。应优先复用原 Cell journal 已提交配对材料；不能把任意 caller-supplied feature receipt 或统计量标为认证结果。

## 三、历史 API 返回目标 commit 的 checkpoint，不是 latest

定义位于 [cell_journal_history.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-neuron/src/cell_journal_history.rs)，blob `21873845af8c7b0223f06f68b0795411507ffdd7`。实现的关键顺序是：

1. 查询携带原宿主保留的 **commit_frame_anchor**，以及 scope、operation_id、semantic_request_digest。单次 1..=64 个查询，不接受重复 frame sequence。
2. 从原 specs/genesis 完整重放。到目标 frame 前，原 lookup 必须尚未存在这条已提交记录，防止把更晚 shared head 当成原提交。
3. apply_frame 后立即取目标 partition snapshot 与原 receipt，要求 revision 恰好增加 1。
4. 明确核对 **receipt.checkpoint_after == checkpoint.digest()**，并核对 source_frontier，然后保存这一对。
5. 继续验证所有 suffix 至当前 head，末次检查独立 witness 和文件长度；不会用末尾 latest 替换已经保存的历史 checkpoint。

因此 CellHistoricalCheckpointV1<K> 确实携带目标 frame 的原 typed state，与 receipt.checkpoint_after 配对；可在这些材料上只读计算精确误差。mutable borrow 仅序列化文件游标，所有扫描出口尝试恢复游标，不运行 truncate、sync、witness CAS、恢复修复或推理。存储/完整性失败可令内存 owner unhealthy，不等于改写 journal。输出材料上限 1 MiB。

**不能省略的输入：**公开 CellDecisionReceiptV1 不含 exact commit_frame_anchor。后来观察到的共享 head 可能已包含其他 partition，不能代替。必须使用原执行时实际保留的 anchor；未发布的 Stage1 committed-source API 不能算作当前主干能力。若宿主未保留，可另设有界原 owner anchor 发现接口，但当前 API 没有它，不能猜造。

多条历史提交各自有效，也不足以证明它们构成某个共同 journal cut，更不足以证明共同 logical round 或授予当前训练/执行权。

## 四、当前 lookup 的旧 receipt 与 pending 必须显式拒绝

[cell_owner.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-neuron/src/cell_owner.rs) 的 lookup **先查 receipts，再检查 pending**。后续新提交或 pending 存在时，旧 operation 的 receipt 仍可正常返回；snapshot 则返回最新状态。直接拼接可能把旧 prediction 配给新 activation。

已有 [cell_journal_export.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-neuron/src/cell_journal_export.rs) 的 witnessed_checkpoint 提供更严格原语：拒绝目标 partition pending，取得原 latest checkpoint，核对 definition、scope、bundle、source_frontier 和 receipt.checkpoint_after，末次 witness 等于 owner head。seed-only、initial/reset 后没有相应 decision 的状态不能导出 decision checkpoint。其他 partition pending 对单 Cell 观察允许；完整 cohort 新接口必须逐 child 检查。

Readback 每次 lookup/snapshot/pending 都检查 witness，但没有自动配对、历史转发或完整 cohort 聚合。复用 readback 仍需相同显式拒绝逻辑。成功结果仅陈述观察时刻，外部 witness 随后可以推进。

## 五、完整 cohort、原 mapping 与共同轮次不可混同

[cell_split_typed.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-neuron/src/cell_split_typed.rs) 的 validated genesis 验证 2..=64 个非空 child，各 ordered index 数等于 native width，索引在界内、无重叠、完整覆盖父宽度，并约束原 scope/model/normalization/tau/encoder 等身份及 child generation。原 population/journal 保留完整 child specs。完整性应以原集合判定，不能由 caller 递交的子集定义。

公开 CellTemporalSplitReceiptV1 含 source/genesis/child checkpoint 身份，但**没有直接导出 ordered index mapping**。mapping 保存在 retained genesis payload；原 decode 用它构造 typed checkpoint，当前解码结果未保留可直接使用的 mapping 视图。

总误差和、维数与正坐标数不需要重排父坐标；完整父顺序 activation 向量必须从原验证 genesis 解出或保留 mapping，不能接受 caller 顺序为权威。这可复用原 payload，不意味着必须新写持久字段。

同一原 head 下的完整当前 cohort，表示一个共享 journal cut 内各 child 最新提交；**不保证同一个 logical round**。相同本地 sequence 不能替代执行合同。要证明等价未分裂父步骤，还须核对每一步真实时钟、全局 drive/prediction 投影、共同轮次与原预算。receipt 保留向量和请求摘要，但摘要不能反推出所有原 input/NDU 结构，也不能建立跨 owner 同步。

## 六、最小 typed 接口设计

第一切片限于：**同一个原 split journal 的完整当前 cut，精确标量 moments**。在现有 CellOwnerJournalV1<W, TemporalTraceConfigV2> 的只读借用下实现，必要时由原 Population 转发，不打开新 writable owner，不调用 admit/commit/recover/model。

以下名称只是设计，固定源码尚未实现：

```rust
fn witnessed_current_temporal_cohort_moments(
    &self,
    expected_genesis: Digest32,
    members: &[CellCommitLookupV1],
) -> Result<CellTemporalCohortMomentsV1, CellExecutionError>;
```

CellCommitLookupV1 仅含 scope、operation_id、semantic_request_digest 这些不可信查找键。expected_genesis 必须与原内部身份比较。接口按原 specs 核对恰好全部 child，拒绝重复、缺失、额外、不同 scope/genesis；逐项取得严格当前配对，拒绝 pending、seed-only、旧 receipt 和 epoch 混配。

activation 来自配对 checkpoint.trace_q24()，prediction 来自原 receipt.representation。内部 checked 累加 dimension_count、positive_count、absolute_error_sum_q24，最后只除一次。输出保留原 header/genesis/current head、成员/checkpoint/epoch/sequence/time，并最终复核 witness=head。建议结果字段私有且不提供任意反序列化构造，但它仍是观察，不是 effect、训练或未来使用许可。

该结果应称为当前 cohort moments，不能伪造父 CellDecisionReceiptV1，不能直接宣称父 trajectory 等价。V2 projection_count 为 0，不能推广其他 kernel。历史版和父向量重建版宜另设入口，分别保留 exact anchors 与原 mapping/round 合同。

本次固定符号与调用路径检索未找到上述完整聚合器。现有 population_v2.rs 是不同的 Sparse population 机制，误差取最大绝对差（L∞），不能当作 Temporal 均值聚合；cell_evidence.rs 为单 Cell 诊断，也不建立完整 cohort。这不是对所有分支的不存在证明。

## 七、下一步实际验收

以下为尚未编写或执行的候选测试：

- 非零 prediction、余数、非等宽 child 的精确和；零 prediction Reader 特例；完整 activation 重数正坐标。
- 完整 cohort 的缺失、重复、额外成员、不同 genesis/epoch，以及父向量 ordered mapping。
- 旧 receipt + latest checkpoint、目标 pending、reset、seed-only 的拒绝。
- 同文件 cold reopen；历史 exact frame 配对；较晚 shared head 冒充 commit anchor 的拒绝。
- 完整 suffix、witness 不一致、容量边界；失败时 journal/witness/metrics 字节不变。
- current cut 与 logical round 分离；父 trajectory 资格另验真实时间与完整输入投影。

本次没有关闭 Rust 编译、Linux recovery、cohort 运行接线或 Agentd 当前使用资格。

## 固定源码索引

完整索引见 [ORIGINAL_OWNER_SOURCE_INDEX.json](ORIGINAL_OWNER_SOURCE_INDEX.json)。关键精确路径与 blob：

| 定义/路径 | Git blob |
| --- | --- |
| [codex-rs/hepta-neuron/src/cell_types.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-neuron/src/cell_types.rs) | `2ebf991c0b1360e8878e03fa3fe541f4b8afa471` |
| [codex-rs/hepta-neuron/src/cell_kernel.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-neuron/src/cell_kernel.rs) | `5d239066eeda1727b42aad6e16896346dd39e1e0` |
| [codex-rs/hepta-neuron/src/temporal_trace_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-neuron/src/temporal_trace_v2.rs) | `37b9c009748f3d0d766120fdf8cbd754dc4acde5` |
| [codex-rs/hepta-neuron/src/cell_journal_codec.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-neuron/src/cell_journal_codec.rs) | `cf8d577456b810a2e6e8d77b81afc8923269b186` |
| [codex-rs/hepta-neuron/src/cell_journal_history.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-neuron/src/cell_journal_history.rs) | `21873845af8c7b0223f06f68b0795411507ffdd7` |
| [codex-rs/hepta-neuron/src/cell_journal_export.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-neuron/src/cell_journal_export.rs) | `92880646167cc2e33ccc474d45ccf9ffb11ed6f0` |
| [codex-rs/hepta-neuron/src/cell_journal_readback.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-neuron/src/cell_journal_readback.rs) | `fda4997b6376826adb82a122ab52bed03039e568` |
| [codex-rs/hepta-neuron/src/cell_split_typed.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-neuron/src/cell_split_typed.rs) | `3a78be1eec9406d2fb6735a69557fc262c68e5b9` |
| [codex-rs/hepta-neuron/src/cell_journal_genesis.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-neuron/src/cell_journal_genesis.rs) | `182ee78d5e2c9619b3b309a86c7f55be6601a469` |
| [codex-rs/hepta-neuron/src/cell_population.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-neuron/src/cell_population.rs) | `8d8571b8292cb0b23c66483b6dbdba55e79b53c7` |
| [codex-rs/hepta-infer-core/src/neuron_feature.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-infer-core/src/neuron_feature.rs) | `f3725c47ea2e9fc0847a119698699f6f654f4857` |
| [codex-rs/hepta-infer-worker-host/src/cell_sequence_reader_v1.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-infer-worker-host/src/cell_sequence_reader_v1.rs) | `60c2f725a62010a36722ba0128ca13f423b10cb1` |

CellDecisionReceiptV1 与 CellRepresentationV1 均定义于 cell_types.rs；witnessed_history 及其三个查询/返回类型均定义于 cell_journal_history.rs。这两处是原 prediction 与历史 activation 的直接接点。
