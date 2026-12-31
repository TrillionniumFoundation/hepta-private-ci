# 六环节源码与实际 checkpoint 映射

固定审计提交 `d055b89b582a6d303f315ab3dfe557a8c530f313`；自然语音源提交另为 `82655405824dbd8bd56d55fd86ae0d11ae35d849`。不把其他工作树后来变化的HEAD当成本次证据。

**Pocket4 Laya、完整QVI研究模型、当前HCSN speech CURRENT是不同模型。** Pocket4既有实物审计是冻结Laya encoder + RowLoRA，ACT/ESCALATE不是Call/Put。C/HIA/D使用四个图像/语音CURRENT，实际编辑仅` speech.decoder.2.weight/bias`；不能把两张末层张量的编辑写成六环节均已修复。

| 环节 | 真实实现与边界 |
|---|---|
| 状态表示 | [direct_stem/upstream/model.py][stem]每层是`(b,ready)`及输入条件化drive/time/gate/out；[speech_models.py][speech]只拼两层最后有效PCM frame的b/ready，128维，再经128→64 tanh→4096 tanh。frozen-rate token map的仿射/结合性质不证明末态保留完整波形信息。D保持上游h逐位不变，因此不是表示已修复证据。 |
| First-Passage/Reset | [hcsn_qvi.rs][qvi]是独立166参数HCSNQ001研究CPU模型，8cells、40active bins、8age bins及boundary/active/age/escape，含RESET和质量检查。speech所用[stem][stem]则明确是input-conditioned Erlang简化，**不是Brownian QVI或live RK4**。两条路径不能互换；边际质量守恒不证明Reset剩余价值正确。C/D没有改转移/Reset机制。 |
| Call/Put | [channels/affine_coefficients][stem]由同一drive生成解析call/put/hit，CALL_A/U/W是解析常数，不是三个独立学习头。QVI的[phase observations][qvi]保留cell内Call/Risk，跨层只传boundary。改drive会联动通道和转移，改time会改变期限；不可强制互补、不可用Laya ACT替代，也不可把decoder缩放当通道修复。 |
| Belief | 已审speech实际forward没有可直接解释为Bayesian posterior的belief头；[runtime_output.rs][runtime]把calibration转为confidence/OOD/abstain并检查资源。该结论只限已审路径，不声称全仓库没有belief研究。置信分数不等于观测似然/充分后验；尚需明确观测模型、信息集、因果配对和停止规则。 |
| Continuation Q | [weight_edit.rs][edit]有`ContinuationQ`目标契约，允许1–16维affine输出；QVI实际是10分类logits，speech实际是4096波形点。枚举目标名不是Q头已定位或语义已验证。有限行保护与小残差不能自动保持动作排序、访问律、期限和成本；本轮未验证Bellman/停止继续优势。 |
| NDU价值 | [weight_edit.rs][edit]允许1维affine `NduValue`；[固定law NDU推导][ndu]给U=h⁻¹(F)次序等价及有条件SOCP。完整speech末端tanh不满足整体仿射条件，B/C只解决特定一维缩放族。编辑Belief、Reset、策略或访问律超出固定law证明；经验图像/语音混合法则不能认证真实市场全局价值。 |

## 原生编辑器范围

[weight_edit.rs][edit]的row-QR解`A·Δᵀ=R`，实数下是可行编辑中的最小Frobenius范数，另做浮点rank/residual/L2检查。上限feature width256、outputs16、rows512。源码明确：checkpoint/encoder/state_schema/decoder/objective绑定由调用者提供，不认证真实checkpoint或特征执行；保留约束仅保护所提供的行；decoder族标签不证明first-hit/reset历史充分或目标确为NDU。

4096维speech decoder未通过该≤16输出的Rust affine编译器。新增HIA桥完成266240个FP64参数词的native SCALE，12候选与C逐字节相同；完整Predictor/restore由D单独验证。D现已完成672次真实Predictor调用、12次编辑和恢复，原文件及完整回放身份全部通过；12个arm×split的直接编辑和PG均严格劣于零输出。原未知单测由正式runtime围栏封闭，历史执行结果仍unknown，另一次明确单测6/6通过；科学矩阵只提交一次。不能扩大成通用网络、任意内部电路或全局最优原生Agent的闭环。

## 下一步判断

先闭合真实参数身份、完整forward、写回精度、回滚与数据暴露，再检查冻结表示的目标可恢复性及末层收益是否仅为消除输出噪声。C的zero对照已说明几乎全部训练收益可由静音解释；不足以证明语义或状态机制提升。完整QVI的law检查、Erlang算子精确性、affine头插值、HIA词等价、speech重建收益和Pocket4市场收益是不同证据。数值资格也不授予生产权限：[runtime_output.rs][runtime]生成的signal明确为`AuthorityPosture::DENY_ALL`。

[stem]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d055b89b582a6d303f315ab3dfe557a8c530f313/tools/hcsn/direct_stem_20261227/upstream/model.py
[speech]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/research/ndu_portfolio_continuation_20261229/natural_inputs/speech_reconstruction/speech_models.py
[qvi]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d055b89b582a6d303f315ab3dfe557a8c530f313/codex-rs/hepta-neuron/src/hcsn_qvi.rs
[edit]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d055b89b582a6d303f315ab3dfe557a8c530f313/codex-rs/hepta-neuron/src/weight_edit.rs
[runtime]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d055b89b582a6d303f315ab3dfe557a8c530f313/codex-rs/hepta-neuron/src/runtime_output.rs
[ndu]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3b52ed4d73cfd160d80eacd3db8a29801b07457/research/wsp_checkpoint_bridge_20261229_c072/NDU_CONVEX_WEIGHT_EDITOR_DERIVATION_ZH.md
