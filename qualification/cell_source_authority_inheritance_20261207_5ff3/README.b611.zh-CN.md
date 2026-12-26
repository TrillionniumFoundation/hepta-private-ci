# 两个原始来源的 gen3 后代权限继承：原生资格结果

## 结论与精确范围

本轮实际闭合一个限定接缝：从已获 ACK 的 gen2 父模型生成新 gen3 时，继承来源 A 与新训练来源 B 一起进入签名出版物；后续把该 gen3 用作父模型，必须重新取得两个原始 owner 对当前精确 work / consumer / Artifact CURRENT 的专用授权。独立撤销 A 或 B 都在模型回调之前拒绝使用。基线 Artifact 的独立撤销也能拒绝使用。

这不是任意递归训练或 Foundation Model 的完成证明。本轮只覆盖固定人工 baseline gen1 → 实际 gen2 → 两域 gen3 → 受控父模型读取。没有 gen4 fresh fit，没有三来源继承，没有生产采用、独立 Evaluation、PoUW 或结算。试验是同 agent、不同实际 SQLite / authority owner 的集成；不是跨用户或网络分区资格。

这里固定的 14 inputs / 2 actions 是经过精确 payload hash 约束的 authored baseline fixture，不是 CellHeadV1 类型上限。CellHeadV1 的推理类型允许更宽输入和动作；既有 ridge 拟合还有单独的计算预算，不能由推理上限推断训练上限。

## 原始实现与本轮贡献

[输入捕获](evidence/INPUT_CAPTURE.json) 记录：原工作树在本轮开始前已存在 Stage9 未提交候选，本轮于 2026-12-07T08:37:47.409282Z 把 17 个文件逐个 SHA256 冻结到独立 worktree，没有改写原树。原候选没有原生资格结果；不能把后来完成的实验归入它原先已经通过。

本地基准为 d25ad935f56ffb93382ccff594b989ae1bc023da，完整 codex-rs tree 为 2b4cd0193205b45d641b04486210ef27f4a6347a，与已发布 #8098 的 0bf9a080307356a144f07519949a8f167aaf89b6 代码树相同。资格目录与完整仓库 tree 并不相同。

本轮审查继承候选、完成真实 owner / journal 的两源集成夹具和负控、增加 Memory 聚合边界测试、修正测试编译错误与一个观测字段，并保留所有失败和重复成本。没有改动捕获候选的生产授权逻辑；最终生产变化只有仓库要求的格式化。新生产模块均少于 500 行。

## 被验证的数据链

1. 用真实原 owner / journal 完成 A 的第一次训练，取得 gen2 的真实 ACK。
2. 让 A 的原 Replay 与 Memory window 自然过期；再次使用旧 Replay 确实拒绝，没有延长旧 grant。
3. 在新 Prepare / 精确预览工作 / A 的新 ParentUse 与 B 的新 ModelUpdate 下，用真实 strict learner / journal 执行第二次 fit。
4. 私有 seed 必须核对固定无训练 baseline 的确切 bytes、manifest、真实 ACK、当前 Artifact owner 和第一次 strict completion。仅凭修改 generation 或拼接 JSON 不能创建它。
5. gen3 的 descriptor 同时绑定 A 的完整继承来源、B 的真实来源、各自原 owner、baseline / gen2 manifest、parent / candidate artifact 与 binding、完成 work；domain-separated root 和独立 schema marker 进入真实 signed manifest。
6. 发布后丢弃 aggregate completed / published / preview 等易失对象，关闭并重开原 Artifact owner 与原 fresh journal / witness，再从实际原记录和实际子 ACK 重建。Memory owners 保留；这不是完整进程冷恢复。
7. 后续使用 gen3 时，两原 registry 必须各自签发 aggregate ParentUse，purpose 为 cell.head.aggregate-parent-use.v1，destination 为 hepta.neuron.inherited-published-cell-parent.v1。每个 lease 绑定完整 origin、来源索引、原 owner、当前 consumer、精确 successor work 和 Artifact CURRENT。
8. 实际持有两个 Current mutex、两个 SQLite metadata writer，使用相同排序、共享内容与时间预算。进入前核验、进入后各 owner / Current / metadata / Artifact 的核验独立保留，回调已产生的结果不能被后验错误抹掉。

