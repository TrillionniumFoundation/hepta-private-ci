# 向量读出接入 ordinary Agentd：剩余接口的定点核验

2026-12-25。这里只讨论本轮 `readout.hepta` / `readout_signed.hepta` 的实际接线；没有修改 Rust，也没有重跑上游 gate。
核读固定到 typed-owner `f42e3301166abb982cf98653c71f2cee1fd436d9`、MEM-nextuse `77db76adc3fde321d5b21cd4d3daac2f619e5225`、robust-credit `546cc15113cb397f4d9748a27e31d845997fd268`。

## 结论：先组合已有接口，再加入明确的 affine profile

**剩余工作不是把 Python 的 `.so` 调用换到 Rust 里。** 现有参数 Reader 固定解码四投影序列头，宿主模型身份也明确写着 scalar、score-only；真实后端先计算一个分数，再写入唯一 `drive_index`。
新的矩阵权重、head 次序、输入变换和输出单位必须成为不同的模型 profile，继续沿原参数 owner、普通任务授权、WAL 与 readback 路径执行。

**三条分支不是一个累积版本。** `git ls-tree -r --name-only` 与不做 rename 检测的树差异确认：robust-credit 没有 MEM-nextuse 的 `cell_parameter_reader.rs`、`cell_parameter_next_use.rs`、`sequence_parameter_reader_v1.rs`、`agentd_sequence_cell_v1.rs`、`intelligence_canonical_cell_v3.rs`；它增加了独立的普通 Agentd 学习入口和 CJ06。
因此“next-use 已成功”与“CJ06/普通学习已成功”不能相加为同一条真实运行链已经成功。以下表格保留各自 commit 的适用范围。

## 已有调用链与最小接缝

| 接口 | 已核源码与行为 | 对新向量头的实际约束 |
|---|---|---|
| 原始参数、版本与 lineage | [MEM：cell_parameter_bundle.rs][bundle] 的 `CellIdentityV1` / `CellParameterBundleV1`（170–199）；[cell_parameter_reader.rs][parameters] 的 `load_with_read_owners`、`head_bytes`、`require_current`（170–250）保留原 parameter/CAS owner、完整三组件内容与原时钟 | 从 `head_bytes()` 解码真实 CAS head；不能把训练脚本内存中的矩阵直接当被选参数。generation、bundle/manifest、predecessor 与 CURRENT 继续由原 owner 核验 |
| 模型布局 | [parameters][parameters] 的 `AgentdSequenceParameterLayoutV1::composition_digest`（55–113）固定四个投影、一个 bias、scalar-axis、zero-prediction；[sequence_parameter_reader_v1.rs][prepared] 的 `bind_parameters`（128–196）重建布局并逐项比较 runtime/source | h×(d+1) affine 不是旧 4d+1 序列头。必须新布局标识与摘要；不能沿用旧 composition/head/runtime digest |
| 实际执行 | [cell_sequence_reader_v1.rs][reader] 的 `CellSequenceBackendV1::execute_feature`（276–315）调用 scalar Reader，然后 `drive[drive_index] = score`；[sequence_reader_provider_v1.rs][provider] 的 `SequenceReaderBackend::execute_feature`（250–299）只传一个 head 给 `evaluate_sequence_heads_v3` | 新执行变体应放在既有 `NeuronFeatureBackendV2` 后端边界；记录真实一次批调用成本，再形成逐请求的既有 receipt。不能把单个标量重贴为多个已计算 head |
| 可执行身份 | [sequence_reader_runtime_v1.rs][runtime] 的 `bootstrap`（53–114）核 `/proc/self/exe`，摘要写明 `scalar,score-only,no-encoder,no-gpu;vector-cap=512` | 动态 HIA image、compiler/profile、导出名、输出解释必须纳入被选 runtime；仅改变 `.so` 路径而保留旧身份不成立 |
| next-use | [cell_parameter_next_use.rs][nextuse] 的 `selection_id_for`（37–65）、`bind`（67–95）、`require_current`（116–153）绑定原/目标 scope、完整 definition、bundle/head 与独立选择 | 仍限同 principal/agent/cell、不同 run。保留 origin 与目标的独立 RunStart，不能用新任务创建的 parameter owner 冒充原 owner 恢复 |
| 普通任务执行与恢复 | [agentd_sequence_cell_v1.rs][stage] 的 `new`（94–126）核单槽 population、definition、source、runtime；`complete_in_worker`（199–299）做原 owner refresh、dispatch、pending/uncertain readback，评分前再次 refresh | 不新造调度或重试框架；将新数值 profile 接入此生命周期。源已撤回时仍可保留历史 ACK，但不能拿过期参数继续评分 |

