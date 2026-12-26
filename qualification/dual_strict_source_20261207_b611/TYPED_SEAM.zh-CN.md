# 高维 dual → 原始 strict ModelUpdate：最小 typed 接缝

基准为 gen4 evidence 26ebeb4d1a3e98caa0d70d0331583a72773305c6；生产树 0544ca346a579caa1a337962a0c2027ff78456b6。数值 dual 复用 root 已发布 #8114 的原始生产实现；不改该 solver，不混入 frontier 优化、Evaluation 或 Chain 账本。

## 已确认不能沿用的类型

| 原路径 | 精确障碍 | 必须保持的旧合同 |
|---|---|---|
| cell_head_update_data.rs / CellHeadUpdateLearnerV1::build_bound | 明确拒绝 input_width >64；p*k >1024；solver 预算按 p=d+1 的 primal 计算。 | 不将旧 learner 改为按输入维数自动切算法，不放宽旧预算。 |
| cell_update.rs / cell_head_update_request.rs | CellUpdateRequestV1 是至多1024个 scalar StableId；编码及普通 owner wrapper 再次检查。1024维6动作需要6150个 scalar。 | 不把一整行伪称单个旧 scalar，不全局提高1024。 |
| cell_head_source_rows.rs | 固定旧 rows profile，values_q24 长度<=64，只有原 SourceSet learner 构造真实视图。 | 不把新行伪装为旧 rows，不从外部 JSON 造 SharedFeatureBatch。 |
| cell_head_source_set_training_rows.rs | 旧 source-retention dataset <=1MiB、d<=64、参数<=1024；严格相邻代、源行ID、编码器、输入和训练/留出分离。 | 旧 dataset bytes/digest 与验证保持。 |
| cell_head_source_set_training_material.rs | 每源及合并 i128 Gram/RHS；验证要求其来自相同旧 moments profile。 | 不把高维 raw rows 的哈希当“统计已验证”，不生成 p² 巨矩阵冒充 dual。 |
| cell_head_source_set_training_codec.rs / completion.rs | request、scalar mask、completion 均按上述旧域重建；新 solver 不能直接借用旧完成物。 | 旧 magic、frame、admission、completion、original owner/use digest 全不变。 |
| CellHeadSourceSetModelUpdateLeaseV1 | operation=cell.head.fit.budgeted-strict-source-set.action-only.v1，scope 承诺旧 material/profile。 | 旧 ModelUpdate、Replay、ParentUse 不自动授权新 dual。 |
| CellHeadMemoryReplayTargetV1 / binding | purpose 与实际旧行解码/覆盖绑定，完整原 owner Current 检查，不接受摘要替代数据。 | 继续所有 grant 独立覆盖与当前性，保持原 Memory owner 锁/期限。 |

已完整阅读并保留关键副本在 dual-strict-readonly/ 与 gen4-readonly/。这些障碍相互独立，不能仅换 fitter 然后把原 journal PASS 复用为高维资格。

## 实施边界

新 profile 是 action-only、全 action weight+bias、1<=d<=4096、1<=k<=16、1<=n_train<=256，retention 1..256，源上下文 1..16。所有行都由真实 Shared Encoder owner 产生；同输入的 parent/candidate retention batch 分别在原 owner 的相邻代产生。权重、value、uncertainty、abstain 边界完全沿用原 numeric dual 和原 retention 保留要求。

Memory 接缝仍最多16个原 grant、每条原内容64KiB、合计原预算上限16MiB。新完整 canonical row document 保持至多1MiB；这是独立于 solver 最大 n*d 的运输上限，某些理论最大形状因完整原行装不下会被拒绝。不得宣称所有4096×256行组合已接通。首个目标是真实1024维、6动作、有限行数的 strict fit；前置数据/哈希/解码成本另计。

旧 SourceGrantBinding/row kind 等数据性声明可复用，但新 Journal/Use/Preview/Permit/Owner 具有独立类型和 domain。公共数据字段、布尔、JSON、旧 receipt 均不能生成活 permit。

### D1：新有界 request / dense mask / learner

增加 CellHeadDualActionMaskV1，由实际 d/k 产生；描述全 action 矩阵与 bias 的唯一 canonical 索引顺序，最大65552标量。新 CellHeadDualUpdateRequestV1 使用该 mask 与新 request domain，不走旧 CellUpdatePortV1。Budget 的整数计量结构可以复用，但 steps/payload 用原 dual 的 n²预算加真实两头 retention 和每源保留成本。

