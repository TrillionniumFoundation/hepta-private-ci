# Native 真实 Q24 数值生产与 FinalUse 原日志持久化候选

## 交付与当前状态

固定父是 TrillionniumFoundation/hepta-private-ci 的 `7e2a6b898b55eaf77a1cf73427f97c5a07122700`。该父已包含上一轮每步 Native/Cell 绑定。SOURCE_MAP.json 给出 18 个目标、9 个完整父与 9 个已核不存在的新路径；9 个修改的 27 个 hunk 已逐字正反重构。新增与删除总计 +1615/−12（包括测试），大父文件保留完整后继，但发表应按实际差量分组。

本包只交源、精确差分与有限验证方案。没有 H、Cargo、AST/import、模型执行、下载、宿主文件写入或 ref/commit/tree 操作。所有候选/支持件只生成 immutable Git blobs 并完整读回；实际编译、12 个新用例、原 8 个 Native 用例均未因此取得通过结果。它不并入旧 worker 的 40/10，也不改变任何 v14/v15 冻结源、输出或预算。

## 1. 使用的现存计算核

实际 encoder 是原 `model_worker_stem_v4.rs` 的 `FrozenQ24ProjectionStemV4`；本次只把原 `encode` 改为 crate 内可见，函数体逐字不变。它确实做整数矩阵乘加、Q24 ties-even 舍入、原偏置和钳位，返回一个不可变 FeatureSequence。没有以摘要或常量替代该前向。

实际 action-value 计算调用原 `model_worker_sequence_v3.rs` 的 `evaluate_sequence_heads_v3`。该核对每个明确的候选 head 计算 query/key/value/local 四投影、原注意力关系及最终 Q24 分数。权重为不可变原类型；本适配器不在推理途中更新权重，也不调用生成后端来假造分数。

两者是仓内固定有界 CPU 数值原型。模型摘要绑定模型内容，不证明训练质量、语义表示充分性、已签名来源或 Transformer/多模态等价。部署还必须提供实际选择的权重/来源、原 Cell/Reader owner 端口与原授权。

## 2. 完整当前 query 到固定形状序列

`NativeProjectionEncoderV1::new(source_rows, input_width, output_width, weights_q24, bias_q24)` 在生成循环前固定形状和权重。约束为：
- 1 ≤ source_rows ≤ 256；原 Stem 仍检查每个宽度与参数范围；
- source_rows × input_width ≤ 65536；
- source_rows × output_width ≤ 512；
- 当前完整 query 非空，长度不超过上述固定输入容量；拒绝超限，不截断。

query 来自原 `NativeGenerationStepQueryV1`，包含完整当前 profile/action catalog、决策前状态、剩余 modeled units、generation、request、task、previous output 和实际 prompt。它已由原逐步循环在真实输出后重新构造；本适配器不读 target/label，也不按任务 ID 查模型数值。

令完整字节长 L、固定输入宽 d，active_rows = ceil(L/d)。第 j 个 UTF-8 原字节 b 映为 b·2^16，恰是 b/256 的 Q24；末个有效行零补齐，余下固定行全部为 0 且 mask=0，所有坐标是该固定 Text profile 声明的零坐标。没有将 padding 当额外有效观测。固定总行数保证 Cell definition 的 input_feature_dimension 在后续 query 长度变化时仍不变。

必须区分三个身份：
1. 原 query 完整 JSON UTF-8 字节的 SHA；
2. 原 `canonical_stem_source_digest_v4` 对完整 source_bytes、长度、输入形状、Q24 rows、mask、coordinates 的摘要；
3. 原不可变输出序列的 identity/content digest 与 HCSQ0001 字节身份。

第二项写入序列的 input_digest，第一项保存在私有 `NativeEncodedQueryV1` 中。二者不能互换。私有证明还保存完整原 query bytes，因此后续验证同时比较原 bytes 和各原摘要。只有执行原实际 Stem 才能构造该证明。projection profile 一旦启用，旧公开 evaluate_current 入口不能靠自填相同摘要绕过这份证明。