其中 [cell_sequence_bridge_v1.rs][bridge] 的 `dispatch_prepared_cell`（80–150）次序是：核 opaque preparation → freeze plan → 核原普通 Assigned owner/无既往 attempt → 写 Cell pending → 原 Start/FinalUse 边界 → 数值计算 → 记录原队列样本 → 原 readback/commit。
`recover_cell_step`（158–181）只回查，不重算。集成验收应观察这个次序，不能仅检验数值相等。

## 两个可复现的数值接口不兼容

1. **输入范围不同。** 旧 [ImmutableFeatureSequenceV3][sequence] 允许每坐标 ±8Q（23、143–148）；新 HIA 要求 ±Q。第一版可以只接收原本满足新范围的来源并明确拒绝其余值。若要归一化，必须固定变换及 digest，改变有效模型定义；不能静默 clip。
2. **signed 输出范围不同。** 新 signed affine 可达 ±8(d+1)Q，即 d=64 时 ±520Q；旧 [neuron_feature.rs][wire] 的 `H=8Q`（15–17），`validate_observation`（315–334）拒绝超出 ±8Q 的 drive/prediction。完整 signed 域直接进入旧 receipt 会得到 `OutputLimit`，不是 HIA 算术失败。概率 profile 的 [0,Q] 不触发此范围问题，但仍有布局/身份问题。

可以在旧 wire 上先做一个保守的 signed 子 profile：对每个 head 要求 `abs(bias_q24)+sum(abs(weight_q24)) <= 8Q`，并要求实际输入每维在 ±Q。
于是未量化输出必在 ±8Q；端点是整数 Q24，ties-to-even 不会把它推出该范围。这是可机械验证的充分条件，**不是全域 signed profile 已兼容的证明**。需要更大值域时，另行版本化 receipt、状态和单位合同，不能直接放宽旧常量。

## encoder、时间与掩码不能在打包时消失

[sequence][sequence] 的 `build`（116–204）把完整 identity、数值、shape、mask、坐标放入内容摘要；masked row 要求零值/零坐标，时间模态要求有效行时刻非递减。
[SequenceHeadBindingV3][sequence_model]（38–48、225–237）固定 encoder/tokenizer/normalizer/quantization/preprocessing/adapter 和 modality。
当前序列运算的 causal 模式只使用本行及前行，跳过 masked rows（`score_head`，341–403）。

新 HIA ABI 只有数值矩阵，没有 mask、timestamp 或来源字段；这不是遗漏的授权功能，而是必须由宿主保留的输入契约。
宿主须先固定“一个已允许读取的 feature window 如何变成一行”，其有效时间与缺失策略进入 source/preprocess identity。不能把填充零解释成有效观测，也不能把未来行从另一窗口拼进来。
`rows` 的 1,024 个数值样本不等于一个 Cell 的时间历史：原 Reader wire 全部 feature 数仍最多 512（provider 103；wire 278–285）。跨任务批处理须保留每行的 scope/request/generation，不能拼成一个旧 request 绕过边界。

## 七角色的 owner 与 CJ06

