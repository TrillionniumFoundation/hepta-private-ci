# SharedFeature V2／V4 与实际 producer 边界复核

固定研究源 e096905059ce961ff6c96b56d84f7b17aefd5a56，tree cb899b00fa2cd0150ac91fb9597b598b93a0f8de。本文仅报告固定版本的实际正文与生产边界；没有候选执行、AST、编译、测试、H 或 ref 操作。

## 结论

该源同时存在三类路径：SharedFeature V2 的公开数据类型 与测试专用 dispatcher；V4 已实现的有界 Q24 encoder／sequence reader；Neuron 的实际 SharedEncoderOwner、F32／Route A 与 Group 消费接口。第一类的测试不能证明部署执行，V4 矩阵结果也不能代替已获原始四模态 F32 producer 输出。

本轮未证明新回归；确认研究版尚未包含当前 main 已有的 V2 单调 watermark 防御增量，可作为一文件修复推进。另两处注释会误导接线判断：研究版 V2 尚未保存 fence，dispatcher 受 cfg(test) 约束。此前四项纯文字候选保留历史；采用 main 行为增量时不再套 core 的旧注释后像。

现有 F32 数值绑定、owner 控制、Route A scalar 和 Group conservative candidate 可以复用。真实 producer 逐字输出、模态／mask、冻结 profile/projector 与来源对象仍须由实际 owner 提供，不能用 caller 字节／摘要造默认 head 或授权。

## 覆盖与去重

六个固定 crate 子树共 401 个 Rust 文件、5,637,445 B，全部原字已取回核 hash 并作 literal 定位，不能把这 401 件计作全文语义审阅。目录与检索原件 cb3afa91e12b19838d9791be78784c11385de8cb，151,275 B。

本轮全文 12 件／3,974 行／145,876 B，其中七件是已有同 blob 全文的重读；五件在实际重读的四份旧账中没有同 blob 全文记录，合 1,561 行／59,590 B，包含两件生产边界文件与三件测试文件。不宣称其他 agent 从未读过这些文件。

另三件仅选段，两件沿用既有同 blob 全文或已核 export 差分。完整阅读账 656641f22d050a9716edb166e66ef13551c113ce（29,628 B）列明每段及旧记录。去重账为 4ad261ef025c480838bffae8413f1c8e5267cc1e、464df2a599a8f1d545f6080281908ca682990cc7、32928490190fc3e4050378734517d29719e66c10、21515e30739bf39cbcc2142b0db9c3cb80c36c47。

| 本轮完整文件 | 实际 blob | 行数 | 同 blob 旧全文 |
|---|---|---:|---|
| codex-rs/hepta-infer-core/src/shared_feature_v2.rs | 82617b24b7e136e11ec88c6a68a9efd7f91f475b | 637 | 已找到，重复阅读 |
| codex-rs/hepta-infer-core/src/sequence_feature_cache_v4.rs | cb4338a7112950054bee14671dbcfcf65f7878a8 | 289 | 已找到，重复阅读 |
| codex-rs/hepta-infer-core/src/sequence_feature_cache_v4_tests.rs | 75a282420a8fc9307df651a7fb29a828d7641d88 | 214 | 已找到，重复阅读 |
| codex-rs/hepta-infer-worker-host/src/model_worker_stem_v4.rs | 591df9049a51f1ea54a2acbff58fa6e3d5064d2f | 445 | 已找到，重复阅读 |
| codex-rs/hepta-infer-worker-host/src/model_worker_stem_v4_tests.rs | 475848c3d045dd7513901098a1d8aed20a80409c | 338 | 四账未找到 |
| codex-rs/hepta-infer-worker-host/src/model_worker_sequence_v3.rs | 898bca71741669dd388f1b8bf5bd68297c3509e9 | 450 | 已找到，重复阅读 |
| codex-rs/hepta-infer-worker-host/src/model_worker_sequence_cache_v4.rs | 22a99b8095aa763ede9b35f251e3c2a0d0678c66 | 35 | 已找到，重复阅读 |
| codex-rs/hepta-infer-worker-host/src/lib.rs | fcc7792a30203bf81758667513f74167345631d9 | 276 | 四账未找到 |
| codex-rs/hepta-inferd/src/lib.rs | a149b745e7eb2d40c93fe312ea95070c119ddb7b | 119 | 四账未找到 |
| codex-rs/hepta-infer-worker-host/src/model_worker_public_q24_tests.rs | 4398a145cda18266840a4045c3f70f7292217db5 | 394 | 四账未找到 |
| codex-rs/hepta-neuron/src/shared_encoder.rs | 29d818857df1f4f72353a828664d04797efdc62c | 343 | 已找到，重复阅读 |
| codex-rs/hepta-infer-worker-host/src/model_worker_sequence_v3_tests.rs | cc2ceb442eb417869b3eab352dc34a7879d78c2d | 434 | 四账未找到 |

