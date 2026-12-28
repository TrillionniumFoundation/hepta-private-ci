# 当前 main 四模态外部模型与 decoder 接合审阅

固定源：`TrillionniumFoundation/hepta-private-ci@a09f6a410113eea200c5d4651d1c61d8dc7e0fea`。本稿是定向源码与一次只读能力投影的审阅；源码候选、测试源和验收向量均未编译或执行。普通 refs、模型文件、已部署 provider、既有研究证据均未修改。

## 1. 结论与范围

当前仓库不缺一切真实模型调用代码：已核到**文本 App Server、图像 Images API、音频 Realtime** 三条外部模型调用路径。它们具有实际网络客户端和返回事件处理，不能一概称为 synthetic fixture。另一方面，当前已审 NDU/MP1/shared-encoder 链并没有把这三条路径组成同一完整四模态生成程序，也没有已确认的视频生成 backend 或四模态 conditioning adapter。源码存在、模型现在可用、固定模型身份、NDU 接线和自然样本质量是不同事实，不能互相替代。

| 模态 | 本次确证的实际源路径 | 已读测试/fixture 的含义 | 本次可用性结论 |
|---|---|---|---|
| text | `AppServerModelDriver::run_once` 经指定 Agent/App Server 发 `UserInput::Text`，观察匹配事件并累积文本 | `ModelDriver` 的 `loads_runs_and_unloads_exact_model_tuple` 使用固定返回的 `Driver`；不是实际付费模型 receipt | 源码已实现 hosted 调用；未取得当前具体 Agent/model 的 readiness |
| audio | Core Realtime 建立 WebSocket/WebRTC，接收 `RealtimeEvent::AudioOut`，支持明确 output_modality/voice/protocol | `RealtimeCallClient` 内置测试的 `CapturingTransport` 返回固定 SDP，`DummyAuth` 是测试对象 | 源码已实现外部音频路径；本轮未建立会话、未验证当前认证或模型可用 |
| image | image-generation extension 的 `CodexImagesBackend` 取当前 provider/auth，创建 `ImagesClient<ReqwestTransport>`，发送 generate/edit | image tests 验参数、请求、引用与输出包装，不能当实际生成完成 | 源码已实现外部图像路径；本轮未调用 imagegen，也未验证当前 provider 可用 |
| video | 在本次已列出的 NDU/worker/main 定向目录、明确模型符号检索中，未找到接入此链的具体视频生成 backend | MP1 的 video slot/digest、合成实验中的第四分量不是视频 decoder | 未确认；不是对全仓库、所有部署和插件不存在视频模型的全称断言 |

表中三条源路径分别见 [codex-rs/hepta-infer-worker-host/src/native_app_server.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-infer-worker-host/src/native_app_server.rs)、[codex-rs/core/src/realtime_conversation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/core/src/realtime_conversation.rs)、[codex-rs/ext/image-generation/src/backend.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/ext/image-generation/src/backend.rs)。完整逐字文件与 SHA256 见本包 `SOURCE_INVENTORY.json`。本次没有使用生成工具来试探可用性。

E64 已有公开聚合记录报告 16 个自然 context、四模态各 16 次 encoder forward、`16×4×768` bank；当前 main 的 [experiments/multimodal_output_portfolio/native_joint_20261223/README_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/experiments/multimodal_output_portfolio/native_joint_20261223/README_ZH.md) 与 `SCOPE.json` 明确引用这一旧研究成果，同时明确未重新取回私有媒体包。本轮保持这一历史范围，不再搜索 E64 私有包，也不将本次源码审阅写成重新接受 64 次 forward 或自然四模态输出。

## 2. 文本：有真实 hosted 调用，缺的是指定部署与状态 conditioning

[codex-rs/hepta-infer-worker-host/src/native_app_server.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-infer-worker-host/src/native_app_server.rs) 中的 `NativeWorkerConfig` 需要绝对 Agentd socket、Agent ID、generation、model、timeout。新调用检查 owner ready/fenced、精确 generation 和 App Server home，建立 ephemeral read-only thread，要求返回 model 等于指定 model，再用 `TurnStartParams` 发送一个 `UserInput::Text`。函数具备真正的 provider 调用，不是仅返回固定 digest。

