# 来源、候选与采用之间的实际缺口

## 固定范围与结论

本次只读核对的提交为 `98035e9f82585b6232e99837406a3ee26dc5c69a`。未修改封存源码，未运行新实验或测试；本文不是对全部调用者的穷尽性证明。

**已有真实 Agentd 发布、独立选择、授权冷启动及评分消费者。A4b temporal completion 尚未接入这些消费者，也尚未接入 CellPopulationRunV1。** 宿主替换 selected 定义表不能单独证明候选模型已被采用。

## 实际调用与类型

| 环节 | 现有入口与事实 | 剩余连接 |
| --- | --- | --- |
| 完成记录 | `TemporalCreditJournalV1::readback()` 返回 `TemporalCreditStatusV1::Completed`；`ScalarCreditCompletionV1::candidate_payload` 保存原 HEPTACH1 字节。[1] | 历史完成数据不产生评价、发布或采用权限。 |
| held-out 数值评价 | `CellHeadFitV1::evaluate_holdout(head, samples)` 复用原整数核，检查训练行 ID 与输入摘要不重叠。[2] | 该 API 绑定私有训练身份的 ridge fit；不可为 temporal 候选伪造 ridge fit。描述性误差也不是质量门槛或独立收益证明。 |
| 工件发布 | `CompletedCellHeadPublicationV1::read_completed → manifest → publish` 实际调用 `LearningArtifactOwnerService::publish`，保留来源、CURRENT 与 ACK 后检查。[3] | 输入硬绑定 `CellHeadSourceSetTrainingJournalV1 + CellHeadMemoryReplayEntryV1 + CellHeadArtifactV1`，不能直接接 A4b 的 temporal journal 或把受控来源冒充生产 Memory。 |
| 独立 selection | `ArtifactSelectionVerifierV1::verify → VerifiedArtifactSelectionV1`；`record_verified_selection` 记录 `OperatorAccepted → Selected`；`load_selected_candidate` 加载精确字节。[4] | selection 不是 activation。生命周期仍要求评价、shadow、canary、operator acceptance 等对应证据，不可用选择签名代替这些环节。[5] |
| 真实 Agentd 消费 | `PublishedCellHeadArtifactV1::load_shadow → CellHeadColdStartPolicyV1::load/new_policy_host`；`score` 在独立 activation lease 内执行 head，生成政策输入与评分承诺。[3][6][7] | 可复用消费者确实存在，但仍要求 strict publication/source、独立 selection、activation lease，以及匹配的 feature/policy 配置。 |
| 新 population run | `CellPopulationRunV1::open(file, witness, Vec<CellJournalPartitionV1>, max_records)` 固定完整表；`step` 经 `NeuronInferenceControlPort` 推断、决定、提交。[8] | 该 runner 与 Agentd policy 消费者是不同类型链。其入口不接收已发布 head 或 verified selection；模块明确不执行参数采用。 |

## 必须保留的两个边界

**HEPTACH1 与 native 工件需要双 payload digest。** A1 的 HEPTACH1 与 native `CellHeadArtifactV1` 的 canonical JSON 是不同字节格式。正确转换是严格解码原 HEPTACH1 为 `CellHeadV1`，再通过 `CellHeadArtifactV1::from_head(...).to_bytes()` 编码；保留原 payload digest、新 native payload digest及二者绑定的同一 semantic head digest。不得改写原 journal 的 `candidate_artifact_digest`，假装它原本指向新格式。[9][10]

**模型输出语义不能互换。** `CellReadoutModelPortV1` 执行对角 reconstruction，输出 drive/prediction；仿射 action head 的现有数值消费者是 `FrozenCellActionHeadV1::from_bytes(..., SharedEncoderOwnerV1)/execute`。Agentd 的 `from_activation_identity_bytes` 还要求实际 encoder ABI、5–256 维 source profile、有序 action IDs 与代际一致。不能补零、改 generation 或替换 digest 强行接通。[11][12][13]

## A5a：最小下一实现切片

建议先实现“temporal 完成记录 → native head 的只读交接及独立评价输入绑定”，暂不修改 runner。

1. 从原 journal 读取实际 Completed，仅接受包含 candidate 的成功记录；保留原 material、attempt、owner/source 观测与 HEPTACH1 字节。
2. 用独立小适配器生成 native head 和“双 payload digest、同一 semantic head”的交接收据；不新建 journal、不训练、不产生许可。
3. 冻结独立评价来源、切分、指标及 baseline；由真实 encoder owner 产生匹配代际的 feature batch，复用 `CellHeadV1::evaluate()`。不为调用旧 helper 再拟合 ridge，不把回放一致性称为收益。
4. 后续切片再接既有 Artifact owner。若复用完整 Agentd cold-start 链，应明确扩展 completed-source 接口，保持原 strict 路径，加入版本固定的 temporal 来源适配；不得伪造原 Memory replay 或私有 publication 对象。

A5a 的有限验收是实际完成记录、同一 head 的 native 工件及评价输入绑定可核对。**它不关闭采用。** population 采用还须证明独立选择与 activation 所指向的精确工件，确实由新 run 的实际 inference/control 消费者执行；旧 run 仍绑定原定义表与原 journal。来源当前校验、发布和新 run 建立也不能仅凭共享借用声称跨 owner 原子事务。

## 固定源码

[1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98035e9f82585b6232e99837406a3ee26dc5c69a/research/seven_cell_audit_20261220_continuation/rust_temporal_credit_durable/temporal/completion.rs#L7-L20
[2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98035e9f82585b6232e99837406a3ee26dc5c69a/codex-rs/hepta-neuron/src/cell_head_ridge.rs#L92-L176
[3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98035e9f82585b6232e99837406a3ee26dc5c69a/codex-rs/hepta-agentd/src/cell_head_artifact_publication.rs#L64-L409
[4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98035e9f82585b6232e99837406a3ee26dc5c69a/codex-rs/hepta-learning-artifacts/src/selection.rs#L260-L396
[5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98035e9f82585b6232e99837406a3ee26dc5c69a/codex-rs/hepta-learning-artifacts/src/closure_v2.rs#L560-L605
[6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98035e9f82585b6232e99837406a3ee26dc5c69a/codex-rs/hepta-agentd/src/cell_learning_cold_start.rs#L124-L206
[7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98035e9f82585b6232e99837406a3ee26dc5c69a/codex-rs/hepta-agentd/src/cell_learning_cold_score.rs#L34-L159
[8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98035e9f82585b6232e99837406a3ee26dc5c69a/codex-rs/hepta-neuron/src/cell_population.rs#L41-L117
[9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98035e9f82585b6232e99837406a3ee26dc5c69a/research/seven_cell_audit_20261220_continuation/rust_cell_head_candidate/codec.rs#L38-L74
[10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98035e9f82585b6232e99837406a3ee26dc5c69a/codex-rs/hepta-neuron/src/cell_head_artifact.rs#L40-L101
[11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98035e9f82585b6232e99837406a3ee26dc5c69a/codex-rs/hepta-neuron/src/cell_readout_model.rs#L70-L165
[12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98035e9f82585b6232e99837406a3ee26dc5c69a/codex-rs/hepta-neuron/src/cell_action_head.rs#L224-L308
[13]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98035e9f82585b6232e99837406a3ee26dc5c69a/codex-rs/hepta-neuron/src/cell_activation_identity.rs#L118-L147