核心代码在 source/ 或封包的 final-source/ 中：

| 代码 | 责任 |
|---|---|
| codex-rs/hepta-agentd/src/cell_head_source_authority_seed.rs | 固定无训练起点与第一次 completion 的私有 seed。 |
| codex-rs/hepta-agentd/src/cell_head_source_authority.rs | 精确两来源描述、真实完成与签名出版物绑定。 |
| codex-rs/hepta-agentd/src/cell_head_source_authority_consumer.rs | 原 journal / ACK 恢复、当前 Artifact 检查、父模型回调。 |
| codex-rs/hepta-agentd/src/cognitive_current_cut_aggregate.rs | 新 purpose 的原 owner leases 与精确工作绑定。 |
| codex-rs/hepta-agentd/src/cognitive_current_cut_aggregate_entry.rs | 同时持有两原 Current / metadata owner、进入与后验结果。 |
| codex-rs/hepta-memory/src/shared_experience_origins.rs | 确定锁顺序、共享预算、来源策略当前性、保留回调结果。 |

Memory 辅助层可以有界检查多条 metadata origin，不意味着 Agentd 模型谱系已支持任意来源数；当前模型层严格固定两个域和 gen3。

## 实际运行与全部成本

所有测试均经仓库 just test / nextest。没有直接运行 cargo test，也没有失败后偷偷删除记录。生产 cargo check --locked --offline 通过；第一次测试编译失败只发生在新测试辅助代码。

| Gate | 实际结果 | Nextest 身份 / 运行范围 |
|---|---|---|
| production check | exit 0，138.665 秒 wall（含构建） | check-attempt01 |
| test-attempt01 / Memory | 12 passed，306 skipped；0.790 秒测试时间 | 792c071d-009f-40ae-a6ff-774fc481b08b；选择器包含新增聚合测试及两个既有 H7 mixed 测试。 |
| test-attempt01 / native | 编译失败，0 测试进入，0 fits / 0 publication requests | 新 helper 的额外 ?、对未实现 Serialize 的请求类型序列化、错误 CURRENT 参数类型；保留完整 stderr。 |
| test-attempt02 / native | 3 passed，0 skipped；61.514 秒测试时间 | 39bc7d01-7089-4daa-a9e2-236d879ba9ba；原 Stage8 回归与 A / B 独立撤销。 |
| test-attempt03 / native | 3 passed，0 skipped；76.062 秒测试时间 | eabcde2d-1d7e-47dd-b81a-1654768e88e9；A / B / baseline Artifact 三个独立谱系，加错误 first completion 与缺失实际 child ACK 负控。 |
| test-attempt04 / native | 1 passed，2 skipped；35.613 秒测试时间，42.892 秒含构建 wall | d122ce82-6235-45e0-952e-15ae3772bced；只重跑修正观测字段的 baseline Artifact 独立撤销。 |
| just fix / just fmt | 均 exit 0 | 分别 87.423 / 0.888 秒 wall；限定修改范围，格式工具影响的两个无关既有文件已恢复。 |

三次成功 native 运行合计 **14 次实际 fit、21 次实际 publication requests、0 provider calls**。这是七条独立建立的人工集成谱系，包含原 Stage8 回归与观测修正所付出的重复工作；不能当作 14 个独立任务的泛化实验，也没有据此主张吞吐或训练速度。

测试次序与每次源码 identity 在各 attempt 的 SOURCE_FREEZE.json / source/ 中。生产源码在各次 helper 修正中不变，测试辅助代码有明确变化；不能把所有 gate 写成在同一个未变化的测试树上一次性执行。

## 关键负控的真实观察

