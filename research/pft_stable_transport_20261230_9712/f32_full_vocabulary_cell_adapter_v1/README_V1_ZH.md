# 独立 F32 全词表 Cell 适配器：准备源与生产接口审计

## 结论与状态

本包提供四个未执行的 Rust 源文件：不可变父头/绝对补丁的构造器、带持久准入合同的单次派发器、九组有限合成测试，以及仅供测试的 Cargo integration 入口。**没有注册产品模块、没有实现或伪造生产 owner、没有编译/测试/模型/HIA 执行、没有真实 CAS、没有 active-generation 切换。**

适配器固定为旧研究的布尔 12 球、所有命中共享同一绝对三行 W1。维度 d=128，词表 50304，无 bias，行 [0,2502,4797]。它不接收 indexed12 返回值或 variable-N 高码，不把新格式塞入旧字段。新 binding 使用独立 Rust 域，不能冒充 Python 研究 bundle 或现有 NeuronRuntimeBindingV2。

当前真实缺口是生产绑定，不是把输出长度从 16 改为 50304：完整父头 F32 字节/摘要、body 与 head 的执行 manifest、已认证输入事实、生产 owner 的持久准入和最后使用 fence，尚未从本轮材料闭合。本包把这些依赖变成显式接口；缺失保持 null。已有研究 patch、field、gate pack 和模型摘要能精确引用，但不能代替 owner 授权。

## 1. 固定生产快照的兼容性

本次读的是 main 快照 `92d7285263766dce888f7d18ec46f4e5f1960fa1`。SOURCE_COVERAGE_V1.json 逐文件记录完整 blob、字节、SHA-256 与全文/定点范围；没有全仓审阅或当前部署声明。

| 当前接口 | 已读合同 | 对 F32 全词表的影响 |
|---|---|---|
| CellHeadV1 | Q24 权重、bias、特征；有界动作头 | 不能把 raw F32 位模式当 Q24；不改变原 action/value/uncertainty 语义 |
| SharedEncoder | 单次编码后共享不可变 Arc 数据与代际身份 | 可复用 ownership 模式；不是 tokenizer/F32 hidden 转换证明 |
| NeuronFeature / ModelOutput | 有界 Q24 drive/prediction 与原 runtime identity | 新 logits 是 201216 B 的独立输出，不能冒称原 ModelOutput |
| CellInference | 先持久 admission，再实际 dispatch；unknown 保留 pending，只读恢复 | 新 adapter 保留同样的先后合同；没有“未收到回执就重发”路径 |
| CellPartitionOwner / fence | scope、definition、frontier、writer epoch、revision、checkpoint 与写入 fence | 一次本地 Rust borrow 不是多主机 owner CAS；需要真实 owner 实现 |
| TaskHeadNative | shadow/deny-all 的小头，含其自身 F64 归约/GELU 合同 | 不能拿它替代原 Torch 的完整 50304×128 F32 head |
| HIA borrowed dispatch | 已读三 buffer / 六 ABI word 与各 buffer 上限 | 与研究布尔 gate 的 readbuf→u32 ABI不同；25.76 MB head 也不能塞入原 1 MiB buffer profile |

依据：[cell_head.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-neuron/src/cell_head.rs)、[shared_encoder.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-neuron/src/shared_encoder.rs)、[cell_inference.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-neuron/src/cell_inference.rs)、[cell_owner.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-neuron/src/cell_owner.rs)、[runtime_types.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-neuron/src/runtime_types.rs)、[task_head_native.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-neuron/src/task_head_native.rs)、[borrowed.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/utils/hia-native/src/borrowed.rs)。

## 2. 不可变数据与 once-only 绝对行

`F32FieldV1::from_payloads` 接收四份 owned Vec 字节，而非路径、mmap 或调用后仍可能改变的 fd。四份输入先核完整长度/SHA；父头与 patch 每个 F32 字只接受有限值。布局如下：

| 数据 | 字节 | 固定含义 |
|---|---:|---|
| parent head | 25755648 | [50304,128] row-major little-endian F32，无 bias |
| absolute patch | 1536 | [3,128]，行序固定为 [0,2502,4797] |
| legacy field body | 7776 | 6144 B signed-Q16 centers +96 B radii +1536 B absolute patch |
| boolean gate pack | 12384 | 12288 B biased-u64 centers +96 B radii |

构造器逐一核对全部 1536 个中心、12 个半径和 field 内的完整 patch：signed Q16 在 ±2^24；gate 的 u64 中心必须等于 Q+2^24；半径不超过 2^55，两个 body 的原半径字节必须相同。没有新量化、拟合、缩放或排序。

随后从父头复制一次完整连续 head，仅覆盖三行绝对 F32 字节。保留 parent 与 composed 两份独立 Arc，不提供可变访问。每次推理只是选其中一个，绝不再次加 delta。未编辑 50301 行由 byte copy 保持父值；无需相信“三行得分补写”近似。

generation 是完整 u64，并按 8 个大端字节进入 binding；不存在经 JS Number 损失高位。binding 还纳入所有外部身份和 composed-head SHA。调用方 supplied digest 的可信来源由真实 owner 验证；非零摘要本身不是身份授权。

## 3. 单次派发与 stable lifetime