该路径还要求外部 `TurnStartAuthorizer`；将现有授权对象复用，不应新造 authority 或删除原检查。实际 `turn/start` identity 和 durable inference journal 用于防止未知结果重新派发，事件流丢失保持 indeterminate。文本成功返回依赖当前调用的匹配终态和 owner 检查；它不是一个能直接吃 Hepta Q24 latent 的 decoder 接口。

[codex-rs/hepta-infer-worker-host/src/native_cli.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-infer-worker-host/src/native_cli.rs) 的实际参数还包括 `--profile native-app-server`、journal、stable request ID、maximum-in-flight、final-use-authority-config；旧文档的简化命令未包含这一当前必填参数，**不能原样当成可派发请求**。本包没有填造 Agent ID、socket、model 或 authority 配置。缺这些当前绑定时，不试探猜测 socket，也不以创建 thread/turn 代替 readiness 查询。

`ModelManifest` 是另一条本地注入 driver 接口：七个字符串 digest 与 maximum_tokens 经语法验证后传给 `ModelDriver::load/run/unload`；本身不读取真实 weights、tokenizer 或设备文件。其测试 `Driver` 返回常量内存、tokens 与输出 digest，`NeuronFeatureDriver` 返回全一 drive/全零 prediction。这些测试验证绑定和生命周期，不证明自然 decoder。依据：[codex-rs/hepta-infer-worker-host/src/model_worker.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-infer-worker-host/src/model_worker.rs)、[codex-rs/hepta-infer-worker-host/src/model_worker_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-infer-worker-host/src/model_worker_tests.rs)。

正式 implementation map 与 dossier 同样保留 local weights/device driver 未闭合项，见 [docs/modules/inference.worker/IMPLEMENTATION_MAP.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/docs/modules/inference.worker/IMPLEMENTATION_MAP.json) 和 [qualification/module-execution-dossiers/detail/inference.worker.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/qualification/module-execution-dossiers/detail/inference.worker.md)。本次不把这些旧文档当作当前所有代码缺失的唯一证据，而用上述实际调用点交叉确认。

## 3. 图像：真实 Images API 路径，但不是共享 latent decoder

已完整读 `backend.rs`、`extension.rs`、`tool.rs` 的相关调用链及测试来源：

- extension 按当前 provider 是否 OpenAI/要求 OpenAI auth/使用 actor authorization 决定是否暴露工具；这个布尔条件是**配置匹配**，不是在线认证与剩余额度证据。
- backend 每次从 SharedModelProvider 取 api_provider/api_auth，并用真实 Reqwest transport 调 `generate`/`edit`。
- tool 将请求 model 固定为源码字符串 `gpt-image-2`，输入是 prompt 与可选的至多 5 个图像引用；没有 shared-feature/Q24 tensor 参数。
- 无引用时发 Generate；有引用时发 Edit；两种图像选择机制冲突会拒绝。响应取第一份 image data，缺失即失败，保留 failed/completed 事件与可选保存路径。
- executor 文件分支对解码图像有 32 MiB 上界；这一界不是自然四模态程序的统一总预算，不能借它放宽本任务已有数值/资源帽。
- `num_last_images_to_include` 源注明仅为 best-effort 最近窗口；若用于严格实验，应绑定明确原图像身份，不将最近若干张的顺序充作固定 causal 输入。

来源：[codex-rs/ext/image-generation/src/backend.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/ext/image-generation/src/backend.rs)、[codex-rs/ext/image-generation/src/extension.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/ext/image-generation/src/extension.rs)、[codex-rs/ext/image-generation/src/tool.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/ext/image-generation/src/tool.rs)、[codex-rs/ext/image-generation/src/tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/ext/image-generation/src/tests.rs)。

不能为该 hosted 模型伪填本地 weights SHA；模型别名与不可见服务端 revision 不能视为固定权重。若下一步采用它，只能如实登记 `HostedOpaque` 的 provider/requested-model/client-source identity，并记录服务端实际提供的版本信息；没有提供时保持 unknown。它可以用于明确的新外部程序评估，但不能直接继承原固定本地模型的梯度、参数范围或误差保证。

## 4. 音频：真实 Realtime 客户端，必须另外确定有限终端切片

