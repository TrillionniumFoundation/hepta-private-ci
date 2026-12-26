# 四模态 Encoder / Decoder 与 Hepta 生产调用链：定向源码审计

## 结论与固定边界

固定 main `e0f15093e1411aae4421ff3db32a60bd2f550029` 与 research `5f0ba79111f34e02966fa874678ecbac79bd134b`（`research/ndu-completion-control-20261219-ec2b`）。这是这些已观察提交的结果，不声称后续 main 没有变化。

**已存在真实的 Q24 投影、非线性分类头、图像服务请求和音频实时传输代码；本次核到的 Hepta worker 主入口仍只接收文本，没有形成四种原始模态经共享 Encoder、Cell/NDU 决策、各模态 Decoder 到完成回执的统一生产路径。** Research 已增加实际调用循环和完成接口，不能把这些正常源码进展抹去；也不能仅凭四模态名称、库 API 或有限 fixture 把未接通的路径标为完成。

本轮无 H、Cargo、测试、模型、FFI、宿主写入或 ref 变更。所有判断来自固定 Git 源码；历史实验只按其已声明范围引用。完整语义读取 36 个对象、373,576 字节；另 8 个较大对象只读了明确列出的相关函数范围，虽已取得并核验全文件字节，**不记为全文件语义读完**。准确文件/范围见 `SOURCE_COVERAGE.json`。

九个核心子树的完整 inventory 共 **702 个 path@ref**，不是 702 个语义已审文件，也不是全仓 inventory：675 行仅库存、16 行本 ref 全文语义、1 行本 ref 部分语义、10 行与已读另一 ref 的 blob 相同但没有重新声称其 caller 已审。两分支四个共同核心 crate 有 43 个不同文件、65 个 research 独有文件、1 个 main 独有文件。全仓递归树未取得；vendor、generated、二进制模型、重复研究回执、压缩归档不因枚举到就计入语义覆盖。

## 四种模态：真实输入、参数来源、输出与证据

| 模态 | 本轮读到的实际输入与前处理 | 实际参数 / 权重来源 | 已实现输出路径 | 测试证据及尚缺边 |
| --- | --- | --- | --- | --- |
| 文本 | Hepta CLI 从 stdin 读 UTF-8 prompt；Native `run_once` 明确构造一个 `UserInput::Text`。独立 MiniLM qualification 有真实 tokenizer → ONNX → mask-mean → L2，最多 128 token、384 维、native batch 1。 | Native CLI 使用调用者 `--model` 与 AppServer/provider；该入口不把远端权重 SHA 当成已知。MiniLM 源明确钉住模型 revision、tokenizer 与 ONNX 的 bytes/SHA，见下节；不是示意 hash。 | 主分支 Native 是文本 turn/start 与终态观察；research CLI 才有固定 text/JSON generation profile v1/v2。MiniLM 路径产 embedding，不是文本 decoder。 | 当前 CLI 源码可直接定位，未新跑模型。MiniLM 当前存在确定源闭包缺失；修复后仍须实际环境/数值/资源验证。MiniLM 尚未因此自动接入 Hepta worker 的共享特征与完成路径。 |
| 图像 | 通用 Codex `LocalImage` 真实读取 bounded bytes，image crate 做 decode/resize/data URL；这是真 codec 前处理，不是 learned image encoder。共享 Stem 另收 caller 提供的 Q24 向量。 | 图像扩展代码固定请求 model 字符串 `gpt-image-2`，通过当前 provider/auth 调 Images API；本地源码没有该远端权重的逐字身份。TaskHead 的权重文件是调用者提供的受验证 manifest+F32 张量，不等于已附带图像 backbone。 | `CodexImagesBackend.generate/edit` 真正调用配置的 ImagesClient；工具可返回 base64，另尝试保存图片文件。代码存在，但不经过本轮核到的 Hepta `GenerationWorkerSession` / MP1 完成消费链。 | 图像扩展 10 个源码测试验证请求构造、选择器拒绝和结果封装；结果样例 `cG5n` 不证明神经生成。未取得本轮真实图像 decoder/资源/Hepta completion 联合通过证据。 |
| 音频 | 通用输入支持 `Audio/LocalAudio`；本地文件限 50 MiB，wav/mp3/m4a/webm/ogg → data URL。音频工具有真实 base64/MIME/时长处理；Realtime 接口明确 data、sample rate、channels、samples、item id。 | Realtime 经实际配置的远端 provider/模型会话；没有把 ASR encoder 或 vocoder 的本地权重身份交给 Hepta Stem。类型字段和音频 codec 函数不补足这个身份。 | 真实 WebSocket/WebRTC/sideband 音频输入与 AudioOut 转发已存在；这是远端服务传输。当前 Hepta CLI 不提交 `UserInput::Audio`，正常 worker crate inventory 也没有把研究 audio overlay 当作已集成模块。 | audio preparation 4 个源码测试是格式/失败替换；已读 realtime 单个完整测试用本地服务器回传固定 `AQID` / `BQYH`。未证明真实语音模型质量。原实时队列满会 drop 输入帧且返回 Ok；接入精确模型消费账时必须明确该帧未被模型接收。 |
| 视频 | 共享序列中有 Video modality 与时间/空间坐标；这能约束已给出的数值序列。固定 `UserInput` enum 没有 Video variant。 | 在本轮已审 Hepta worker、Neuron 与输入协议范围，没有识别到原始视频解码 → 已钉 checkpoint 的 video frontend → 共享特征的完整 producer。 | 已审范围没有实际 video decoder/muxer → 有界完成回执调用边。不能由坐标或枚举推导视频生成功能。 | 没有核到对应真实视频端到端原件。此处是限定源码范围的缺项，不是对仓库所有插件、实验或未读路径作全局不存在证明。 |