`infer_f32_field_once` 只接受 token IDs 及其 owner-authenticated 输入事实摘要。tokenizer/preprocessor 的执行和文本验证不在该函数内；它们必须已经是可核原始输入事实，不能把任意 token IDs 伪称重新分词的结果。

步骤严格为：

1. 核完整 bundle、scope/definition/frontier、writer epoch/revision/checkpoint、clock epoch、token IDs 与 deadline，生成独立 request digest。
2. owner 对原 operation 做唯一 admission，并在返回 lease 前持久保存原请求；已有 pending/unknown/complete 都拒绝重复派发。
3. lease 核当前完整身份和 fence；调用一次 body，保存原返回后才核其身份和 512 B hidden 长度。
4. 复制 512 B hidden 作为本次稳定缓存；一次布尔 gate，原 route 和回执先保留。
5. 合法 query 的 0/1 分别选 parent/composed。invalid-query=2 只有在原 F32 字确实 NaN/Inf/越 ±256 时才映射 parent，并留下诊断。bad-body=3、alloc=4 以及其他返回拒绝，不把 indexed hit 当 boolean true。
6. 再核 live fence；对选定完整 head 调用一次 native full-head，保留全部 50304 原生 logits。核完整长度和有限性，原字节原样交付；不转 Q24、不做 softmax/argmax、不截尾、不改负零。
7. 再核 live；owner finish 持久保留原 attempt、真实费用与最后使用 fence。只有有效完整 finalization 才设置 accepted_output。

body/gate/head 通过同步 trait 收到 borrowed immutable bytes；异步工作不得在调用返回后仍使用这些指针。真实实现必须在派发前后维持其同一 publication/fence guard，检查 original authority/lease/generation，并给有界、认证的回执。回执里自己声称的 evidence hash 不会自动证明执行。

invalid query 的 parent 路由不保证一定有可接受输出：若 NaN/Inf hidden 导致 parent logits 非有限，仍保留原输出并拒绝接受。route0 的含义是选择精确 parent head、不改返回 bits；本轮测试不会把“模拟 logits”称为真实模型 parent 重现。

## 4. 失败、unknown 与费用

attempted 在调用前登记，returned 在正常返回后登记，validated 在身份/形状门后登记。所有正常返回的原 body/gate/head payload 先存，再检查。错误结果保留 typed cause；finish 的 Indeterminate 不变成成功，也不允许再发同 operation。

owner 的原持久 admission 是进程故障后的恢复依据。此小模块不承诺捕获 Rust panic、abort 或 OOM，不以 catch/unwind 冒充持久 journal。backend 必须在构造回复前实施容量限额；adapter 的 Vec 长度检查是在正常返回后。普通 typed 错误可以完整保留，恶意 trait 实现仍在 trusted boundary 外。

`F32ReportedCostV1` 中 CPU、wall、RSS 均为 Option；None 表示未知。它们是 backend 的 stage reported cost，不包含 loader、运输、完整进程、owner journal 或 recovery。stage 之间可能包含重叠，不自动相加成本。此源准备未发生任何这些科学调用，全部实际费用待后续合法运行观察。

四份原 payload 共 25777344 B；保留 parent+composed+两个 body+patch 共 51532992 B。构造 Arc 时可能发生临时复制、分配器额外空间，不能把该逻辑留存量说成 RSS 硬界。每次结果 logits 为 201216 B，hidden 为 512 B；实际后端的 scratch/模型常驻和全过程成本由其独立限额及实测回执承担。

## 5. 测试与生产接受边界

九组未执行合成测试覆盖实际 constructor / dispatch / partial-retention 分支；fixture 使用完整维度，独立字面绝对行和 raw logits。它们不加载模型、不执行浮点 dot、不调用 HIA、不写 owner journal。测试 mock 的固定 digest、内存 duplicate set、假 receipt 都明确是 TEST_ONLY。

该测试可以说明 adapter 自身是否按接口执行；它不能说明生产 owner 已认证、HIA ABI 已部署、完整 Torch head 已实现、跨进程故障已恢复或性能改善。具体计划、预期与后续真实接口所需证据见 TEST_PLAN_V1_ZH.md。

四源拟放 `codex-rs/hepta-neuron/src/{cell_f32_vocab.rs,cell_f32_vocab_dispatch.rs,cell_f32_vocab_tests.rs}` 与 `tests/f32_vocab_boundary.rs`。integration 测试仅 path-include 新模块，lib.rs 和原 feature graph 不变；没有新增 dependency。root 可先审源码再选择一次受限构建/测试，本包不预写通过。

## 6. 最小生产接线还缺什么

- 权威 parent head 全字节及 promoted F32 SHA；完整 model checkpoint SHA 不能替代已提升、按行布局的 head 身份。
- body、tokenizer、preprocessor、native full-head 的真正执行 manifest，以及该版本的规则语义与生命周期合同。
- 对应 inference.control 的新 F32 request/receipt authority 接口。不能把现行 Q24 port 的签收当成此新 port 的授权。
- 持久 owner 对原 request、generation、writer fence、最后使用 lease 的原子准入与原身份恢复。
- 真正的 HIA boolean gate ABI adapter 和 full-vocabulary kernel implementation；本包不给 1 MiB borrowed profile 开后门，也不改白名单。

这些都是具体接口依赖，不是新的泛化或可辨识性结论。本包没有改变任何已经冻结的研究候选、模型、目标/保护集、Q16 中心/半径或 native 门。
