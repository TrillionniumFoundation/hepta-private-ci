# §9A published-parent 与新行编译器独立静态复核

审阅人：joint_review。范围：功能正确性、来源与所有者合同。此复核没有执行编译、测试或训练，没有修改被审源码，也没有将 §9A 代码加入正在验收的 Linux ee850c3f 组合树。下述 SHA 是阅读时的冻结文本身份，格式化后的身份须由实施者重新封存。

## 结论

未在本次阅读范围发现阻断 §9A 所声明能力的实质问题。实现提供的是“真实当前 published g2 父模型 + 原始来源复验 + 新唯一 Decision 行的有界编译预览”，不提供 installed 证明，不开放 g3 fit，不扩大既有 Replay 授予范围。它是原多代审计 §9A 的有限实施步骤，不能据此将多代在线训练、运行时安装或闭环收益验收标为完成。

## 审阅源码与身份

| 文件 | 字节 | SHA256 |
|---|---:|---|
| shared_ridge_parent.rs | 5113 | b8a0c9a38a01336e11345918fe6f7ce42959306a748bda1092d7324ca9c6f70b |
| shared_ridge_continuation_sources.rs | 13028 | d70cd271c1105a41f9b4790922d23480f13208a4dccd8a7874435c6fdb271a01 |
| shared_ridge_rows.rs | 7580 | f3e2ce7fe000a7e26b7e7b3a2da27fff4877d48eb98aa36e865bf7c2833059bc |
| shared_ridge_parent.rs | 13586 | 54131ec0c706943452c0603930d9c9a4a1b7db77cd92103e399fcacb742db3dd |
| shared_ridge_parent_fixture.rs | 7604 | 462a6c0bd7f664b12c5277059ee8c431634c4c392e37cd3267af8566f0a92caf |

实施树：/private/tmp/hepta-published-parent-d01ae8c518bc/source。
同时阅读 shared_ridge_source.rs、shared_ridge_cell.rs、shared_ridge_publication.rs，以及 LedgerWriter 新增的只读 binding_digest getter 与实际 durable backend binding 调用。原 V1 行编译器取自已逐项核验的 ee850c3f 组合树，shared_ridge_source.rs SHA 为 13b52a1dc4cdf9f6d708f398f24065e79080a4c20215e9ddd5b75a41a23e943a。

## 关键合同核查

1. **真实父值与发布边界。** read_current_published_ridge_parent 调用既有 load_ridge，读取真实 artifact owner 与文件，继承原初始父校验、行/来源/Cell 绑定和当前来源检查，再通过 with_head 复制实际数值头。它不是从 ACK 或传入 manifest 单独铸造能力。保留的 opaque loaded 值和 actual head 均非外部可造字段。旧 fit_ridge 对 generation 1、零 prior、无数据来源 genesis 的限制保持，测试源码明确以 trained parent 重新 fit 仍拒绝。

2. **same-owner 边界。** RidgeLedgerIdentityV2 使用真实 durable storage binding、activated trust scope 和 distribution，而非调用者布尔值。继续编译和复验均检查该身份。行索引进一步绑定父 principal、feature/action schema、Memory consumer 与 Cell。LedgerWriter getter 仅返回现有 backend.binding()，不增加写入或授权。

3. **原授予目标不变。** 新 batch 仍通过旧 prepare_ridge，使用父的原 profile，执行原 Replay parameter_scope 精确相等、真实 Memory 当前内容/授予、真实 Ledger dataset、Generator relation 检查。代码注释准确说明它不将 V1 grant 扩展为 descendant-training permission。新 statistics 的 generation/current prior 只构成 moving-prior 输入预览；没有 fit、publish 或 install 消费入口。

4. **Decision 级去重。** 去重键是同一实际 Ledger 范围内的 record_id + event_digest。相同成员且数值相同只计一次；相同成员但数值不同拒绝整批；不同真实 Decisions 即便数值完全一样仍保留不同 sample_id。重新冻结 snapshot、复制 Memory wrapper 或续授不改变已有成员身份。来源集合保留每个相对历史父提供新成员的 wrapper，故重复新行也不会因为批次顺序改变其来源闭包。