主要源码：[主分支 worker CLI](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/codex-rs/hepta-infer-worker-host/src/bin/hepta-infer-worker.rs)；[research worker CLI](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5f0ba79111f34e02966fa874678ecbac79bd134b/codex-rs/hepta-infer-worker-host/src/bin/hepta-infer-worker.rs)；[UserInput](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/codex-rs/protocol/src/user_input.rs)；[local_media](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/codex-rs/protocol/src/local_media.rs)；[image tool](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/codex-rs/ext/image-generation/src/tool.rs)；[image backend](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/codex-rs/ext/image-generation/src/backend.rs)；[audio preparation](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/codex-rs/utils/audio/src/lib.rs)；[realtime protocol](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/codex-rs/app-server-protocol/src/protocol/v2/realtime.rs)。

## 逐边调用证据与断点

### 1. 原始输入与数值特征不是同一项已证明的转换

主 CLI 的 51–55 行只读 prompt 字符串，`native_app_server.rs` 的 621–627 行把它包装为 Text。Research CLI 93–120 行新增 `run_generation` / `run_generation_exact_candidate`，仍消费字符串与 text/JSON profile，没有从这里构造 SharedFeatureBatch、Numeric Cell provider 或媒体 frontend。原 final-use authority、claim、dispatch 和终态观察应继续复用，不能另建旁路 owner。

`model_worker_stem_v4.rs` 49–64 行准确声明：输入同时含 source bytes 和**已经类型化的数值输入**；本入口不 tokenize source bytes，也不证明外部转换的真实性；其操作计数排除 tokenizer、上游数值转换与 OS RSS。源码实际执行固定 Q24 矩阵，具有完整权重 digest、ties-to-even/饱和与预算检查，这部分是真运算。它不会因为保存了 `tokenizer_digest` 就执行那个 tokenizer。该 V4 的界是最多 256 rows、输入/输出宽度最多 512、encoder MAC 最多 2,000,000；不要与另一 `multimodal_stem.rs` 的 32 modalities / 4096 输入宽度 / 1024 输出宽度上限混成一个接口。

`shared_encoder.rs` 的 request 直接含 `input_features_q24`，driver 由外部注入；实现确实一次 encode 后用 Arc 给多个 Cell，但其 7 个测试中的 FakeDriver 固定返回数值，不能证明存在原始媒体 encoder。另一个 `pinned_projection_v1.rs` 的非零矩阵是实际算术，fixture 的 `pinned-modernbert-weights` 是字面摘要来源，不是 ModernBERT checkpoint。三者的实际职责必须分别保留。[physical Stem](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/codex-rs/hepta-infer-worker-host/src/model_worker_stem_v4.rs)；[shared encoder](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/codex-rs/hepta-neuron/src/shared_encoder.rs)；[pinned projection](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/codex-rs/hepta-infer-core/src/pinned_projection_v1.rs)。

### 2. 有分类头与多模态标签，不等于已有四个 Decoder

`task_head_native.rs` 接受的 known mask 包含 text/image/audio/video/ui_event，但当前 manifest 必须固定为 text/image 拼接、乘积、绝对差和 cosine 的 feature layout，required mask 是 `0b11`，`zero_state_only`、`SHADOW_ONLY`、`DENY_ALL`。真实计算是带 gate/GELU 的低秩残差分类头，结果为 logits、probabilities 与 task class；不是图像、语音或视频输出。10 个源码测试含非零参数和独立 Torch 数值对照、全维最后特征参与、坏 identity 与 nonfinite 拒绝；它们证明目标运算与门的测试意图，不能代替上游 encoder 或下游 decoder 的实际验收。[TaskHead](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/codex-rs/hepta-neuron/src/task_head_native.rs)；[TaskHead tests](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/codex-rs/hepta-neuron/src/task_head_native_tests.rs)。