模板中的 principal/purpose/scope/generation/authority/preprocessor 仍由原 host 提供；本 adapter 只填明确的 encoder/tokenizer/normalizer/quantization/preprocessing/adapter 字段。本次没有证明这些外部选择来自部署凭据。

## 3. 明确 action catalog 与 NDU 单位

`NativeProjectionConsequenceModelV1` 的每个 head.cell_id 明确映射一个 Native candidate ID，另有真实 abstain head。当前 query 的全部 catalog 都必须有 head，包括不 eligible 的动作；任一缺失即失败。不能把 Cell.selected_candidate 数值或字符串直接解释成 Native action。

支持一个明确 maximize utility axis、一个明确 modeled-units resource axis、一个 required organ，无 risk axes。模型身份同时绑定全部 head 摘要、候选 ID、器官、轴、registry、normalization 及声明 uncertainty scale。policy 必须固定同一 consequence_model_digest。

实际 Q24 分数 s 转成 Q32 raw=256s，是精确整数换标度；动作单位 u 转为 u·2^32，并先检查 signed i64 容量。资源轴来自原 catalog 的 cost_units，语义是原 DP 的预算单位，不能称真实 MAC/时延/显存/账单。uncertainty 是外部明示的正尺度，不是统计误差上界。全部 contribution 携带同一当前 objective/generation，沿原 evaluator 的完整器官/轴/可行性/abstain 检查。

重要边界：当前 evaluate_current 只验证原 DP 已选择 action 在本次 NDU evaluated 集且不在 rejected 集。它允许另一可行 action，并不强制 advisory 或 NDU 最优。本包保留这一语义；真实模型分数尚未反馈原 DP 的 continuation recursion。因此不能称实现了动态 NDU 最大化。

## 4. Concrete provider 与原 owner 的边界

`NativeProjectionStepProviderV1<H>` 实现原 `NativeGenerationStepProviderV1`，H 实现以下最小部署端口：

```rust
source_frame(policy, query, use_at)
    -> Future<Result<NativeProjectionSourceFrameV1>>;
dispatch_and_read(policy, query, use_at, &NativeEncodedQueryV1)
    -> Future<Result<NativeProjectionCellReadbackV1<W>>>;
```

source_frame 给原 source frontier 与有效期限。dispatch_and_read 必须调用现存 SequenceReaderProviderV1 / CellSequenceReaderV1 / SequenceReaderHostV2::dispatch_prepared_cell，以及原 grants、reservation 和 witnessed Cell journal。返回类型的字段私有；唯一构造函数重新从原 CellOwnerJournalReadbackV1 读取并核真实输入、当前 definition/scope、完整 sequence identity、content digest 和期限。没有新物理 owner、签名器或复制的 Agentd receipt。

Admission/LocalSeal 释放上个 provider shared lease，先实际 encode/head 计算，再让原 Cell 执行并读取。FinalUse 保持同一 query、模型和 Cell observation/shared lease，只在新 owner-bound use objective 下重做原 NDU evaluator，不再执行 encoder/head。原 Gate 在真实发送前重新核当前 readback、query、owner record、原 FinalUse binding 和期限。缺 provider、缺 admission、陈旧 query/Cell 或模型不匹配均显式失败。

同一 provider 被可变借用贯穿每步。已有 Gate 还持有其自己的 shared Cell lease；不能靠 release_current 让正在使用的旧 Gate 失去原锁。真正更新 continuation state 的仍是原 Native 生成完成/观察路径；数值 receipt、Cell receipt、reserve、planned selection 都不等于生成 output。

## 5. FinalUse 完整数值写入原日志

新增事件写到原 DurableInferenceControl 的同一文件、同一锁、同一 append/flush/sync_all/poison 逻辑。没有第二个 owner 或旁路 completion。事件仅在原 Native record 为 Dispatching、尚无 turn/output/cancel/stop/rejection且原授权字段完整时接受。它保存：
- 完整原 query、HCSQ input 与两种 source digest，实际 sequence/model identity；
- 当前 Cell receipt 的 drive/prediction/policy/confidence/OOD/已观察费用；
- 完整 ContributionSet、UtilityProfile、EvaluationPolicy、scalarization；
- 完整 evaluated/rejected/Pareto/advisory、所有 receipt digests；
- 同一原 Native dispatch record、FinalUse 五绑定字段、观察时刻与当前 use digest；
- 数值 producer 身份、原观察与单次算术工作量；未知完整物理生成成本为 null。

