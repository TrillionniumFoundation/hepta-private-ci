# Agentd / PFT 下一集成边界（精确提交 a088b487）

本审计基于已发布提交 `a088b487b014aac584cd6ba4098d994bde79ddb3`，root tree `0eaba3bde183b08935c815f7dbcaea593c88eaea`，Rust subtree `c24b56cd8cfff7139a1eccd98c74afe008f34a5e`。这里记录当前代码的事实以及下一补丁的具体边界；以下新接口建议尚未实现，不构成生产激活或真实 backbone provenance 的证据。

## 现有路由已经做了什么

| 位置 | 实际行为 | 与 PFT 的关系 |
|---|---|---|
| `hepta-agentd/src/config.rs::with_shared_terminal_runtime` | 核对 Agentd identity/generation 与既有 intuition learning sink，禁止重复配置 | 可以复用 owner 注入与生命周期约束 |
| `hepta-agentd/src/runtime.rs::run` | 取出 shared terminal bootstrap，并通过 required task 启动其 owner | 这是实际调用路径，不应描述为只有孤立测试 |
| `hepta-agentd/src/shared_terminal_runtime.rs::SharedTerminalRuntimeOwnerV1` | 有界队列、resident model 所有权、admission 与取消检查、ledger freeze/train/revalidate/publish/load/predict | 当前 resident 枚举只有 Terminal/PenPhase，没有 PFT 宽词表模型 |
| `hepta-agentd/src/neuron_runtime.rs::AgentdNeuronOwner` | 同时持有 NeuronRuntime 和 NeuronInferenceControlPort，tick 通过既定 receipt adapter | 源组合本身不等于已接入 daemon startup；该文件明确声明这一点 |
| `hepta-neuron/src/inference_control.rs::InferenceControlModelPort` | 从 NeuronModelRequest 构造 feature request，核对 returned receipt，拒绝失败、取消、不确定结果 | 是可以复用的身份与终态检查思路，不接受宽词表 PFT logits |
| `hepta-infer-worker-host/src/model_worker.rs::InferenceWorker::run_neuron_features_borrowed` | 检查当前 grant、request、loaded manifest/weights、payload/lease digest、取消、active count、内存预算，再调用 driver | 已有 admission 逻辑必须保留，不能新建一个不经过它的直接执行口 |

相关固定来源：

- [Agentd config](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a088b487b014aac584cd6ba4098d994bde79ddb3/codex-rs/hepta-agentd/src/config.rs)
- [Agentd runtime](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a088b487b014aac584cd6ba4098d994bde79ddb3/codex-rs/hepta-agentd/src/runtime.rs)
- [Shared terminal owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a088b487b014aac584cd6ba4098d994bde79ddb3/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs)
- [Neuron owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a088b487b014aac584cd6ba4098d994bde79ddb3/codex-rs/hepta-agentd/src/neuron_runtime.rs)
- [Inference control adapter](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a088b487b014aac584cd6ba4098d994bde79ddb3/codex-rs/hepta-neuron/src/inference_control.rs)
- [Worker request and loaded model checks](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a088b487b014aac584cd6ba4098d994bde79ddb3/codex-rs/hepta-infer-worker-host/src/model_worker.rs)

## 不能直接套用现有 Q24 feature 输出

`hepta-infer-core/src/neuron_feature.rs` 的 V1 contract 采用 `feature_vector_q24`、`drive_q24` 与 `prediction_q24`，输入和期望输出宽度均限制为 512。worker V1 与 shared V2 也有同一上界。PFT 接口的 hidden 是 128 个 F32，输出为 50,304 个 F64；直接复用旧 output 并放宽其 512 上界，会改变既有量化、尺寸、预算和 receipt 语义。

已核对三个数值实现，不能把它们当作已有 pretrained Transformer 后端：

1. `model_worker_gated.rs` 的 `GatedHeadCpuDriverV2` 明确为 qualification-only，接受预计算 Q24 特征，不能运行 Transformer；其“observed memory”是参数持有量而非 OS RSS。
2. `model_worker_sequence_v3.rs` 是实际有界 Q24 Reader，读取有序行、mask 与坐标；它明确不执行 Encoder，也不认证 producer 或 grant。
3. `model_worker_stem_v4.rs` 运行一次冻结矩阵投影再供多 Cell Reader 共享，但仍是研究用 Q24 projection，不是 pretrained Transformer。其原始 source bytes 与已经转换的数值输入由调用者共同提供；此函数不 tokenize，也不证明二者来自独立可信 producer。

固定来源：

- [V1 feature 类型及上界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a088b487b014aac584cd6ba4098d994bde79ddb3/codex-rs/hepta-infer-core/src/neuron_feature.rs)
- [资格 gated driver](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a088b487b014aac584cd6ba4098d994bde79ddb3/codex-rs/hepta-infer-worker-host/src/model_worker_gated.rs)
- [Sequence Reader V3](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a088b487b014aac584cd6ba4098d994bde79ddb3/codex-rs/hepta-infer-worker-host/src/model_worker_sequence_v3.rs)
- [Projection Stem V4](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a088b487b014aac584cd6ba4098d994bde79ddb3/codex-rs/hepta-infer-worker-host/src/model_worker_stem_v4.rs)

## 当前 PFT 的准确保证

`PftVocabularySameHiddenV1::forward_hidden` 从同一个给定 F32 hidden 计算 base head 与 correction features；组合结果字段已私有，外部 safe Rust 不能将两次调用结果重新拼装。

