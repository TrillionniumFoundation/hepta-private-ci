# 已有 Encoder / Reader 的精确接线边界

## 结论与证据

Native Replay → Cell 更新已有实际来源、请求、特征与 owner 接线；仍不能把任意 driver 的外供摘要当作权重执行身份。本次沿已有实现核对了具体不匹配，没有把“搜索未命中”当作全仓库不存在的证明。默认分支搜索只用于定位，下列原文重新读取于固定 `d925263cdfd2305befc61bfecf70ab7bebe5c688`。后继 `5e0232689e1847e84ad226885a42c5aeb357bb90` 的两处 Option/Result 修复不改变这些六个文件。

| 源路径 | blob | 实际职责 |
|---|---|---|
| `codex-rs/hepta-neuron/src/shared_encoder.rs` | `de693d7e60bbee25ce132f63c6c93d643e65f5a7` | 实际请求与 driver 输出检查、一次 encode 共享 immutable batch |
| `codex-rs/hepta-neuron/src/bin/hepta-cell-population/models.rs` | `f8ccc8057eb200f8be88d5607e53005ccb2312cd` | population 的非测试 driver 明确是 IdentityEncoder |
| `tools/hcsn/editing_continuation_20261228/native_bridge/rust/lib.rs` | `a655b1ddcb43fec93624add81c7f578f0b443535` | 真实 SharedEncoderDriver 消费已 pin 的 producer frame，执行完整 ACT 投影，不执行 body |
| 同目录 `wire.rs` | `45a0a236e59bd25935d47fa2bdf4525aa1c06c76` | frame/context/projection pin、numeric32、状态/事件/代际绑定、Float32→Q24 |
| `codex-rs/hepta-infer-core/src/pinned_projection_v1.rs` | `865378e0e2119ffceb73d4f56b64d2984e081286` | 完整 pinned Q24 投影与原 cache；不是模型加载或来源授权 |
| `codex-rs/hepta-infer-worker-host/src/sequence_reader_provider_v1.rs` | `a9e2eea9894ddc5b2218e4ac9d106c8aed5cc026` | 实际 Reader、immutable feature sequence、runtime、FinalUse/inference.control 消费 |

这是只读源码审查。没有执行新模型、复投四种子、触碰原 Mac 请求或运行 Rust。

## 直接插入 HCSN driver 的最小反例

`EventStemDriver::new` 从原 frame 构造唯一 request：

- request_id 为 `hcsn-event:{frame_sha256}:{row}`；
- generation 来自原 frame context；
- input_features_q24 是完整 frame.inputs 的 Float32→Q24；
- encoder_digest 联合原 body/head source pins 与实际 projection digest。

`encode` 要求传入 request 与这个完整 request 相等，否则 Rejected。新 Native 入口使用原 durable request ID、完整 TurnStartParams bytes/256 与当前真实 SharedEncoder owner 的 generation。例如合法 Native ID `native-cell.actual` 已与 HCSN ID 不同，即使其他数值偶合也不能直接替换。重贴 request_id、input_digest、frame context 或 generation 会破坏原输入关系，不是修复。

这不否定原 HCSN 桥：它承诺消费 independently pinned 的既有 frame，未承诺接受任意新文本或执行 body。构造器的预期 bytes/context 也不是当前许可。

## Producer 与输入 profile 仍需真实装配

`Frame::decode` 要求 1..64 steps、每步 32 个 numeric 输入、width 1..1024、完整 hidden shape。它不是 TurnStartParams tokenizer。Native byte profile 最大 4096 bytes；不能任意分块、截尾或补零后宣称仍是原已批准 profile。若选择新的 preprocessing，需要独立明确的 profile、完整原输入绑定与 producer 的真实执行结果。

EventStemDriver 取 frame 中已经生成的 hidden，再执行原 PinnedQ24Projection。上游 body 计算与此时的投影是不同工作。Native `encoder owner_calls=1` 不能解释成执行了一次 foundation-model body；真实上游执行身份、checkpoint、session、状态、来源、时间和成本应另行保留。

PinnedQ24Projection 把完整权重/偏置纳入实际 digest，使用有界 i128 累加、Q24 ties-even 与 bias，但原代码明确不载入 pretrained weights、不验 CAS 签名、不验 source grant、不授权物理推理。source width≤1024、output width≤512 也不代表 learning contract 允许这些维度；当前 native learning contract 仍限 64 features / 16 actions。不能裁去原实验维度或改上限来宣称兼容。

## Reader 是现有真实消费者，不能旁路其 owner

`SequenceReaderProviderV1::bind` 绑定真实 LoadedSequenceHead、原 ImmutableFeatureSequenceV3 与 selected runtime；要求原 wire 总长度≤512，检查完整 head/sequence compatibility 与 attention-pair cap，再从实际材料构造 model manifest/runtime/source binding。

`run_authorized` 通过原 NeuronMicrobatchWorker feature V2、DurableInferenceControl、SignedFinalUseGrant 与实际资源 sample。backend 在计算前重验 sequence expiry，执行原 evaluate_sequence_heads_v3，并保留结果和资源回执。这条消费者路径确实存在。

它消费已 admitted 的 feature sequence 和 Reader artifact，不接受原始 Native 请求或 ridge CellHead payload。将 ridge rows、Native bytes 或其他输出含义直接塞入，会更换原 head/sequence/runtime 合同；绕过 FinalUse、lease、generation、journal 来接通会丢失已有 owner 约束。

## 最小后续条件

1. 真实宿主选择并载入完整 shared_base/adapter 与 tokenizer/preprocessor/runtime，保留 actual bytes、完整 identity 和使用权限；执行对象须由这些材料构建，而非 caller 声明任意摘要。
2. 明确 runtime 接受的输入 profile，绑定本次原 request、完整输入、source scope 与真实当前 generation。事件模型应由原 producer 按 checkpoint/session/state/事件区间实际生成 frame；不能从旧统计重建 hidden。
3. 输出到 Cell contract 的 projection 经过原 owner 与数值身份检查，使用完整有序算子和合法宽度；batch 由真实 SharedEncoder owner 产生，不重标旧 batch。
4. 新权重独立资格、原 publication/ACK/readback、active-head adoption 和下一次 FinalUse 保持独立。原 selected action/context 评价不能替代新参数资格。

如果实现的只是有界 affine projection 的 artifact-to-execution 绑定，它可以是诚实有用的数值 backend，但不能被命名为已加载 pretrained body 或学得自然语言能力的证据。现有事件模型桥提供真实 producer-frame 范例，仍需上述材料与调用装配才能成为普通 Native 文本 provider。