有符号 Q24/Q32 raw 值用十进制字符串保存，避免转 JSON 浮点。其它原 Native record 仍按现存 Rust serde 数值表示；本包不声称任意 JavaScript number 能无损接收其中所有 u64。

证据正文上限 512 KiB，原 journal 64 MiB 和 line 8 MiB 门继续有效。新增预留还保留原 capture/local-candidate/neuron/native-candidate pending bytes 与两个原最大行 headroom。完整 json 字符串及摘要在冷读时重验。相同证据幂等返回且不追加；替换、错 request、错 dispatch digest、非有限 JSON、冷读篡改均拒绝。

事件不改变 NativeRunRecord 或 revision。因此原 pre-effect abort token 仍绑定同一 dispatch revision。AppServer 顺序是：原 claim/dispatch → fresh NDU → 原日志 sync → 原 health/cancellation/freshness → 完整已保存数值再次比对 → 原 VerifiedUseToken.enter → 原实际发送。同步失败不发送；若原 append 进入 poisoned 状态，收尾可能留下 indeterminate/WriterUnavailable，不能伪写 released 或成功。

旧日志无此事件仍可由新 reader 读取。旧二进制不认识新事件时不能声称可向后读取；本候选不迁移、改写或截断旧日志。冷读证据只是历史数据，不能重放原一次性 authority。

## 6. 工作与失败证据

单次实际 encoder MAC 为 a·d·o（a 为有效行数），先登记 reserved，再调原核；成功后登记 completed。原核 2,000,000 上限保持。所有字节转换长度累计保存。缺 head 可以在已做 encoder 后失败，该成本保留，不报零。

每个当前 head 的四投影 MAC 为 4ao；attention pairs 按原 causal/bidirectional 定义，累计不超过 2,000,000；对每 pair 两个乘积另外计。heads≤32，a·o≤512，故 dot MAC≤65,536，attention products≤4,000,000。这些是已明确定义的算术计数，不包括比较、除法、摘要、序列化、Cell 原 Reader 或生成后端的所有费用。

provider.work() 在普通失败返回后保留累计 reserved/completed。FinalUse 不新增数值 forward。Cell 实际成本由原 owner/journal 保留。provider 被强制终止时，内存 counters 不自动成为持久物理账；本包没有宣称完整断电/cancel费用账，也没有更换原 supervisor。

## 7. 有限验证与未闭合项

新增 4 个真实文件日志用例及 8 个 nonconstant 数值/Cell/provider 用例。原实际 AppServer loop 的一个已存在用例增加已保存完整数值的断言，测试名和原真实调用顺序保持。TEST_PLAN.json 给出逐项名称/预期/依赖；所有 actual 字段为 null。infer-core 用例仅用 std 独占临时目录，不新增 Cargo依赖；两 crate Cargo/BUILD 与锁文件不改。

数值 oracle 不调用新 producer 反推：fixture 矩阵每个输出选定一个原 byte，独立公式 byte·2^16；head 的 query/key/value=0，local 正负非零，用原 byte 分块均值与 ties-even 手算 Q32。实际原 Cell/Reader/Unix owner 路径仍执行；测试常量 authority 是明确 fixture，不是部署来源。

仍未闭合：
- 当前 CLI 没有部署构造 H/权重/原 grants 的入口，缺 provider 的 guard 保留；
- 本固定 Q24 profile 是完整 byte 适配而非通用 pretrained semantic encoder；
- 当前原 DP action 仅通过 NDU 可行性门，continuation 最优化仍需单独同目标接口；
- source/epoch 构建与 12 新测试、原8回归、真实模型部署均待 Root 明确后继执行；
- 不据旧 40、HIA fixture 或已发表数值 LP 推断本包已运行。

以上限制不是用摘要代替执行的许可；它们决定哪些下一步还需要实际 producer、原 owner 和明确验证。