- [typed-owner 的 CellDefinitionV1][typed]（50–60）是 `K: CellKernelV1`，带 cell_id、bundle、state schema、runtime 和 native；它没有自动按七谱系分派。[CellDefinitionV2 / CellCapabilityProfileV1][roles] 则是另一个语义层，含 role、owner_module、schema 与 objective。`heads=7` 不会建立七个合法 owner。
- 第一片应固定为**一个 Cell owner 的多个读出坐标**；每个 head 的输出坐标及单位属于该 owner 的明确 schema。跨七角色共享一次计算时，仍要逐角色保留自己的参数选择、scope、generation 和提交语义，不能把共同 feature buffer 当共同写权限。
- MEM-nextuse 的 [AgentdSequenceCellStageV1][stage] 仍持有默认 Sparse `CellPopulationRunV1`，`new` 要求一个 version-vector 项（44–74、113–126）；[AgentdCanonicalCellStageV3][canonical] 只有 Single 与固定 SparseMem 变体（51–61）。它不是 Temporal/CJ06 的 generic ordinary stage。
- robust-credit 的 [open_temporal_memory][cj06]（21–70）构造固定 Temporal+MEM 的 CJ06；两个分区须同 principal/agent/run、不同 cell。`witnessed_temporal_mem_pair` / `require_temporal_mem_current`（76–121）验证同一见证头；两步仍分别 commit。
- [witnessed_temporal_mem_uses][use_history]（104–273）按原 journal 重放实际被消费的两张来源回执、45-byte observation、admission 和 decision；其 encoder identity 必须匹配既有 `CellTemporalMemEncoderV1`。把矩阵输入直接替换那 45 字节会破坏原历史证明。完整 affine-CJ06 接线要提供明确的新 encoder/profile，并保留旧恢复路径。
- robust-credit 的 [ordinary learning][learning_doc] 已在受控宿主完成来源、训练、选择和下一任务，但 [learning_fit.rs][learning_fit] 的 HIA socket（41–61）只接两项 Q32 分数并返回严格比较；实际所选头仍通过 `LoadedTabularOperatorV1::from_pinned_payload`（218–247）读取。这个测试端口不能被当作矩阵参数推理的已有生产入口。

## 建议立即实现的一个小改动

在现有 `hepta-infer-worker-host` 内新增一个**affine 参数 profile 解码与准入模块**，不建立另一套 owner/runtime。第一片限制单 owner、单 feature-window，可多输出坐标；保留旧 sequence profile 完全不变。

- 输入直接来自 `AgentdCellParameterReaderV1::head_bytes()`，校验既有 CAS content pin；明确版本、d/h、bias 位置、Q24 编码、probability/signed 标识、head→输出坐标与单位。exact length、末坐标、参数界先校验。
- 根据实际解码对象重建新的 composition digest，包含原 bundle 三组件 refs、所有六个 source encoding digest、output/state schema、HIA image/export/profile 身份；不接受调用者单独提交一个“已核 digest”。
- 第一片保留 V1 receipt 范围：输入域外拒绝；signed head 采用上述 L1 充分条件，不静默缩放或截断。之后从既有 `SequenceReaderProviderV1` 增加明确的 affine 后端变体，复用普通执行边界与 readback。
- 小模块的直接验收是：原 owner 的真实 head 能解码；仅翻转最后一个参数、shape、head 顺序、profile、单位、normalizer 或 image 任一项，都在原 admission 之前拒绝。另测签名有效但参数 CURRENT 已推进、原 next-use 选择过期时拒绝新的数值计算。

这片修改能关闭“矩阵参数没有可被现有 owner 验证的模型身份”这一真实缺口；**单独完成它仍不等于 ordinary dispatch、七 owner 批处理或 CJ06 已接通**。后续联合验收应在同一个组合 commit 中观察：任务 A 实际选中 affine 参数 → 独立任务 B 以原 next-use 消费 → 中断后仅 readback → 逐角色版本核对 → CJ06 历史使用可重建。

