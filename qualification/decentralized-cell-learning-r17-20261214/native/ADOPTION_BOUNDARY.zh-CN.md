# 代际、撤回与实际采用接口

固定版本：`4740b5d39213ee9e807586de92b5119c446a5e18`。本文记录真实代码边界；原生分块回放没有执行生产发布。

## 已存在的职责

| 原有类型或方法 | 实际保证 | 与本次两块回放的关系 |
|---|---|---|
| `HeadLearningContractV1.require_head` | 编码器、代际、宽度、动作数一致；合同字段非零和动作ID唯一 | 每块都直接调用，不能用它证明语义声明真实 |
| `CellHeadV1.evaluate` | 头与batch的编码器、代际、roster、特征宽度匹配，整数数值范围合法 | 对两块均调用；任一块拒绝则不产出全局选择 |
| `propose_cell_update` | 请求绑定原bundle/前沿；候选恰为下一代；训练参数与资源预算受限；候选无效果授权 | 是更新提案入口，不进行live权重替换 |
| `CellPartitionOwnerV1.reset_at_frontier` | 新writer epoch和source frontier围栏旧准备工作，清空temporal checkpoint；存在pending inference时拒绝reset | 可确认状态撤回边界，不能把它说成head权重已重新拟合 |
| `NeuronRuntime.bootstrap_after_deletion` | 撤回计划精确下一代、前代checkpoint lineage一致、新config/native同代；新空journal与空witness，不装载旧checkpoint | 可确认原有删除重建入口；新权重必须来自实际保留数据重建 |
| `CellParameterBundleOwnerV1.publish/current` | scope内CAS头、精确前代与代际、不可变组件清单、幂等operation receipt | 已有bundle元数据owner，不需要另写一套当前版本注册表 |
| `LearningArtifactOwnerService.publish` | 在现有受信owner内验证撤回前沿、artifact admission、payload和registry前代，保存发布状态 | 需将双head数值artifact接入实际发布材料与现有host |
| `current_registry_view` / `revalidate_current_registry_view` | 当前registry head、record count、storage binding、trust/lease、恢复状态与时间检查 | 供最终使用边界确认当前性；离线读取旧快照不等于当前使用授权 |
| `ArtifactOwnerCurrentReaderV1.current_registry_view` | 基于独立保留的floor读CURRENT，核对持久化快照并再次发现头；变化时有限重试后拒绝 | 是点时读，消费端须在最终使用时重新取view；不提供跨推理效果锁 |

## 为什么不能用两个新实例冒充一次live采用

在同进程分别构造gen1和gen2原生head及SharedEncoderOwner，可以验证跨代batch组合被拒绝。gen1旧头和gen1旧batch仍可用于自洽历史回放，这是不可变数值对象的预期行为。全局当前性在artifact/currentness owner处判断，不能把上述历史计算误称为撤销失效，也不能凭跨代错误测试声称系统已完成全局版本切换。

`NeuronRuntime.bootstrap_after_deletion`的receipt也没有执行数据删除或训练。它绑定外部已验证的撤回证据和保留数据集合，强制不复用temporal checkpoint。若新head字节实际仍含被撤回样本的统计影响，只改变generation和摘要不构成删除。

## 尚需接上的具体材料

现有 `LearningArtifactOwnerServiceConfigV1` 要求实际root、`ArtifactOwnerTrustV1`、签名writer lease、可选但独立来源的当前头floor、带scope的withdrawal registry、storage binding与可信主机时钟。

`LearningArtifactPublishRequestV1` 要求operation ID、`WithdrawalBoundArtifactAdmissionV3`、实际payload字节、签名当前头、期望registry前代头和时间。Admission又绑定实际 `LearningArtifactManifestV2`：来源dataset及lineage、前代关系、字节摘要和长度、training code、runtime/device/objective/compatibility/schema/normalization身份、producer、生成和到期时间。这些字段必须来自对应原有owner和实际训练/验证材料；资格脚本中自定的非零digest不替代它们。

本回放还需要一种由已有host接受的双headpayload编码与加载入口，绑定全局动作顺序、16+11分区、共享encoder/feature schema/量纲、两个原生head摘要与同一snapshot。加载后每次最终使用须通过已有current registry view重新确认该artifact仍可用。本文未在生产host添加这个入口，也未申请或伪造生产签名/信任材料。

## 固定源码依据

- [HeadLearningContractV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4740b5d39213ee9e807586de92b5119c446a5e18/codex-rs/hepta-neuron/src/head_learning_contract.rs)，Git blob `591b360f9a251b9a7965cecd6afcc26879241e76`。
- [Cell update提案](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4740b5d39213ee9e807586de92b5119c446a5e18/codex-rs/hepta-neuron/src/cell_update.rs)，Git blob `98450a43ac2306f79dfe309628be23108f020094`。
- [Cell state owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4740b5d39213ee9e807586de92b5119c446a5e18/codex-rs/hepta-neuron/src/cell_owner.rs)，Git blob `71b69648a67b768e62dd9321e9ec14a43c4651a2`。
- [NeuronRuntime删除重建](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4740b5d39213ee9e807586de92b5119c446a5e18/codex-rs/hepta-neuron/src/runtime.rs)，Git blob `2495a6f7ade8534c8a144e592d83171d78194311`。
- [Cell bundle CAS owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4740b5d39213ee9e807586de92b5119c446a5e18/codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs)，Git blob `3d1386a8eeacd7580a955bf365c3e01b5df90792`。
- [Artifact owner service](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4740b5d39213ee9e807586de92b5119c446a5e18/codex-rs/hepta-learning-artifacts/src/owner_service.rs)，Git blob `b20bd96b5756f1b0dfd37636b68299d0c2d764d6`。
- [Current reader](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4740b5d39213ee9e807586de92b5119c446a5e18/codex-rs/hepta-learning-artifacts/src/owner_current_reader.rs)，Git blob `d905f8cc506ce4f7ed9b80c478a90e9214e4c62b`。
- [Withdrawal-bound admission](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4740b5d39213ee9e807586de92b5119c446a5e18/codex-rs/hepta-learning-artifacts/src/admission_v3.rs)。