[codex-rs/core/src/realtime_conversation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/core/src/realtime_conversation.rs) 的 `start_inner` 实际走 WebSocket connect，或通过 model client 创建 WebRTC call，或挂接已明确给定的 existing-call。它维护 audio/text 队列、response/handoff/cancel 状态并将 AudioOut 事件送回 session。源码默认模型名字为 `gpt-realtime-1.5`，Frameless V3 另为 `gpt-live-1-codex`，还允许明确 override；这些是源码默认值，不是本轮已选/已可用模型。

[codex-rs/app-server-protocol/src/protocol/v2/realtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/app-server-protocol/src/protocol/v2/realtime.rs) 给出真实可复用的 typed 请求：thread、output_modality、model、voice、protocol version、transport；audio chunk 携带 data、sample_rate、num_channels、samples_per_channel、item_id。不能只保存音频转录文本后称 audio decoder 已完成。

[codex-rs/codex-api/src/endpoint/realtime_call.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/codex-api/src/endpoint/realtime_call.rs) 的 create 路径会真实 POST。源码专门注明 WebRTC 连接建立即可开始推理，因此 `create/start` **不是纯 status/readiness 操作**；本轮没有调用。其内置单元测试用 CapturingTransport/DummyAuth 返回固定 SDP，不能报告为真实音频生成验收。

接 NDU 的最小新增语义是：固定请求响应窗口、最大样本/字节/时长、模型与 voice/protocol、完整 AudioOut 顺序和终态，明确取消/截断/缺块的处理。原函数的音频时长辅助计算按每样本两字节换算，但不能用此一处辅助逻辑代替完整输出 codec/endianness 契约。新适配器须以真实协议绑定的 dtype/codec 解析，然后保留原编码字节与明确的规范化 PCM artifact。

## 5. 视频与四模态 joint owner 的边界

已读 [codex-rs/hepta-ndu/src/modality_portfolio.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-ndu/src/modality_portfolio.rs)、[codex-rs/hepta-ndu/src/modality_portfolio_protocol.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-ndu/src/modality_portfolio_protocol.rs) 与 [codex-rs/hepta-ndu/src/modality_portfolio_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-ndu/src/modality_portfolio_tests.rs)。MP1 固定顺序 text/audio/image/video，`CHOOSE` 只接完整五动作数值表，选中后扣除既定结构费用并进入 AwaitRefinement/AwaitOutputs。REFINED 验选中模态与未选 latent 不变；EMITTED 验四个非零 digest、version 和 joint_digest，然后 sealed。**协议源码明说 bridge 不执行 kernels。**

这些实际测试以 `b"t"`/`b"a"` 等字符串 hash 作为 latent，`b"actual selected update"` 作为更新，甚至将 latent digests 本身当 output digests 传入。它们是有效的 owner 状态机测试，但绝不是四个媒体 decoder 的实际输出。video slot 存在不能证明视频模型存在或可调用。

固定 MP1 profile 的 init=3584、decoder 总和=330240、每次 refine=8704、最多两次、总预算351232，是该研究 profile 的结构账。使用真实 hosted 三模态或新视频模型时，不能将这些常数冒称实际 MAC/延时，更不能在没有新费用合同的情况下据旧表声称 NDU 收益。原 owner 保留；新 profile 需明确自己的服务成本/实际时间与模型边界，不能静默改原 profile。

[codex-rs/hepta-ndu/src/feedback_generation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-ndu/src/feedback_generation.rs) 同样只完成 Emit/Refine owner；[codex-rs/hepta-ndu/src/generation_rollout.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-ndu/src/generation_rollout.rs) 消费已经完成的 rollout TSV 与 measurement/support，明确 `DENY_ALL`，不是 decoder 执行器。自然模型路径必须先实际执行，再由这些既有接缝记录结果；不能把预测输出或空 receipt 提前确认。

本轮没有找到与该链相接的具体视频生成调用。搜索结果为空或命中 `SupervisorAction` 等词片段均保留为检索证据，不用它证明全仓库不存在任何视频能力。

## 6. 已有 encoder/typed state 接口：只核边界，不重复 Root 数值审阅

[codex-rs/hepta-neuron/src/multimodal_stem.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-neuron/src/multimodal_stem.rs) 已有具名 `ModalityInputV1`、`MultimodalStemRequestV1` 和 `MultimodalStemOutputV1`。manifest 顺序决定输出拼接；缺失模态填零投影并在最后追加 0/Q24 缺失 mask。source、manifest、stem digest 各有不同含义。