选段：worker-host/model_worker_shared_v2.rs df3adf7c49f57e40fcf39c4ed2ab995054b5d400 的 1–615；model_worker.rs ddbf4323e9854f54b23316ea242599d04d35ca79 的 940–1024；model_worker_gated.rs 29b52848170191c3b4d1442471366a0e16eed085 的 1–45、285–430。sequence_feature_v3.rs 55bf53df54f361d91877c7ebfe34b2fc3a21019d 与 shared_feature_snapshot.rs 7edb517c0f5f1d54ddb6bd0014c8f501f36df32b 仅沿用旧覆盖。

## 1. V2：公开类型与测试专用 batch

core/shared_feature_v2.rs 82617b24… 的 identity／immutable snapshot 绑定 agent/workspace/model/generation/input/source 并持有 Q24 数据，entry／resident cap 是本地对象会计。revoke_before_epoch 与 invalidate_other_generations 删除当前条目，没有保存后续 insert 必经的 epoch／generation floor。原文要求 cache owner 独立验证 scope fence；本文件的“scope-fenced”会高估缓存自身能力，本包注释候选明确不保重插 fence。

worker-host/model_worker.rs 961–978 把 experimental batch/gated CPU 与 NeuronSharedFeatureBatchDriverV2 放在 cfg(test)，注释说明 Final-use 和独立 model artifact loader 尚未接齐；相邻 request/result/digest 类型仍公开。model_worker_shared_v2.rs df3ad… 的 validator/driver/dispatcher 也受 cfg(test)，所以“production batch”注释不准确。候选只修文字，非注释行全部相同。

## 2. 跨分支 637／793 行身份已独立核清

正常 GET git/ref/heads/main 与 branches/main 两处均返回 45f4d808197b04a6a68ba4b2ac3d6f0c80944573，tree 4a1d67ec7de0c76cc397ceb4a740cfb01ff53fd8。本次没有观察到相对既有完整 inventory 的 main 漂移，也没有因其他 workflow／PR 元数据把 main 改写成 7c2c37af。

7c2c37af4de526e2e8372eb06b54ccb6bb0fafb6 是较早 PR8556 的真实 merge commit，tree 50a7a22eb67a14c225937f6c08951e601bd25ac2。它的 shared_feature_v2.rs 实际为 82617b24b7e136e11ec88c6a68a9efd7f91f475b，637 行／23,802 B，与 e096 研究版逐字相同；fresh c18cb2b1140ee13fb15e2c64334f5c8bbba2df9d 也仍是该 blob。

当前 main45f4 的该文件是 962147b3d3e517d7ce1fcc8364e313135a03a624，793 行／30,093 B／SHA256 2fcf3fd29e62d105222df0d2711a4f9750a813bf1572b4dd7ff2e05beacf7cc6，本轮已完整另读。正常 compare 7c→45 为 ahead 442、behind 0；该文件 +160/−4，独立纯行差分为十段，逐字重建前后像。

main 新增 bounded ScopeFence、单调 minimum_epoch／generation、insert/get 的 fence 检查，以及 metadata 容量耗尽后拒新缓存准入并让 lookup miss 的状态。watermark 不随 entry retirement／expiry 丢失，三个新回归叶分别约束旧 epoch、generation 回退和 fence 容量耗尽；本轮没有执行这些测试。

