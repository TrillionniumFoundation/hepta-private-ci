# P1：独立高维 signed identity 冷读数值接口

冻结基线：本地 `3c629fa9a956981bbcc63c6de6163dbd11e38f5b`，codex-rs `99718d32aa4215f2c74ce9a5c0ee2d8af2a59f9f`；其公开等价头为 #8128 `2c17ffd4ae6ce17d2914b42ed4c9190d6e66ba63`。独立工作树 `/Users/qianqi/hepta-dual-publication-b611/source`。本合同先于 P1 实现和测试冻结。

## 已读断口

旧 `CellActionHeadSpec/Request/FrozenCellActionHead` 限制输入 5..256、非负 Q24。旧 `CellActivationIdentityEncoderV1` 有独立确定性 ABI，不能承载新 1024 signed Q24。新 D1 的 `CellHeadDualFeatureBindingV1` 已验证实际 artifact、1..4096 宽度及完整候选顺序，但尚无对应冷读推理 port。其训练 owner 可有任意冻结 encoder 身份，仅在有限实际观察批次中验证 identity；这些事实不能推出可凭 digest 冷重建任意 driver。

## 新接口及边界

1. `CellHeadDualIdentityEncoderV1` 使用新确定性域：profile、现有独立 dual input recipe、source_profile_digest、width；generation 在单独 recipe_digest 中绑定，合法代际推进保持相同坐标 ABI。仅接受 1..4096 和原 SharedEncoder 范围 [-8,8] Q24，不进行归一化、裁剪、投影、tokenizer 或模型 forward。
2. `FrozenCellHeadDualActionV1<D>` 复用 D1 的独立 binding，绑定实际 artifact 及原 SharedEncoderOwner 的 encoder/generation。新 request/attempt/trait 与旧低维 ActionHead 隔离；请求 digest 使用新域，含实际 input digest、binding、source observation、source cell 与 profile。
3. 每次执行必须真正调用原 SharedEncoderOwner。验证实际批次 features 等于完整 admitted input 后才调用 head；非 identity 返回错误，仍保留已发生的 encoder attempt、实际 feature vector/digest、elapsed。
4. cold signed identity 构造只接受实际 head.encoder_digest 等于新确定性 ABI 的产物。历史任意 encoder 身份的 D34 candidate 不改标签、不被此构造升级。新的数值正例从明确新 ABI baseline 做真实 fit。
5. indeterminate driver 返回保留原 attempt，并永久 fence 当前 live instance。相同原请求仅返回原事实，其他请求不再次派发。cold construction 不证明旧后台已静止；host 仍须先持久 admit 和处理未知执行。
6. 所有输出 DENY_ALL。P1 只有数值冷读；真实 source/Artifact CURRENT、publication purpose、durable admission、ParentUse、Evaluation 与奖励仍在后续 P2/P3 才接入，不能用 P1 成功替代这些能力。

## 预定实际验证

- 1、65、1024、4096 signed 宽度的实际 immutable artifact 冷读和真实 SharedEncoder 调用；完整通道与固定顺序一致。
- 不同 source profile、实际 encoder ABI、generation、artifact 与候选顺序拒绝；旧 <=256 / 非负入口仍拒绝新 profile。
- 超宽、越界、改值未改 canonical digest、source/binding 不符在 dispatch 前拒绝。
- 实际非 identity / 错宽 driver 输出拒绝并保存发生的 features 和成本；实际 head 算术拒绝保留完整 attempt。
- 实际 indeterminate 后同请求 readback / 不同请求 fence，物理 driver call 计数不再增长。
- 从新确定性 ABI baseline，经两条 authored signed 1024 训练行实际 dual ridge fit，冷解码 successor 后输出与原实际 owner batch 直接 evaluate 全对象相等；这不是新 teacher 采集、fresh 泛化或 owner 授权验证。

先跑变更 crate 的 `just test`，再 scoped `just fix` 和 `just fmt`，保存测试源与格式后源的精确转换，不在格式后重复测试。P1 按独立 ABI、独立 port、测试支持、实际控制拆分 <500 行审阅片；最终组合才具备资格。所有失败原样保留；没有更改原 deadline、旧 grant 或任何持久性要求。