每个 projector 的 dense 权重项数上限仍是262144；768×768=589824不合法。若需要保持下游旧512输入界，一个**仅表示合法维度、尚无权重的**方案是各768→127：每个97536权重，四份投影508维加4mask=512。各768→128虽每个合法，但四份加mask=516，超过旧 `NeuronFeatureRequest` 的512界，不能悄悄送进旧API。SharedEncoder自己允许4096，这不自动改变旧消费者的512界。

这里的 dimension 方案不是 learned projection；必须提供确有来源的权重与生成/训练记录。identity、截取前若干维、补零或随机矩阵都不能改名为已训练 adapter。stem 当前 Q24 affine 末除法是整型截断语义；也不能把另一条 F32→Q24 RNE 原语的舍入方式无声套在 stem 这一层。

[codex-rs/hepta-neuron/src/shared_encoder.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-neuron/src/shared_encoder.rs) 已有 `SharedEncoderDriver::encode`、`SharedEncoderOwnerV1::encode_for_cells`、`SharedFeatureBatchV1`。它对一次输入调用一个外部注入 driver，再验 generation/encoder/input/output digest 和范围、共享不可变特征。这是可复用接口；没有因此自动实现外部 pretrained encoder 或自然 decoder。

模态与 identity 必须显式接合：

| 域 | 顺序/含义 |
|---|---|
| E64 聚合 bank | text, image, audio, video |
| MP1 owner | text, audio, image, video |
| generation rollout bit | text=1, image=2, audio=4, video=8 |
| 新 contract | 用名称查找；内部输出按 MP1 排列；不得依靠原数组位置 |
| feature_digest | 特征字节身份，不等于完整控制状态 |
| MP1 joint_digest | 四 latent 的摘要，不包含完整预算、phase、counts、model/target versions |
| 完整 state_digest | 需绑定公开状态、budget、deadline/clock、counts、phase、model/target/selector版本；session identity另存 |

这些约束也由 [experiments/multimodal_output_portfolio/native_joint_20261223/INTEGRATION_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/experiments/multimodal_output_portfolio/native_joint_20261223/INTEGRATION_ZH.md) 明确记录。本稿没有把新私有 typed bridge 当作已 merge 到该固定 main 的模块。

## 7. 为什么共用 embedding 不能直接交给各 decoder

共同语义空间解决向量对齐，不保证与生成器的 token、codec codebook、VAE latent 或时空噪声状态同型。下一实现只允许两个明确路线：

1. **公开语义计划路线**：由已有固定状态/actor产生可审的具名语义计划，再通过固定 formatter 构造 text/image/audio API 的合法请求；formatter不称 learned projection，所有额外步骤与费用入账。
2. **已训练 conditioning 路线**：从真实 encoder/stem/shared 输出，经有来源的参数化 adapter 映射到选定 decoder 的真实条件格式；冻结输入维度/normalization、权重、输出 shape/dtype、版本与训练证据。

两条路线都保持 owner 实际先选后付费/执行、晚揭示公开观察。不得从隐藏标签补足 actor 输入，也不得以新的 privileged decoder 数据回填旧策略。自然视频 backend 未定时，不能用静态图复制、embedding bank、合成 token 或第四个 digest 填满四模态完成条件。

## 8. 本轮实际只读能力观察

只调用一次 `h.effective_config`，完整原返回已留本包。它的 schema 为 `hepta-effective-config-v1`，明确说只给 loaded policy 的 flags/counts；`target_probe_performed=false`。返回七个既有 host alias及执行/文件权限配置，不含当前模型列表、provider auth readiness、Agentd socket/Agent ID、模型路径或 GPU 实测。

当前 h 的相关注册能力是模型文件/snapshot inspection/list/query/read；这些是 retained artifact inspection，不是 resident generator readiness。未调用其 snapshot list 来把存档模型误报为在线服务。没有普通 h 下的具名 decoder status工具，也没有当前选定 Agent 绑定供安全调用 `AgentdClient::health/capabilities`。因此**当前 backend availability 保持 unknown**，不是 unavailable，更不是ready。

此前 fresh Colab/Kaggle readiness已经另包交Root，本轮没有重复调用、解锁、修改凭据或创建任务。云认证状态不决定仓库有无上述 hosted API 源码；反过来，源码存在也不消除云/当前 owner 的实际阻断。