## 本轮 signed 增量的独立小审查

已逐块核读 `readout_signed.hepta`、`signed_adapter.py`、`build_signed.py`、`test_signed.py` 及复用的 `adapter.py`；本节是独立静态审查，不把根代理已运行的 8 项测试写成本代理再执行。
未发现阻断数值或 ABI 的错误：负值先取绝对值后 ties-to-even 再恢复符号；合法域使 `|acc| <= 520Q² < 2^58`，不会触发 i64 最小值取反；u64 wrap 与 `<q` 解包保留二补码；全参数/输入检查在所有 store 之前；继承 adapter 继续检查来源、guard、拒绝原子性和尾部。
export 明确为 `readout_signed`，构建固定编译器与 1 MiB wrapper，输出没有概率裁剪。真正的后续阻断是上文已定位的旧 ±8Q wire 与模型/source 身份；不能据 standalone 测试通过宣称它已兼容 ordinary Agentd。

[bundle]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/77db76adc3fde321d5b21cd4d3daac2f619e5225/codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle.rs
[parameters]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/77db76adc3fde321d5b21cd4d3daac2f619e5225/codex-rs/hepta-agentd/src/cell_parameter_reader.rs
[prepared]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/77db76adc3fde321d5b21cd4d3daac2f619e5225/codex-rs/hepta-infer-worker-host/src/sequence_parameter_reader_v1.rs
[reader]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/77db76adc3fde321d5b21cd4d3daac2f619e5225/codex-rs/hepta-infer-worker-host/src/cell_sequence_reader_v1.rs
[provider]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/77db76adc3fde321d5b21cd4d3daac2f619e5225/codex-rs/hepta-infer-worker-host/src/sequence_reader_provider_v1.rs
[runtime]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/77db76adc3fde321d5b21cd4d3daac2f619e5225/codex-rs/hepta-infer-worker-host/src/sequence_reader_runtime_v1.rs
[nextuse]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/77db76adc3fde321d5b21cd4d3daac2f619e5225/codex-rs/hepta-agentd/src/cell_parameter_next_use.rs
[stage]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/77db76adc3fde321d5b21cd4d3daac2f619e5225/codex-rs/hepta-infer-worker-host/src/agentd_sequence_cell_v1.rs
[bridge]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/77db76adc3fde321d5b21cd4d3daac2f619e5225/codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs
[wire]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/77db76adc3fde321d5b21cd4d3daac2f619e5225/codex-rs/hepta-infer-core/src/neuron_feature.rs
[sequence]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/77db76adc3fde321d5b21cd4d3daac2f619e5225/codex-rs/hepta-infer-core/src/sequence_feature_v3.rs
[sequence_model]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/77db76adc3fde321d5b21cd4d3daac2f619e5225/codex-rs/hepta-infer-worker-host/src/model_worker_sequence_v3.rs
[typed]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f42e3301166abb982cf98653c71f2cee1fd436d9/codex-rs/hepta-neuron/src/cell_types.rs
[roles]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f42e3301166abb982cf98653c71f2cee1fd436d9/codex-rs/hepta-types/src/cell_role.rs
[canonical]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/77db76adc3fde321d5b21cd4d3daac2f619e5225/codex-rs/hepta-agentd/src/intelligence_canonical_cell_v3.rs
[cj06]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/546cc15113cb397f4d9748a27e31d845997fd268/codex-rs/hepta-neuron/src/cell_temporal_memory.rs
[use_history]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/546cc15113cb397f4d9748a27e31d845997fd268/codex-rs/hepta-neuron/src/cell_temporal_use_history.rs
[learning_doc]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/546cc15113cb397f4d9748a27e31d845997fd268/research/seven_cell_robust_credit/AGENTD.md
[learning_fit]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/546cc15113cb397f4d9748a27e31d845997fd268/codex-rs/hepta-agentd/tests/support/learning_fit.rs