5. **旧来源不能由新包装替换。** Parent 的原 source 始终在闭包内，旧 manifest 全部 source_dataset_digests 进入依赖并集；每次编译先后检查父，逐批检查新来源，末尾重查观察到的新来源与父。续验检查全部保留来源。新 wrapper 不能洗掉旧撤回来源。仅包含旧成员的额外 wrapper 在当前调用仍复验；由于 NoUpdate 不建立新训练产物，不将它错误计作新训练依赖。

6. **一次失败关闭。** prepare 在任何 await/输入校验前 take parent.loaded；revalidate 先 take closure 再 take loaded。错误路径不会恢复这些消费者，后续使用明确拒绝。成功路径才回存。公开 summary 是历史诊断元数据，不是可再授权能力。

7. **有界输入与 NoUpdate。** 最大批次数、单批记录、聚合字节/行及最终 64 个依赖均明确拒绝超限。聚合输入行限先于去重，是资源限制。空增量返回 NoUpdate，不创建空 statistics、generation 或发布。非空 delta 使用实际当前父 prior，不能与 fixed-anchor 累积 ridge 混称。

## V1 行编译提取核验

独立取得原 ee850c3f 的完整 compile_rows 函数。将新函数的五处明确结构变化反向还原：可见性、返回结构、附加 member 元数据、通过 training_row 复制数值的中间向量、返回包装。还原后与原函数 **逐字节相等**，不只是空白归一化相等。new training_row 将原 sample_id/features_q24/targets_q24 原值复制到既有类型。此项支持“原 schema、样本顺序、数值目标、statistics 与 row-manifest 生成语义保持”的静态判断；不替代实际回归。

详细反向还原项保存在 ROW_COMPILER_EXTRACTION_CHECK.json。未改原源码，也未执行编译器。

## 已阅读的测试覆盖与边界

阅读八项新父测试及其真实-owner fixture。覆盖真实 payload 与缺失 ancestry 拒绝、旧 fit 仍关闭、重叠 snapshot/续授 NoUpdate、等值独立 Decisions、批次顺序规范化、同成员冲突和消费者关闭、原 Memory/Outcome correction/unlearning/artifact source withdrawal 传播、祖先 expiry、不同 durable Ledger binding、精确 64 源边界。fixture 真实重开 Memory/Ledger/artifact owner，但这是同一测试进程内重开，不应写成这些新测试完成跨进程安装验证。

新来源的 Memory 撤回在 prepared 复验后失败并永久关闭有专门路径。原来源的 Ledger correction/unlearning 有专门路径。当前阅读的这组测试未单独注入“仅新来源 Ledger correction/unlearning”的额外情景；代码共用原 revalidate_ridge_source 路径，静态未见不同处理，故这是可记录的覆盖边界，不是已发现的生产缺陷。

artifact 情景安装真实 dataset withdrawal frontier；没有伪称提交独立 registry Revoke。祖先过期与 child manifest 尚未过期区分正确。授予的实际 Memory 时间与 Ledger fixture 固定 now 各遵循既有接口；本复核未宣称得到跨存储原子性或部署时钟证据。

## 仍未闭合的能力

- CurrentPublishedRidgeParent 不等于 installed parent；真实 runtime adapter、当前安装槽位/资源/版本读取仍需要后续实现。
- 当前只接受既有 V1 g1 dataset-independent genesis → g2 产物，不接受任意深度已训练祖先。
- 编译结果没有 descendant grant、fit、publish 或 install 入口；不能将数值预览解释为已经完成多代训练。
- 两轮直接所有者复验和固定 now 不提供跨存储原子 fence。未来有副作用的 runtime 消费仍需其自身当前时钟、来源撤回与安装合同。
- 此静审不报告测试通过数。正式 gate、fix/fmt 与最终文件身份由 source_checkpoint/root 的实际运行单独给出。