该函数仍接收调用者提供的 `&[f32]`。它没有读取模型 token 序列，也没有执行 Transformer。head pin 中 checkpoint 与 head tensor 的关系由既有 owner 准入，它不会仅凭这两个摘要重新证明 head 一定来自那个完整 checkpoint。

对固定提交的 Rust source 搜索显示，新的 PFT loader/consumer 当前只出现在自己的实现和 `lib.rs` 导出中，未出现在 shared-terminal actor 或实际 inference worker 调用中。新入口返回 DENY_ALL；不能把它描述成已替换 CURRENT 或获得学习/发布 authority。

## 下一补丁的具体范围

### 1. 添加适配 F32 hidden 与 F64 宽词表的独立契约

在 `hepta-infer-core` 增加独立 PFT inference contract；不要修改旧 Q24 Feature V1/V2 的语义或上界。精确输入身份至少覆盖 request/generation、完整 checkpoint、tokenizer/preprocessor、完整已 tokenized 输入、attention mask、position IDs、输出位置以及 decode/KV-cache 状态（若使用）。数值口径显式记录为当前 F32 输入与权重、F64 base 计算 profile。

hidden 记录必须由配置的真实模型 owner 在对应调用内产生。只有返回一个自带 hash 的可公开构造 Vec 不够；最终组合结果仍需私有字段，生产调用的构造路径应受 owner 所有权与已核对的 request/runtime receipt 限制。摘要绑定是身份检查，不是对不可信 worker 计算正确性的证明。

### 2. 给已选择、已加载的模型补真实 hidden producer

在既有 inference worker 的 admission 路径内增加明确的 PFT hidden 请求分支，复用当前 grant、loaded manifest/weights、reservation、payload、lease、generation、取消和内存检查。真实 backend 必须从它实际加载的 checkpoint 对同一 token 输入执行 forward，并在指定层/位置提取 F32 hidden；不能用 Q24 projection 或预计算 cache 冒充。

这一步是当前最实质的缺口。没有真实 backend 实现前，contract 与 trait 只能是接口准备，不能把 trait 的 mock 实现计作 provenance 闭合。

### 3. 在 Agentd owner 内连接已审核的 same-hidden consumer

在已配置的 owner 内，由模型请求获得的 hidden 直接进入 `load_pft_vocabulary_same_hidden_v1` 所加载的模型。生产 request 不接收任意调用者给定的 base logits，也不应把外部 raw hidden Vec 当作已认证模型输出。

宽词表结果的 transient/resident 字节必须列入既有资源 envelope；最终 actor 输出仍走状态重新验证与取消检查。暂时以只读 advice 身份返回，保持 DENY_ALL，不新增 registry/CURRENT 切换、发布或训练 authority。

### 4. 用真正的边界失败案例验收

需要核对不同 checkpoint/head/vocabulary、不同 input/mask/position、过期 generation/lease、取消期间换模型、非有限 hidden 和超预算输出的拒绝路径。成功案例必须证明固定 checkpoint 的一次真实 forward 与该次消费绑定；可使用授权训练/FIT 输入验证这一工程关系，无须读取 validation 文件。

这些检查验证执行关系与边界，不替代 held-out 泛化、旧能力保护或优化效率证据。只有类型定义、借用接口、摘要一致、Cell 分片留存，均不能单独证明整个学习系统有效。

## 独立 F32 / F64 契约的最小边界表（待实现）

| 对象 | 必须绑定或约束 | 当前代码可复用的依据 |
|---|---|---|
| 输入请求 | request ID、owner generation、完整 checkpoint、词表、tokenizer 与预处理版本；tokens、mask、position IDs、输出层与位置；如启用缓存则绑定 KV 状态及请求链 | 既有 worker request/loaded-model/lease 检查 |
| hidden 产物 | 恰为 128 个有限 F32；来自当前获准加载模型的这一次 forward；内部保留上行请求身份；不能把调用者自填摘要当作执行证明 | 当前 PFT hidden width 与同输入摘要检查；真实模型 producer 仍缺 |
| 数值 profile | 明确输入与权重的 F32 字节来源，以及当前 base 的有序 F64 累加口径；不声称与 Torch F32 logits 逐位相等 | 已发布 head producer 的数值定义与此前 96 行资格 |
| 宽词表结果 | 恰为 50,304 项有限 F64；base 与 corrected 必须是一次组合结果的私有字段，只读导出 | 当前 same-hidden result 及本轮外部 E0451 检查 |
| 内存 | 仅两份 F64 logits 已占 806,864 字节，另有 512 字节 hidden；还须加 head、correction、features、临时张量及 worker 固定开销，不能把这个下界当作总峰值 | 既有 resource reservation/admission；新路径需补足真实预算 |
| 取消与换代 | 在取得模型/lease 时准入，执行后再次核对 generation、取消和模型身份；失效时不返回可用结果 | 既有 shared owner 与 inference worker 的终态检查 |
| 权限 | 初期结果为只读 advice；不改变 CURRENT、registry、学习或发布权 | 当前 PFT correction 的 DENY_ALL 保证 |

实现时需要同时给出跨 crate 的实际构造路线：opaque hidden 类型由持有真实模型的受信 owner 构造，或者通过携带现有准入能力的受检入口构造。不能先公开一个接受任意 Vec 和自填身份的构造器，再把类型名称当成来源证明。若模型 worker 本身不可信，摘要匹配也不能证明该 worker 诚实执行了 forward；那是另一项尚未建立的信任条件。

本表不改变现有 Q24 V1/V2 的 512 上界，也不新建绕过 grant、资源或生命周期检查的旁路。具体执行代码仍待实现，不能据此将生产集成 blocker 标记为已闭合。

