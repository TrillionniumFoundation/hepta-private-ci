# C7.1b：真实 g3 上的 g4 来源准备接口（实施前协议 v1）

本协议接续已完成 normal gate、尚在机械收尾的 C7.1a。C7.1a 的目标描述没有读取、拟合、发布或采用权限。下一片只编译真实来源并保留固定 g1 累计状态；g4 数值 adapter 由独立 C7.2 提供，V4 发布、cold restore 与 AdoptG4 尚未接入。

## 权威和四种身份

- 固定目标仍为原 g1 profile/contract/λ/特征及动作 schema，不把 g3 参数用作正则 anchor。
- 数值成员索引仍位于真实原 g2 的 Ledger/consumer/principal 域；原 g2 artifact 身份不能换成 g3。
- 当前参数必须来自 RegisteredRidgeReadoutOwnerV1 实际持有的 loaded g3，原 journal 的 AdoptG3 与当前 native owner 坐标均需真实复验。
- 新目的必须是 C7.1a 重新从这个实际 g3 计算的 exact g3g4 scope。目标对象、保存 summary、Version、ACK 均不授予来源权限。

## 拟新增接口与路径

私有来源编译器放在 `shared_ridge_descendant_sources.rs` 的 child `shared_ridge_g4_sources.rs`，使原 FixedAnchorStateInner 及 PreparedDescendantRidgeInputV2 仍不可公开构造。原子准备入口放在 readout 的 child `shared_ridge_readout_g4_sources.rs`。lib、readout 和 fixed-anchor 模块只增加明确的 opaque 类型 re-export。

拟公开类型：

```rust
pub enum RidgeG4InputOriginV1 {
    CurrentG3Members,
    Pending(FixedAnchorRidgeStateV1),
}
pub struct PreparedRidgeG4InputV1 { /* private owned input */ }
pub struct RidgeG4InputSummaryV1 { /* historical metadata */ }
```

拟公开 runtime 方法：

```rust
RegisteredRidgeReadoutOwnerV1::prepare_ridge_g4_sources_v1(
    &mut self,
    expected: &RegisteredRidgeReadoutVersionV1,
    target: &FixedAnchorRidgeTargetV3,
    origin: RidgeG4InputOriginV1,
    new_original_batches: &[SharedRidgeSourceBatchV2],
    exact_g4_batches: &[SharedRidgeSourceBatchV2],
    owner: &LearningArtifactOwnerService,
    now: u64,
) -> Result<PreparedRidgeG4InputV1, RegisteredRidgeReadoutErrorV1>
```

另提供同一真实 owner 下的 `revalidate_ridge_g4_sources_v1`。Prepared 只提供历史 summary、固定锚 snapshot 和按值 `into_fixed_anchor_state()`；回收只搬回真实数值数据，之后再次准备仍需完整 owner 复验。不会提供从解码 summary 构造 Prepared 的公开入口。

## 真实读取与累计规则

1. 检查 expected version、native scope、no pending、actual adopted g3。取得 g3 模型到局部变量后才允许 await；失败或 future cancellation 不恢复 live consumer。未 poll 的 async future 没有作用。
2. 经现有 g3 cold-check 路径完整重读旧原始来源与 g2→g3 来源、g1/g2/g3 当前 artifact/expiry，重新计算 target 并要求与请求精确相同。
3. 从 g3 的真实 Prepared 内取得纯数值状态 R3。允许复制的是数值、成员与来源声明，不能复制 loaded/installed capability。若输入为 Pending，要求它在当前原 g2 域下的旧 index digest 相等，并逐 key/value 包含全部 R3 成员；它是新的待验证请求，不冒称某个历史 pending checkpoint 的持久身份。
4. 原 host 在原 exact g1 Replay scope 下重新收集 Pending/R3 和新 original batches，得到 R4。复用原 exact merge 与 whole rebuild 一致性检查；相同 Decision/event 换 wrapper 不新增，相同 key 改数值拒绝，不同 Decision 同数值保留。
5. 只由同一 Memory Arc/consumer 私有 composition 构造 g4 scope host，逐份读取 exact_g4_batches。每份仍使用真实 frozen Ledger receipt、原 Generator exact principal/controller/key/chain/scope/authority_epoch 的新 relation。旧 scope grant/relation 不能替代；不自动签名、补授权或修改原 Decision。
6. 新 scope 编译后的完整 semantic row map 必须逐项等于 R4，固定 g1 HeadStatistics 也必须精确等于 R4。不能仅比较 Gram/RHS；缺失零行也失败。
7. g3 的旧 g2→g3 closure 继续验证 R3，原 g1 scope 验证全部 R4，新 g3→g4 scope 验证全部 R4。R4 新成员不要求伪造一个它从未参加的旧 g2→g3 grant。
8. 后置重读所有当前 owners 并要求相同 target、runtime epoch/model 与完整 closure；仅完整成功恢复 owner 并交付 Prepared。Memory 使用内部墙钟，Ledger/artifact 使用 caller now；这是前后观测，不是跨存储原子时刻。

Prepared 的运行绑定含 native namespace、active g3 binding/head 和 epoch。普通 completed inference 尾增长不改变模型绑定，未来拟合/发布允许合法尾增长；冷恢复 epoch、不同 actual owner、模型改变或 ABA 不能用旧 Prepared 继续。no-pending 是每次操作的当前检查。

## 有界闭包

已实际读取原 `shared_ridge_source.rs`、`shared_ridge_rows.rs` 与 continuation：每份源 ≤1 MiB，观察数/receipt records/relations 各自上限4096，原单层 source union≤64。

新片另加跨保留层的保守总界：原 R3 来源、g3 授权来源、待收集 R4 原来源和 g4 授权来源的声明条目合计≤64；将 base g2 源分别纳入相关原来源计数，重叠也可保守重复计费。声明 receipt 的 record 数合计≤65,536，因此实际编译的 Decision 行数不会超过该上界；读取时仍检查实际单源大小与所有真实编译约束。64×1 MiB 给原始 source content 的64 MiB上界，不能称它是总 RSS、结构化统计或重复前后 I/O 的总成本上界。所有继承 dataset/snapshot/support 依赖最终联合≤64，包含真实 g3 已保留的依赖。

总数超界在新增读取前拒绝；不通过删掉祖先、未去重 Decision 或略过旧 grant 获得容量。

## 必须验收的真实场景

正例：实际 AdoptG3 后，对全部旧/新成员取得 exact 新授权；追加新唯一 Decision，R4 矩与原 g1 whole reconstruction 精确相等；原 g3 owner 的模型/generation/journal/registry 不改变。无新行仍真实复验，不等于参数无变化。回收后再加一行、重新授权和准备须可用。

负例：仅已发布 g3、旧 scope grant、新 scope 缺成员、同 key 改特征、不同 Memory/consumer/真实 Ledger binding、缺 exact 原 Generator 新 relation、g3 或任一旧来源撤回、ancestor 到期、旧 epoch、pending inference、超界。真实新 scope await 的 cancellation 必须关闭 owner，历史 AdoptG3 仍可读。新增行的授权正例不以布尔/mock current 代替真实 owners。

目前协议未宣称以上新测试已执行。C7.1a 原失败/修复及其源 pins 独立封存；C7.1b 将以 C7.1a 最终机械字节为独立新基线，不修改 C7.1a gate/source 原包。