CellHeadDualUpdateLearnerV1 借用 parent、真实训练/留出 batch、source 分组、原 plan。仅一次原始 attempt；同请求回放原结果，冲突请求拒绝；fit API、候选 cold decode、冻结通道、每行原正确动作保持、每源 retention 不退化与 aggregate bound 都执行。新 candidate 用 canonical changed scalar indices，completion 根据实际 parent/candidate bytes 重算差异。结果始终 DENY_ALL。

构建/编码成本不藏进 solver；无 row-backed SourceSet 统计伪造。此阶段独立数值资格只证明新 learner，不宣称 ModelUpdate 已接通。

### D2：新的 strict dual journal

将新 profile 放在原 training 模块下，复用原私有 frame_store::Store/Profile 的独占文件、两帧、完整校验、fsync 和独立 AnchorWitnessStore；不另造宽松存储。独立 magic HPTCDS01，所有 owner/frame/admission/complete-use/completion 域包含 strict-dual-source。

新 opaque Preview 从实际 learner 的完整 canonical material 构造；材料含 source spec、每行完整身份/Q24/目标、strict retention 分区、实际 parent/binding/request/numeric plan，含完整行 digest，不含 p² moments。冷解码仅产生可核验的历史数据，不产生 SharedFeatureBatch 或 Permit。

原状态机 Empty→AdmittedUnknown→Completed 保持。所有 source 在 admission 与实际执行前逐一回读，实际 ModelUpdate consumer closure 包住 fit 和完成持久化；原 admission 必须先落盘。AdmittedUnknown 冷恢复不重 fit；完成物只能历史读回，不能作为新权限。

### D3：实际 Memory 行 owner 与新 ModelUpdate

增加独立 CellHeadDualSourceRowsViewV1 / DecodedDualRows / ReplayTarget / ReplayEntry。新 purpose 参数范围域为 hepta.cell-dual-source-rows.target.v1；新 ModelUpdate operation 为 cell.head.fit.budgeted-strict-dual-source.action-only.v1，destination 为 hepta.neuron.cell-head-dual-source-training。作用域承诺全部原 owner、原 grant revision/frontier、完整行覆盖、实际 parent/binding/gens、dense mask、dual profile、预算、material 和原 journal use digest。

继续调用实际原 Memory entry 的 Current、原 registry verify_use/with_verified_use；adapter 只校验不签发。每个含训练或留出行的 grant 独立检查，旧 purpose/lease 即使数值 payload 相同也拒绝。沿用 crate-private additional-current 的模式，但首批不把固定14/2 gen4谱系冒充新高维祖先。

### D4：有意义的 native 集成与负控

冻结合同、源和输入后，通过 just test 实跑：

1. 65维使旧 width gate 明确拒绝、新 profile 同输入可拟合；1024维×6动作使旧 scalar gate 明确不足，新 original owner/journal 真正执行1次 fit。
2. 完整 canonical行内容与实际 owner batch 相符；错行、换标签、换 context、遗漏/额外 grant、错 parent/encoder/generation、训练留出混用均拒绝。
3. 旧 ModelUpdate purpose、错 lease revision/owner/work、新 purpose 撤销或到期都拒绝实际 fit；回调与后验分别保留。
4. 相同 original journal 已 admission/complete 的重复和冷恢复不重 fit；缺 witness/回滚/torn tail/完成物篡改遵循原 store语义。
5. 实际 parent与candidate的完整artifact、changed mask和冻结 readout 复算；每源留出反例即便 aggregate改善也拒绝。
6. 旧 primal64相关原测试保持资格；指定测试后按仓库规则 scoped fix/fmt，等价审查，不为格式化重跑测试。

## 本轮不宣称的闭合

此接缝的完工标准仅是新 highdim dual 在真实 original Replay + 新 ModelUpdate + witnessed strict journal 内完成一次有界更新，产生 DENY_ALL 历史候选。它不自动进入旧 gen4 publication/来源继承，不授予 ParentUse/Evaluation/ModelUse/FinalUse，不证明真实 Qwen teacher质量、泛化、BP总体替代、任意递归、跨机隐私、PoUW或结算。把真实 Qwen冻结行接入这个 new owner 是后续独立资格，不能拿 root 研究 summaryJSON 充当权限。

各阶段分独立 <=500行复杂 review slices；只有完整组合跑过集成才宣称 D1–D4接通。失败编译/数值/权限控制均保留。当前此文是只读设计，尚无新 dual owner 生产改动。