## 9. 可直接编码的最小 adapter 合同与本包源码

`NATURAL_DECODER_ADAPTER_CONTRACT_V1.json` 定义输入、状态、两类 backend identity、按名称的 conditioning/output bindings、原响应留存、terminal/partial/unknown规则和费用分账。它不是部署 manifest，所有真实模型/owner槽位仍待已有 owner 提供。

新增 `decoder_completion_join_v1.rs` 是290行纯 receipt join候选；对应249行测试源有17个固定synthetic contract test。两件**未注册到 crate、未编译、未执行**。候选只做：

- 仅当前原MP1 `AwaitOutputs` / `EmitAll` pending 可进入，Refine pending拒绝；四个具名返回的单射/全集检查，固定输出为MP1顺序；
- session/pending version、完整 state、request、每模态 conditioning 和 backend binding一致；
- 所有返回实际 observed terminal且Succeeded，否则拒绝整体完成；
- UTF8、明确 raw PCM/RGB/video布局的长度与整数溢出检查；
- 各输出和总字节帽、对实际完整输出字节重新计算digest；
- 返回四个digest，供调用者在原MP1 pending态中调用EMITTED。

本地 `LocalPinned` 要求真实权重/runtime/device pins。HostedOpaque仅绑定已请求的 provider/model/client source，不填造服务端weights；未知revision不能继承固定模型保证。该函数不签发authority，不判断provider诚信，不代替实际调用证明，不计算NDU，也不写owner。所有partial receipts由调用者先完整留存，join失败不得填零确认或自动重派。

原图像通常返回压缩图片，Realtime返回分块协议。候选的raw格式是**明确后处理后的规范artifact**；接线时需同时保留provider原响应/原artifact及经过已固定postprocessor生成的规范artifact。不能抹掉原始文件，也不能将语义转录或预期值当真正音频/视频。

## 10. 有意义的验收向量与下一实际输入缺项

`ACCEPTANCE_VECTORS.json` 区分三层：
- 本包17个纯completion测试，全部synthetic，未执行；
- F32/layout/state的边界向量提案，包括名序变换、缺失mask、NaN/Inf、wrong shape、512/516界、版本/预算状态区分；
- 真正自然样本验收，要求后续提供已授权原输入与已选decoder，当前actual=null，不能用前两层填该项。

自然样本最小一次合同应为固定有限输入、固定四个decoder/adapters与资源帽，在同一真实控制路径各输出完整artifact和失败前缀；每次query/decoder/postprocess实际计数、CPU/wall、provider计量和原模型逻辑预算分列。保持全部同一episode的跨模态相关观察，不把不同样本拼成“同一joint输出”。只有实际终态全接合后才评估语义质量/风险/NDU，不能从layout通过推出收益。

当前阻断可以具体列为：

1. 一个来自已有owner的当前 text/image/audio provider/Agent绑定与只读 readiness证明，避免读凭据和猜路径。
2. 被选定的自然视频执行 backend及其公开参数/输出/取消/终态契约。
3. 真实 encoder/stem/shared状态→每decoder条件的明确adapter；若为learned必须有真实权重来源。
4. 固定自然样本/任务目标与输出验收标准、实际费用/服务clock合同；旧MP1结构账不自动适用新模型。
5. 原响应到规范raw artifact的后处理契约与原/规范双pin。

这些是已定位的实际接线输入，不是要求重新跑已有encoder、旧HIA、旧owner或当前数值测试。没有这些事实，本轮不会构造一个返回四个假artifact的“全模态执行器”。

## 11. 本轮操作与证据边界

本轮仅Git固定源读取、工具元数据与一次effective-config只读投影；0模型、0下载、0GPU、0encoder、0decoder、0训练、0编译/测试、0新H进程、0凭据读取/变更、0普通refs写。报告中的模型字符串来自固定源码，不是推荐、最新版本判断或新的部署接受。

原始工具返回、每个源的完整UTF8及wholeSHA256、固定tree/commit关系和检索结果均随包保全。审阅范围在 `READ_SCOPE.json` 中逐项区分“完整文件取得”与“关键函数语义审阅”；未声称通读仓库所有文件。所有新增源码的actual/test槽均为null。
