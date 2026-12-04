# A：独立 numerical recipe 与非授权 preview

此片是后续实际 async Memory adapter 的原 Neuron 依赖，7 路径、266+/25−，固定发表父 `113391e5bb2a6e11f70c9f3fd8f470ab622f3acc`。SOURCE_ONLY，未格式化/编译/运行。

## Recipe 的完整边界

旧 `CellActionHeadBindingV1::for_head` 函数逐字不变。新的 `for_numerical_shared_features` 从实际 parent artifact 检查其 digest，沿原完整字段/generation/spec 检查生成字段，但用独立 profile `cell-action-head-numerical-shared-features-q24-v1` 与 recipe `owner-produced-shared-feature-batch-q24-v1` 重新计算绑定。

`input_recipe()` 从 binding 全字段分别重算旧/new 域，要求且只允许一个匹配；它不是一个 caller 填写的标签，也不认证 producer。`validate_parent` 再用实际 parent 重建该确定域的所有字段。旧 `CellActionHeadRequestV1::digest_for` 明确只接受旧 sparse 域；原 `FrozenCellActionHeadV1::from_bytes` 仍仅使用旧 for_head。新数值 metadata 不能进入旧 sparse request 摘要路径。

原 `BindingWire` 只存 spec 与 binding_digest，原 decoder 固定调用旧 for_head。因此本片同时修 decoder：在实际 parent 上重算两个域，要求保存的 binding_digest 唯一匹配，之后仍经过原完整 inputs/material/auth 验证。原 BindingWire 字段、input_wire 序列化和 complete-use digest 函数逐字不变；合法 legacy 编码不增加字段。旧 binary 不理解新域，会拒绝其 binding_digest，不宣称旧 binary可以使用新 numeric journal。解码始终不构造 SharedFeatureBatch 或 live permit。

已有 training/statistics context 绑定整个 binding_digest。后续 adapter 的 source 和 model 两侧必须固定 expected numerical recipe，以及实际 ByteClass64 encoder/profile/private input；generic validator允许两种 canonical metadata不能当成两种来源都获准。更不能声称任意旧 sparse batch经换域就有新 source permission。新测试故意保留原真实 batches，但原 exact-use fixture授权拒绝新域；只有 fixture管理员另行允许完整新 intent后才测试 journal codec 冷读。该管理员是原资格 fixture，非 production issuer。

## Preview

`CellHeadTrainingJournalV1::preview(&mut self, actual learner, request)` 复用原 admission前的健康/Empty/未attempt/request/material检查，返回私有构造的完整 owners、inputs、use digest。`&mut self` 是因为原 witness健康检查在失败时会 fence内存 owner，不代表写 admission。preview不读取源/模型授权，不写 journal/witness、不拟合、不产生 permit，公开 `authority()` 固定 DENY_ALL。

admit不接受 preview参数，仍从实际learner重新生成同一 intent并重新读两种 authority再持久化。原current read与persist顺序保留。测试检查实际文件与witness不变、0授权读、无attempt，以及preview后撤回模型许可时原admit拒绝。

## 测试入口与范围

在既有 `cell_head_training::tests` 下增加私有 `preview` 子模块，显式导入 pretty_assertions避免宏歧义。两个新测试使用原 Temp/真实 journal、witness、既有六次 source fixture步骤；分别验证 preview零write/零fit/不替代许可，以及新旧域区分/旧port拒绝/旧complete-use拒绝/真实completion codec冷读。没有增加生产权限、默认启动或外部teacher调用。运行资格只属于未来实际组合源，不借父或旧 numeric PASS。