`model_worker.rs` 的原 ModelDriver / NeuronFeatureDriver 已实现 grant、load、运行与内存计费约束；965–982 行仍把部分 experimental physical batch dispatch / shared driver 放在 cfg(test)，并明确等待独立 artifact loader 与 signed FinalUse。公开 sequence/Q24 运算并没有自动解除这个限制。[model worker](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/codex-rs/hepta-infer-worker-host/src/model_worker.rs)。

### 3. 原 MP1 Owner 可复用，但其输入分数不能凭空成为真实 continuation value

主分支 `modality_portfolio.rs` / `modality_portfolio_protocol.rs` 有真实四输出状态机、Emit / Refine 选择与 ACK、共享预算消费。其配置预算 351232、init 3584、四 decoder 费用 [6656,69632,53248,200704]、refine 8704 是这个有限协议的声明值，不是当前四个真实 decoder 的资源测量；候选 Q 分数仍由调用者提供。它不执行 learned frontend/decoder，也不从这些数字训练完整 future law。

`native_joint_20261223/INTEGRATION_ZH.md` 明确保留实际 task/head/model adapters 的未完成状态；对应 experiment 配置明确 `is_real_multimodal_training=False`。因此应复用原 MP1 owner 及 research 已完成的 scope / action / Emit / cost adapter；下一步补真实 producer 和输出消费，不再添加另一个只传同名分数的框架。[MP1 owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/codex-rs/hepta-ndu/src/modality_portfolio.rs)；[MP1 protocol](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/codex-rs/hepta-ndu/src/modality_portfolio_protocol.rs)；[native joint integration](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/experiments/multimodal_output_portfolio/native_joint_20261223/INTEGRATION_ZH.md)。

### 4. 图像与音频服务的真实存在，尚未补上 Hepta 完成与成本绑定

图像工具调用真实 ImagesClient，然后把返回的 b64 与可选 saved_path 返回给工具层；这不同于调用 Hepta 的完成验证器。可复用该客户端，但要明确最终 output bytes、是否已持久保存、媒体格式/尺寸、decoder/model/runtime 身份、费用和 owner final-use 的一笔绑定。远端服务只给模型名时，不应伪造精确 checkpoint SHA；若某个 Hepta profile 要求该强身份而服务不提供，须在该 profile 上拒绝。

Realtime 的 `audio_in` 在队列 Full 分支记录 warning 并返回 Ok（734–757 行）；这是目前服务的显式背压策略。未来精确消费协议不能把 enqueue/drop 都记成“模型已消费”。必须保留 accepted/dropped/failed 的真实分界和输出分片终态；语音质量、音频波形可解码与终态输出完整性需分别验证。这个建议不把现有 Codex 实时策略擅自判成 bug。[realtime implementation](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/codex-rs/core/src/realtime_conversation.rs)；[realtime request handlers](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/codex-rs/app-server/src/request_processors/turn_processor.rs)。

## 一个确定且很小的源码闭包缺陷：V6 MiniLM 缺失 V2 描述文件

两固定分支的 `qualification/memory-cell-v6` 指向同一完整 tree `ca466b2087e847de003e308a36a62e9a6e8c051f`。该 `v6/encoder.py:75–76` 在读取任何 cache source 并判断是否为 multilingual 之前，无条件读 sibling `memory-cell-v2/MODEL_SOURCE.json`。两分支 qualification 完整顶层 tree 都没有 memory-cell-v2，精确文件请求均为 404。在依赖已安装的前提下，当前纯 tracked checkout 的 MiniLM 初始化会先在这里失败，**多语 cache 也不能绕过该读**；`prepare_run.py:code_bindings` 又明确把这个原文件列入 source 验证，所以只把 encoder 的 read 改为 lazy branch 仍不能修复正式来源闭包。

