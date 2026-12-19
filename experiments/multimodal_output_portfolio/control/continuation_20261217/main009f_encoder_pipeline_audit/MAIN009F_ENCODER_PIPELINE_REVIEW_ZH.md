# 固定 main 009f：Encoder／Cell／多模态输出链路新增源码审计

## 1. 分支身份纠正

本轮三条正常只读观察（git/ref/heads/main、branches/main、commits?sha=main）在 2026-12-18 11:53:52 UTC 均得到 **009f20254945e6a3b7220c9f43a22a0522d35940**，tree **9a0e008f1af426c41160e814aaaafeb3031f6d50**。
它与上次已审计 main 相同；009f→009f 的完整 compare 为 identical、ahead=0、behind=0、files=[]。
因此本轮没有“新 main 7c2 带来的回归”或新增提交路径。

完整 7c2 为 **7c2c37af4de526e2e8372eb06b54ccb6bb0fafb6**，来自既存 run 50250701225 原 JSON 的 pull_requests[0].base.sha。
这是 PR 8570 的历史 base 快照，不是本轮 main ref。该 commit 日期为 2026-12-14T05:56:47Z。
历史 7c2→009f 为 ahead=402、behind=0、122 个路径；HISTORICAL_CHANGED_PATHS.json 保留全部路径，不能把这些历史变化重复记为本轮新增。
三条 ref 原文、历史 commit 原文、两次 compare、原 CI 字段及其 SHA256 均另存；MAIN_REF_CORRECTION.json 记录纠正来源。

## 2. 本轮真正新增的语义覆盖

依据原 55 文件全文账本、后续 production wiring 25 条记录和 owner design 8 条记录逐路径去重，本轮下列 **12 个文件均不在这三份先前已读路径中**。
新增逐行全文静态阅读 **301,978 B／7,813 行**，包括文件内测试；没有执行这些测试、编译、模型 forward、AST/import、H 或 Git ref 写入。
这不是全仓审计完成声明；目录盘点、搜索结果、原 122 路径列表都不计作语义全文覆盖。
SOURCE_READ_LEDGER.json 逐文件列完整 Git blob、字节数、SHA256、行数和实际范围；本地源码重新计算 Git SHA-1，12 件均与取回 blob 相同。

| ID | 固定 009f 源码路径 | Git blob | 全文字节／行 |
|---|---|---|---:|
| S01 | codex-rs/hepta-ndu/src/generation_rollout.rs | abf18e6da5af97fe5960c1a73e278a465f2dcd9d | 12,646／335 |
| S02 | codex-rs/hepta-infer-core/src/stem_feature_binding.rs | 1830ff2ead109637e9995b0f81b0b32e29cdc860 | 19,589／487 |
| S03 | codex-rs/hepta-infer-core/src/pinned_projection_v1.rs | 865378e0e2119ffceb73d4f56b64d2984e081286 | 16,551／423 |
| S04 | codex-rs/hepta-infer-core/src/shared_feature_v2.rs | 962147b3d3e517d7ce1fcc8364e313135a03a624 | 30,093／793 |
| S05 | codex-rs/hepta-infer-worker-host/src/model_worker_shared_v2.rs | e86e7e47147dc9aca1b35b33afc6e2d99e45fc42 | 48,762／1,205 |
| S06 | codex-rs/hepta-infer-worker-host/src/model_worker_gated.rs | 96d1f3fab8c900ec0f84efca03338ab0e62eb303 | 58,072／1,363 |
| S07 | codex-rs/hepta-infer-core/src/cell_worker.rs | e96de8e5f2afe110b171632b92b503798a6a06c9 | 13,573／387 |
| S08 | codex-rs/hepta-infer-worker-host/src/model_worker.rs | b4112130bad55a3b2c2e1f5b0f411f96bb40c6c7 | 37,474／1,020 |
| S09 | codex-rs/hepta-infer-core/src/lib.rs | df0e09201549ab71c53836979b8c17927957900d | 9,342／281 |
| S10 | codex-rs/hepta-infer-worker-host/src/model_worker_sequence_v3.rs | 898bca71741669dd388f1b8bf5bd68297c3509e9 | 16,517／450 |
| S11 | codex-rs/hepta-infer-worker-host/src/model_worker_stem_v4.rs | 591df9049a51f1ea54a2acbff58fa6e3d5064d2f | 17,383／445 |
| S12 | codex-rs/hepta-infer-core/src/sequence_feature_v3.rs | 685d53563195dcee0db482c67fbc1c15c4ffc6b2 | 21,976／624 |