因此“main 的 V2 没有 watermark”是错误描述；“研究分支尚未包含 main 的后续防御增量”才准确。本包保留旧注释修订为研究版的备选，若 ROOT 选用已经存在的 main watermark 增量，应替代而不是叠加该 core 注释。最小行为候选可固定 82617…→962147… 的一文件 +160/−4，仍须独立工程验证；本轮未应用。

新 Fenced 是 public enum 增量。六 crate 的 401 原字 literal 定位未见该 error 在外部穷尽 match 的直接命中，但不推全仓／依赖消费者无穷尽匹配；不能凭这一 bounded 检索保证任意下游编译。现有独立 final-use admission 仍必须保留。

## 3. V4：真实有界数值核，不等于获准的四模态 producer

model_worker_stem_v4.rs 591df904… 的 FrozenSequenceEncoderV4::encode_and_read 是实际公开 CPU 路径：source 验证→全部 head identity/宽度/Cell唯一/attention 总量→encode→evaluate_sequence_heads_v3。receipt 明确 AuthorityPosture::DENY_ALL。

实际上限为 256 rows、512 input/output width、65,536 source bytes、2,000,000 MAC、32 heads、2,000,000 attention pairs。输入、profile、bias 范围与 mask=0 padding/坐标都有门控。source_bytes 只与 typed 数值共同绑定 digest；本 API 不 tokenize/decode 原 source，不验证其签名，不据此生成真实模型 embedding。

V4 投影按自己的 ties-even 规则落 Q24，加 bias 后 clamp 到 ±8Q；F32 words→Q24 后 MultimodalStem 向零投影、研究 typed16 头是别的数值契约。profile/dimension/mask/舍入/权重必须明确映射，不能用维数相同替代证明。

source 与 reader 使用调用者给的同一 now_ms，没有另采 monotonic 完成时钟；不能将该字段当 CPU 完成、journal ACK 或后来 effect 的实时准入。

encode 在 reader 之前增加 forwards/MAC，未来若扩展后续 reader 失败，当前 Result 不带本次完整 receipt。但现有代码已对全部 head/attention 前置准入，本轮没有证明有效不可变输入会达到应修的 post-forward reader 失败。这一项仅是后续 bridge 必须保留错误与已发生工作证据的设计约束，未当作当前确定缺陷。

sequence_feature_cache_v4.rs cb433… 另有实际 scope fences 与 retired 弱引用载荷计费。其 resident 不等于 OS RSS 或独占峰值。sequence_v3 的身份/content/expiry/head/cap 门与 cache_v4 的同一 reader 接线已存在；它们不签发模型执行权限。

## 4. 已有 producer／Cell／Group 路径及仍缺的事实

Neuron shared_encoder.rs 29d81885… 的 encode_for_cells 确实只调用一次 driver.encode，再做输出准入并构造私有 SharedFeatureBatchV1。该对象保 Q24 与 owner/request 绑定，可给 CellHead 与 cell_circuit_route 消费；没有原 F32 output words，也没有真实模型失败的完整费用结算对象。六 crate 的 impl 定位只见测试 Fake／Typed／Bad driver；这一 bounded 观察不推出全仓没有其他实现。

F32 数值结果的实际入口已存在：F32WordStemProfileV1::project → F32WordCellProfileV1::bind → RouteACellBundleV1::bind → RouteACellInputV1::execute → assess_route_a_group_v1。这里 Bundle 负责绑定，execute 属于 Input。固定 projector 是实际入参；没有默认训练头或新 producer 权限。Route A 已持实际 sparse checkpoint 数值和同一已准入 request，真实 scalar 算术发生在 durable admission 后，并保原 native 返回与失败证据。不是仅持 digest 的接线。

e096 已有 route_a_group.rs 11034211e18a394e2337e11eb5077ea21f9ba4df（425 行／23,529 B）。其 scalar 通过保守 candidates 实际进入旧 Group 排序；不能再把旧“只改 decision trace、数值不入选择”的结论套到此新 consumer。本轮重读 1–120、196–292、310–425，沿用之前完整源码 peer 的其他范围，不把本轮选段另计 425 行全文。