原 `reports/FREEZE.json` 给出 source commit `856c77f8f29e84e0fdcae43e1c2171aaaaac14ee` 和该文件 **2151 B / SHA256 2babe368a9319399ed0e0ffc884b69c193d95630cecea7dcb980f6542c6a1279**。已从该真实历史提交完整取回原 blob `70f5098e380df4e1e561871cf7b30cc08edb21a2`，逐字核同。它固定 English all-MiniLM-L6-v2 revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`；ONNX 23,046,789 B / b941bf19…，tokenizer 466,247 B / be50c362…。V6 内置多语源是另一 revision `e8f8c211226b894fcb81acc59f3b34ba3efd5f42`，ONNX 118,453,870 B / 98a01d88…、tokenizer 9,081,518 B / 2c3387be…。二者不能互换或只用同维数判定兼容。

交付的 `RESTORE_MODEL_SOURCE.patch` 仅新增这个 **43 行原描述文件**，mode 100644；没有改 encoder、source gate、权重、样本、训练或配置默认值。新文件精确重构已静态核同；未应用 ref、未下载模型、未执行 tokenizer/ONNX。目标必须仍 absent，否则停止并由 Root 核当前差异。它修复的是当前源码可恢复性，不把历史 qualification 结果作废，也不自动产生新的模型通过记录。[current encoder](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/qualification/memory-cell-v6/v6/encoder.py)；[original descriptor](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/856c77f8f29e84e0fdcae43e1c2171aaaaac14ee/qualification/memory-cell-v2/MODEL_SOURCE.json)。

## 最少必要修改与有意义的验收次序

1. **恢复上述原描述文件。** 用现有 cache 与原 source/模型完整 pins 检查原 entry 能到达实际 encoder，而不是新建 dummy source。此步骤与真实媒体解码和全模态生产完成分开。
2. **先在现有 Native owner 旁接一条明确文本 feature producer。** 沿现有 tokenization / normalization / Q24 profile 和 SharedEncoder/SequenceReadFence 类型，绑定原始输入到实际调用所得特征；把 input、权重、preprocessor、scope、generation、资源与当前 Cell 一并带入原 query/FinalUse。未拿到真实模型或必要配置时拒绝，不把一个摘要或 fake feature 填入。Research 的 generation/continuation/currentness 修复应按目标文件合流，不能整树覆盖 main。
3. **单独把一个真实 decoder 的实际 output 接到原 completion consumer。** 图像可复用现 ImagesClient，音频可复用原 realtime provider，但必须各有自己的媒体输出 contract、输入消费与终态证明；不能复用 text/JSON 完成规则而只换 modality 字符串。固定一次实际 output 与相应 owner receipt；再核取消、错误、截断/缺片、重复 completion 和 stale generation，保持失败费用。
4. **视频先保持明确未支持。** 真正实现 frame/timestamp/mask 与选定 video encoder/decoder 数值合同后才做一个有真实视频 bytes 的验收，不能用 Text 或 Image 类型替身记为视频通过。
5. **任务训练与 NDU 指标最后与真实输出相接。** 必须补每个 modality 的标签/延迟、任务质量、可见 state、训练/独立评估 split、训练器/exporter/loader 数值同一性和实际成本。PEN 的 16 坐标/8 点分类及两输出停止、USPS 的 320 叶有限模型、HIA 的整数选择器，都只能服务其原有限任务；不直接证明 shared multimodal encoder/decoder 训练完成、一般递归 NDU 已学会 continuation 或跨模态泛化。

当前最有价值的接入验收是“**一个真实原始输入、一个已钉 frontend、原 owner、一个真实 decoder 输出、一个被原验证器接受的 completion**”，并同时保存失败分支与资源。这里的代码复用对象已经列明；缺少模型/配置/返回身份不能靠新增表格或枚举补上。

## 分支合流与证据使用范围

`TRACKED_SCOPE_INVENTORY.tsv` 保留两边精确 blob、bytes、mode。Main-only 的 `hepta-infer-worker-host/CELL_SEQUENCE_BRIDGE_V1.md` 也保留，不能用 research 文件集合覆盖掉它。Research-only 的 `model_worker_generation.rs`、`model_worker_encoder_completion.rs`、`cell_sequence_generation_v1.rs`、`native_generation*.rs` 以及 continuation/completion 核表示已存在的实现；本轮只重新全文读了 research CLI 并确认其调用对象，未把另外这些文件的库存差异计为再次完整语义审阅。

本轮没有新测试实际。已完整读的测试源码为 Stem 10、SharedEncoder 7、TaskHead 10、image tool 10、audio preparation 4；另读了一个完整 realtime local-server 测试函数。现成 PEN portfolio actual `b39bae672901ccbba7d6d90ac995ca77436e88e1` 与 HIA actual `f09e5d5b0df57043a4ca272b780526050efd0a13` 的先前接受范围分别是原有限 portfolio / 两训练 context 上的 618 FFI 接合，不在本报告中扩称全模态模型验证。历史设计文档本身也明确 shadow/experiment-only；报告据当前实际调用边解释其尚缺实现，而不把历史计划当当前完成证明。