根 AGENTS.md 当前 blob faa57cc0db48123e1011f1eb47692cd3bbbcfc3a，与已全文读过版本相同；codex-rs 及上述三个 crate／src 的七个嵌套 AGENTS 路径均正常 404。
本轮只读与自有目录文稿不改变受管生产源码。未来实施仍须在实际目标头复核 owner 与指令。

## 3. 已经存在的真实能力应保留

**V1/V2 的身份与共享数据约束已经相当具体。** S02 的私有 immutable Arc buffer 在建立时绑定完整内容，借用时复核 principal/scope、epoch、generation、lease 与 head 相容性。
S03 的 pinned projection 对全部输入维度做实际有界 Q24 矩阵运算，digest 绑定真实权重、bias 与五个上游 profile；它没有读取模型仓权重或执行 tokenizer。
S04 缓存同一身份的同一不可变 Arc，保留 epoch/generation watermark，并用 weak retired 记录计入尚被借用的 feature bytes。
这些机制可以复用，但它们的 digest／cache hit 不自动变成 owner 签名或当前 FinalUse。[S02–S04]

**公开构建内已有真实 CPU 数值研究路径。** S08 正常导出 V3 sequence reader 与 V4 frozen projection stem，不应写成“仓库完全没有 forward”。
S11 对已提供的 Q24 数字序列执行一次固定矩阵投影，再将同一个 immutable sequence 交给多 Cell head；回执计实际 scalar MAC 与 completed forward。
S10 按行 mask、坐标和 causal/bidirectional 规则计算各自 head 的 Q24 score，输出仍为 DENY_ALL。[S08,S10,S11]

**共享 V2 批量 worker 则仍有明确的测试构建边界。** S08 对 batch、gated_cpu 和其 driver trait 加 cfg(test)，S05 的实际 run_shared_neuron_features_batch_v2 实现也只在测试构建中。
名称为 model_worker_public_q24_tests.rs 的文件本身同样由 cfg(test) 引入。
不能把这些 unit qualification 调用记为正常生产 worker 已接通；也不能把此结论套到已公开的 V3/V4 纯数值函数。[S05,S06,S08]

**普通单请求 worker 接口确实可用。** S08 的 ModelDriver、NeuronFeatureDriver、run_neuron_features_receipt 是正常公开接口，检查身份、资源、终态，并在 driver 效果未知时 fence 后续工作。
但 NeuronFeatureRequest 接收的是已生成 feature_vector_q24；公开 receipt 是观测投影，源码明确不授予独立 evaluator／FinalUse。
本轮精确符号搜索命中的具体 NeuronFeatureDriver 实现是 gated qualification 与测试 driver，未找到可据此验收的生产 Encoder backend。
搜索命中范围保存在 CALL_SEARCHES.json；它不是对所有未读源码“绝无实现”的证明。[S08]

S07 的 Cell membership 索引、确定性路由与 generation 队列管理解决调度问题，不选择 NDU 最优输出组合；S09 的 inference ledger 用 terminal receipt digest 标记完成，本身不打开 decoder 产物验证。这两类已有基础设施也不应被扩大为训练／生成策略已经完成。[S07,S09]

## 4. 距全模态 NDU 训练／推理目标的具体断链

### B4-a：原始模态与数字序列之间仍由调用者提供联系

S11 的 StemSourceSequenceV4 同时收 source_bytes 与 values_q24；canonical digest 把两者一起绑定，却不执行或验证 bytes→token/patch/audio/video tensor 的预处理。
FrozenProjectionProfileV4 只是一组固定矩阵参数；它的完整源码自限为非 pretrained Transformer、非已批准 inference driver。
所以目前能证明“这些被提交的数字确实做了矩阵乘法”，不能证明“这些数字由指定真实 Encoder 从原文字／音频／图像／视频产生”。
S02/S03 的 weights/tokenizer/preprocessor pins 也只是相容性与内容身份，不补上这一生产转换。[S02,S03,S11]

### B4-b：四模态枚举与 scalar Cell score 尚未连接真实输出 decoder

S12 保留顺序、mask、空间／时间坐标与 Text/Image/Audio/Video/Multimodal 类型，适合做共同输入证据；S10 的结果每个 Cell 只有 score_q24。
S11 最终返回 score 及内部 numeric receipt，没有文本 token stream、音频 sample、图像 tensor／codec artifact、视频 frame/timebase 或逐模态 completion receipt。
“支持四模态标签和坐标”与“完成四种可用输出的生成”是两条验收条件；本轮全文范围只闭合前一类数据表示／数值运算存在性。[S10–S12]

### B1/B4-c：研究前向值尚未成为经过 owner 当前授权的生产共享调用