| 控制 | 实际观察 |
|---|---|
| 旧 A Replay 自然过期 | shared use unavailable；Memory window 也已过期；回调未进入。 |
| 改动固定 baseline、缺 baseline ACK、错误 first completion | seed 创建拒绝。错误 first completion 为 Source(ContextMismatch)。 |
| 缺真实 child ACK | original publication has no durable acknowledgement；没有恢复 published 值。 |
| 普通 B-only 恢复实际 tagged child ACK | original publication manifest or payload；不能把已签两源模型降格为普通单源发布。 |
| 只有 A 或只有 B 的新授权 | LeaseNotFound；回调未进入。 |
| 用 ModelUpdate 冒充 aggregate ParentUse | BindingMismatch；回调未进入。 |
| 错 work、CURRENT、consumer、替换原 owner、删减或调换来源域 | 对应真实 typed 边界拒绝；各负控保存具体 error 与 callback_entered。 |
| 回调内撤销 A 的 aggregate lease | 原结果 Ok(23) 保留；A 后验 Authority(RevisionMismatch)，B 仍 Ok；Current、metadata、release 后验分别保留。 |
| 干净谱系独立撤销 A 的来源策略 | Memory(AccessDenied("derived origin policy revoked or changed"))；回调未进入，B Current 保持不变。 |
| 干净谱系独立撤销 B 的来源策略 | 同类真实 Memory 拒绝；回调未进入，A Current 保持不变。 |
| 来源策略都有效，单独撤销 baseline Artifact dataset | metadata 回调进入；Artifact 的 Manifest(WithdrawnDataset) 拒绝，模型 parent 回调未进入。 |

原始 JSON 是观测记录，不是权限。真实进入依赖私有类型、实际原 registry verifier、当前 owner / metadata 和真实 ACK；不能从 summary 的 true 字段构造授权。

## 观测纠错与风格审查

test-attempt03 新增 Artifact 负控后，旧摘要字段 aggregate_callback_after_revoke=false 不适用该案例：两个来源合法，所以 metadata 回调应进入，而模型父读取被 Artifact 撤销拒绝。底层 boundary 文件一直记录 callback_entered=true，断言也检查真实 Artifact 拒绝，生产行为正确。

[OBSERVABILITY_CORRECTION.json](evidence/OBSERVABILITY_CORRECTION.json) 保留原字段、实际观察和原因。辅助代码改为 metadata_callback_after_veto 与 model_parent_callback_after_veto 两个字段，test-attempt04 实际重跑整条新谱系确认 true / false。原始 attempt03 记录没有覆盖。

遵守 AGENTS 的顺序，全部测试完成后再 just fix 和 just fmt，此后没有重跑测试。为确定交付源码没有未测逻辑变化，把冻结的 21 个 pre-style Rust 文件副本用同一仓库 rustfmt 参数转换，全部逐字节等于最终源码；两份合同文档不变。[style-review01/RESULT.json](evidence/style-review01/RESULT.json) 记录每个 tested/final SHA256。这个操作是源码变换审查，不是新的测试通过声明。

## 保留内容与未闭合目标

完整 archive 保存输入候选、协议、每次冻结源码、每次构建 / 测试 / 风格原始日志、真实人工 DB / journal / witness / ACK / signed CURRENT / 模型 bytes、所有正负控以及最终源码和差异。只保存人工测试材料和公开验签材料；签名私钥由夹具在内存中生成，不进入封包。依赖缓存、构建目录与可重建的大型测试二进制不进入 archive，构建命令与 exact source identity 保留。

当前仍未闭合：

- A+B 的 gen3 与真实新来源 C 继续执行 gen4 fresh fit；之后每次使用必须重新取得 A/B/C 的当前权利。
- 一般递归谱系、任意模型起点、任意来源数与来源合并/去重语义。
- 真正跨用户、跨主机、崩溃与网络分区下的授权持有和恢复。
- 独立 Evaluation-purpose 的留出标签访问与一次性评分。
- 生产 routing/adoption、模型撤销后的缓存与已衍生状态治理、经济结算与 PoUW。
- 多任务质量、最佳单源/ensemble 比较、实际 Foundation Model 学习能力。

该资格证明的是特定两来源数据链不会在现有接口上悄悄遗失 A。源码中的固定 generation 与私有 seed 边界使扩展范围显式可审，不能把它外推为所有 blocker 已闭合。