实际 consumer 检查完整 slot／candidate mask、同一 stem/state/request Q24、agent/run/principal/frontier/objective/NDU/clock/deadline，以及 scalar head 和原 receipt 的绑定。成功 scalar、Cell/native receipt 及当前有效时刻才参与比较；旧 replay、scalar abstain、未知 bounds/costs 等返回 Hold，并保原 input／attempt。

RouteAGroupBoundsV1 的 radii、coverage_document 与 RouteAGroupCostsV1 的 charged_micros、future_micros、scope_document 仍是 caller 所传的 fact-owner 声明。代码检查 query/frame、范围、时间窗、非负性及有限长度，并要求每项 charged 至少覆盖已报告 model latency＋queue age；它不建立区间真实覆盖或全部成本不重不漏的事实。未来 quote 同时受 resource ceiling 剩余值和 deadline−now 约束，但不因数值合法变成实测费用。

其区间按 Q24 中心±半径、乘 256 转 Q32；baseline current=U0、非 baseline continuation=Li；外加 cost/risk 项为零是已声明净目标的避免重复扣罚约定，不是费用为零的测量。预算预检真实调用既有 preflight_bound_group_future_cost_v1。覆盖未知、成本未知仍 Hold，不赋执行权。

## 5. 最小可实施的后续接线顺序

第一项可独立推进的是已存在 main 的 V2 watermark 增量。独立兼容审查随包给出：只替换目标全文、保前像与三个原 main 回归，不修改 Route A／Group、Cargo、授权入口或已排队 gate。该增量补齐研究版尚未记住 fence 的边界，不证明 encoder 或自然训练部署链完成。

数值 producer 的后续增量应落在真实 owner 的 encode 返回点：保存原 raw/unit F32 words、固定 slot／mask、完整 profile/projector 身份，以及实际 Result/已观察工作。再把这些原字交既有 project/bind 接口，不能从 SharedFeatureBatch Q24 或 caller digest 反造 F32 producer 证明。没有真实 producer／已冻结权重时，保持未激活。

Group 的最小下一层是由已有 owner 产生与一次实际 comparison epoch 相容的事实对象，再经私有适配构造现有 Bounds／Costs。需要实际 clock 与剩余预算、同一 committed/pending prefix 与 target/law/profile、完整或 unknown 的成本状态、冻结 value-head 角色和区间来源；这些是建议数据，不是声称当前已有同名 API。

正确顺序为取得原 attempt／只读 readback 与当前 admission，确认质量区间和费用事实覆盖本次比较时刻，再构造候选调用现有 Group。单有 now<deadline 不能把先前 observed-time scalar 解释成当前状态价值；不能回写已提交 Cell 或因费用未知重派。这里没有新的全局充分状态、自然总体风险或生产认证结论。

## 6. 测试、其他入口与未覆盖范围

本轮全文读的 stem V4 十个、sequence V3 九个、public Q24 两个测试定义均未运行。public Q24 的历史 ModernBERT／PCA 数值与少量 head 样本不证明自然四模态质量、最新 encoder 实算或跨语义 profile 等价。没有把函数名称里的 native／production 当运行证据。

worker-host lib.rs 处理实际 caller observation／lease/grant；Indeterminate 与未知费用仍须保留。legacy consumed_tokens=0 不足以建立本次全部成本为零。inferd lib.rs 主要是计划／协调入口，不是现成四模态 encoder producer。未全文的 worker/model/gated 后续正文、六 crate 以外消费者、外部依赖、宏展开与真实运行均仍未覆盖。

## 7. 候选与事实边界

原四处注释候选的精确差分 749d0cdc6daaf48a36209c0152ebb65859683b9c、patch 32a91015db6b08f67d30af79849243ba556de715 保持历史。若采用 main watermark 文件，应舍弃 core 的“仍无 watermark”注释后像；host 的 cfg(test) 文字澄清可另作独立文档候选，不能把二者机械同时套用。

本文所有计数来自已取原字／normal Git 对象，正文阅读与 literal 定位分开。没有 candidate AST/import、编译、测试、H、模型执行、tree/commit/ref 操作，也没有改任何旧失败或成功原件。后续正常工程门须绑定实际应用后的新 source，不能借当前 queued 或历史 gate 宣称此增量通过。