V3/V4 原文把 producer authentication、model selection、FinalUse、worker dispatch 和外部效果交给调用方；S08 则把旧共享批量 driver 暂留 cfg(test)，注释明确等待独立 artifact loader 和 FinalUse 接线。
因此不能以公开研究函数的可调用性，替代生产中的 owner 来源、reservation、generation/revocation、真实 backend 终态与发布前重验。
下一步应该增加可审核的 owner／driver 连接，而不是删除 cfg(test)、设置 grants_any 或将自建 metadata 当签名。[S05,S08,S10,S11]

### B2/B3：completed rollout 评分入口不构成动态输出组合生成器

S01 是 offline joint-generation TSV adapter；它验证 scope、候选 digest、所需 modality mask、完成行成本与 literal abstain，再委托既有 policy evaluator。
它没有执行模型、生成控制轨迹、求解动态 Bellman/NDU、构造 joint transition law 或训练 critic。
active 行的 modality_mask 是提交字段；这里没有 decoder 完整性读取。其 metric digest 也没有在本函数内重算来源内容。
该函数把 uncertainty 轴设为零；这只说明该 adapter 没有提供这一数值，不是自然任务统计误差已为零的依据。
原 wall 字段约定已含 controller 一次；新的控制层必须保持同一费用口径，不再次扣同一成本。[S01]

### B4-d：sequence cache 不能继承 pooled cache 的资源／fence 结论

S12 的 revoke/invalidate 只删除现有 map 条目，没有 S04 的持久 epoch/generation watermark；其 resident_payload_bytes 只统计仍在 map 中的 canonical payload。
已借出的 Arc 继续活着，调用方仍负责 current-use 检查；源码也没有宣称其数值是 RSS 或完整物理占用。
这不是本轮发现的运行事故，而是把 V3 用于生产之前必须补齐／外置的准入与资源约束。不能把 S04 的已实现性质直接填到 S12 验收表。[S04,S12]

## 5. 可安全推进的最小改动与必要集成验证

以下是实现位置与闭合条件，不是已发布或已执行的修复；不改变现有低层数学／数据 API 的语义。

| 建议独立阶段 | 最小相关文件 | 必须获得的真实证据 |
|---|---|---|
| 生产 source→feature 桥 | S08 加独立 producer/driver 模块，S11 保持 research 接口；引用现有 owner 的当前授权入口 | 指定真实模型与 tokenizer/preprocess artifact；从完整输入实际 forward；将原始输入、数值 shape/mask/坐标与返回 tensor digest 同次绑定；费用／终态原件；过期或来源不匹配时不发布 |
| sequence 当前准入与存活资源 | S12 外置 admission wrapper 或增加兼容的新 cache 类型，复用 S04 已有语义 | old epoch/generation 不再进入生产使用；外借 Arc 仍占预算；替换、撤销、跨 principal／scope 与最后一次使用重验；保持明确 logical bytes 与实测 RSS 的差别 |
| decoder completion→rollout | S01 新增独立 typed terminal adapter，不重解释旧 TSV | 真实四模态输出内容与完整终态；mask 从完成原件推导；STOP、失败、取消与缺一模态分开；controller／decoder 成本恰计一次；输出源与 objective／model identity 相同 |
| 动态 NDU 连接 | 现有 joint-law／owner adapter 之后另设明确目标的 critic/control 接口 | 同一 atom 的收益／下一状态／观测及真实时钟；缺 W/reset 不伪造；真实可行动作与 deployed policy 残差；固定自然任务上的闭环收益和误差预算 |

最小第一步可以先形成生产 bridge 的类型、身份与默认拒绝边界；若真实 encoder backend／权重或 owner receipt 尚不可用，它仍然是接口阶段，不能勾选 B4-a 完成。
同理，给现有 Q24 研究模块新增一个 synthetic driver 不会把它变成预训练全模态大模型。
必要测试应覆盖输入内容与 profile 改变、当前授权变化、共享 Arc 复用、实际单次 forward、多 head 隔离、decoder 缺失与计费重复；测试必须走正式 adapter，而不是只测手造 tensor 的局部函数。

## 6. 对现状账本的精确影响

本轮闭合的是 main 身份纠正和 12 文件新增语义覆盖，并把“共享 encoder 已完成”拆成可核的 V1/V2 绑定、V3/V4 数值研究路径、真实生产 backend、decoder 与动态优化五个不同门。
未发现需要推翻此前 joint law／owner empirical CE 修复的源码证据；那些研究分支改动的编译／CI 身份由各自真实 gate 决定，不能记成 main009f 已包含。
HIA、provider 新资源状态、旧 Colab artifact、最新 CI 的实际结果由 root 另账审查；本轮没有新增这些范围的源码全文或运行证据。
真正下一块依然是有可追踪原输入与原输出的生产闭环；12 文件的静态审计不能替代该闭环的实际完成和自然任务收益。
