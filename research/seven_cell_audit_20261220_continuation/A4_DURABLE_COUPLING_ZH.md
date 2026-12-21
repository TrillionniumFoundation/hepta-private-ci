# A4：既有 durable journal 的实际耦合与最小演进

状态：只读设计审计，尚未修改产品代码。产品固定 SHA：83250cb3ff8fdf7ed0d9eb7a190a1cd7b2af6b9a。A3 已独立封存，3/3 接线测试不代表 A2 durable attempt 已完成。

## 结论

可以复用既有持久化基础设施；底层已经按 profile 泛化。不能仅把 CellHeadUpdateLearnerV1 参数换成 CellUpdatePortV1 就接纳 A2，因为上层 admission、授权 usage、数据 codec、算术预算、attempt 与 completion 都携带具体的 raw action-only ridge 语义。

需要保持的是旧 profile 的逐字 readback 兼容；新 temporal-credit profile 必须使用独立版本与独立 frame/header/use 域。复用一个 Store<Profile,W> 与引入新的 profile 是同一持久化机制的扩展，不需要复制锁、fsync、witness 或恢复算法。

## 已存在的可复用层

[cell_head_training_frame_store.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/83250cb3ff8fdf7ed0d9eb7a190a1cd7b2af6b9a/codex-rs/hepta-neuron/src/cell_head_training_frame_store.rs) 第20–33行定义 Profile，关联 Owners/Status、MAGIC/FRAME_DOMAIN 和数据态 append。Store<P,W> 在第35–229行统一负责原始文件锁、40字节头、至多两帧、payload limits、fsync、witness CAS、完整记录回读和尾部处理。cold transition 不会发放 live permit。

[原raw profile](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/83250cb3ff8fdf7ed0d9eb7a190a1cd7b2af6b9a/codex-rs/hepta-neuron/src/cell_head_training_storage.rs) 第9–41行使用 HPTCTB01。
[StrictSourceSet profile](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/83250cb3ff8fdf7ed0d9eb7a190a1cd7b2af6b9a/codex-rs/hepta-neuron/src/cell_head_source_set_training.rs) 第42–84行已经复用同一 Store，使用 HPTCSS01。不能把这层已经具备的能力误报为待发明的新 journal。

## 实际耦合点

| 位置 | 现有语义 | 对 A2 的影响 |
|---|---|---|
| training.rs:48–56,103–156,206–247 | permit 保存具体 ridge learner；preview 取完整 material；run 保存原 attempt/candidate | 单独使用 CellUpdatePortV1 只得到 outcome，不足以获得完整原始输入及 attempt |
| training_types.rs:38–66 | parent 是 CellHeadArtifactV1；context 是 action binding+onehot supervision；观察为该profile编码 | A2 scalar rows、contract、HEPTACH1 source不能伪装成该输入 |
| training_codec.rs:236–275 | base_bundle 是 supervision.context_digest；参数必须覆盖每个 action weight+bias，并按固定顺序命名 | A3 base 是真实 CellParameterBundle digest，A2仅一个 action-weight；摘要域/坐标合同不同 |
| training_material.rs:62–83,147–159 | onehot Training+Retention；正 ridge 系数；solver产品数及两次 retention预算 | A2三因子credit和1–64paired rows不是ridge观测/预算 |
| training_completion.rs:39–49,225–238 | fit_attempted + parent/candidate实际retention次数，成功必须两侧完成 | 不得伪填这些字段以使A2通过 |
| training_completion.rs:247–291 | dense artifact JSON digest；全dense mask索引；action权重+bias变更验证 | A2 HEPTACH1 payload、scalar mask及raw credit error须有明确新codec |
| training_types.rs:153–175 | 两独立原owner readback，加真实 with_model_update consumer-entry | 泛化必须保留实际授权入口，不能以公开receipt副本代替权限 |
| source_set_training.rs:169–251 | strict source-set同样绑定ridge及逐源真实grant/material | 不宜在第一个小切片同时重写 |

上述文件均位于 codex-rs/hepta-neuron/src/。对 method-specific 输入的冻结并非偶然阻碍：它确保先授权的是实际被执行的同一批材料。任何新端口都必须保留这一性质。

## A4a：建议首先验证的窄改动

新增一个明确限定“现有 raw action-only profile”的 learner port 模块，固定其版本语义，承接四个原始能力：

- 现有 request check；
- 按独立 owner budget 导出完整 raw admission material；
- 已执行的原始 attempt receipt；
- 同一次执行产生的真实候选 artifact。

让现有 CellHeadUpdateLearnerV1 通过真实委托实现该端口。training.rs 的 preview/admit/permit.run 改成经此端口工作；尽量保留原公共包装调用方式，不同时改 StrictSourceSet 或 daemon 接线。types/material/codec/completion/storage/frame_store 的旧语义保持不变。

此阶段估计是一个不足150行的端口模块和20–50行委托修改，再加定向验证；这是计划范围，不是已实现的行数或已通过的测试。该接口只接受现有profile材料，仍不能让A2伪装成ridge。因此它只能关闭“原 journal learner 耦合可抽取且旧回放兼容”的子问题，不能关闭 durable A2。

拟验证门槛：现有 raw journal 的 Candidate、NoUpdate、真实错误、lost-ack 和 cold readback；保留一份改动前实际生成的 admission+completion 文件，在改动后用相同原owner/witness上下文原样读回；原public入口调用继续编译。只测试相关模块，不扩到整个产品workspace；之后最终 just fmt。

## A4b：真正接入 A2 仍需的版本化工作

在既有 Store<Profile,W> 上接入明确的 temporal-credit profile。需要完整冻结 source bytes/pin、semantic head、实际bundle/scope/frontier、contract、scalar coordinate、有序paired rows及完整请求；completion须保留真正的credit调用/回执/raw error/原结果/候选payload和原成本口径。cold恢复必须只读原事实，AdmittedUnknown 不得恢复 live permit 或自动重算。

A2 input 当前私有、attempt 是 ScalarCreditAttemptV1，A3 callback 仅提供 association receipt 与活端口。需要正式的 frozen-material/attempt 接口，使被授权材料确是该端口消费的材料，不能在wrapper中另拼一份“看起来相同”的声明。新 usage 也须由现有授权owner适配并进入真正 consumer-entry，而非只复用 owner名称。

[CellHeadArtifactV1::from_head](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/83250cb3ff8fdf7ed0d9eb7a190a1cd7b2af6b9a/codex-rs/hepta-neuron/src/cell_head_artifact.rs) 第41行允许包装真实head，但 to_bytes 的JSON profile是 cell-head-affine-q24-v1，与A1 HEPTACH1编码不同。转换改变artifact bytes digest，必须作为明确的不同工件身份处理，不能悄悄修改已有candidate_artifact_digest。

不同的新profile需要不同的 MAGIC/frame/use/codec版本；旧raw与strict文件原样保留、原解码器原样工作。共同Store仍是唯一持久化实现。产品集成还需要实际row来源接纳、总预算和host生命周期，不由一次研究fixture测试自动推出。

## 本次未做的事

没有创建另一个journal、没有放宽旧validator、没有写新的crypto实现或分析签名弱点、没有宣称durable尝试/EVAL/采用/RSI已闭合。以上变更需在父任务选择具体可验证切片后再实现。
