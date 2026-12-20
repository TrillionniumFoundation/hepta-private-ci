# 全仓静态语义审计 Batch 12：默认多模态产品链与有限状态训练控制器

## 结论、冻结范围与覆盖

本批在固定提交 9b849ab60cb26677831b3fcac409317093e9585e、树 87bc796d1993c52fb13ebd1a45edd7b0cc446af2 上完整阅读 50 个此前未覆盖的源码文件，共 **34,148 行、1,268,346 字节**。原有 544 路径逐一按同树相同 blob 继承，累计完整语义覆盖 **594 路径**。新增实现类 45、独立测试或测试支持类 5；实现文件中的内联测试也全文阅读，不重复计路径。原 48 件选择保持不变，实际 Session 构造与音频预处理两个必要依赖通过独立 addendum 加入。50 件均不在 Hepta 前缀目录，故该目录未读计数不因本批下降。

**默认会话确有真实的文字、图像、音频接收、媒体预处理、外部模型请求与结果事件；研究目录确有真实可训练的有限状态 Cell 和动态 READ/WAIT/ANSWER 控制器；已审默认入口尚未把它们接成统一编码器、生成状态、NDU 策略学习与训练权重更新的闭环。**这里的媒体编码通常是 data URL、base64、图像缩放或协议封装，不能据此认定存在学习型共享 encoder。研究控制器的最优性也有明确的有限模型与动作范围。证据为 [Session 实际构造](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/session/session.rs)、[输入历史生产链](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/session/mod.rs)、[研究模型](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/models.py) 和 [有限控制器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/control/controller.py)。

本批仅执行元数据核验，未导入项目、解析 AST、编译、运行 Rust/Torch/其他科学代码、调用 H 或云、改动冻结科学包或移动 Git ref。元数据脚本完整读回后一次正常执行，terminal a264fd exit 0，完成 1,444 项字节、树身份、逐行阅读区间、继承和计数检查。PASS 仅指审计元数据完整性，不是科学实验通过。截断展示 b12r035 与 b12r065 已撤销覆盖信用并保留，由 b12r036/r037 和 b12r066/r067/r068 的有界完整展示补齐。

## 1. 真实默认产品调用链

| 环节 | 实际数据与调用 | 证明边界 |
|---|---|---|
| 用户输入 | Text、Image/LocalImage、Audio/LocalAudio；Start/Steer 接受状态 | 接收成功不等于已采样或训练 |
| 会话构造 | SessionServices、ModelClient::new、实时管理器 | 此构造未直接安装共享 encoder、Cell/NDU 或梯度更新 |
| 普通输入 | from_user_input；本地图像先 Defer，再统一媒体准备 | 中间产物是媒体 URL/文本项，不是 Q24/latent 序列 |
| 历史 | 准备后的 ResponseItem、来源元数据和恢复 | 会话状态恢复不等于训练权重更新 |
| 实时语音 | WebRTC、现有 call sideband 或 WebSocket | 音频、转写与角色文本送往配置的外部服务 |
| 响应 | output item、delta、completed usage | 此层没有本地 decoder 或效用梯度 |

表中调用依据分别为 [codex-rs/protocol/src/user_input.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/protocol/src/user_input.rs)、[codex-rs/protocol/src/turn_input.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/protocol/src/turn_input.rs)、[codex-rs/core/src/session/session.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/session/session.rs)、[codex-rs/core/src/session/mod.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/session/mod.rs)、[codex-rs/core/src/realtime_conversation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/realtime_conversation.rs)、[codex-rs/codex-api/src/endpoint/responses_websocket.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/endpoint/responses_websocket.rs) 与 [codex-rs/codex-api/src/sse/responses.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/sse/responses.rs)。这些判断来自全文控制流，不以导入或 trait 名称代替调用。

### 1.1 默认构造与扩展

Session 构造直接创建 ModelClient，再应用 prompt-cache-key 覆盖并建立实时管理器。生命周期扩展在 registry 有实际成员时仍会调用，因此外部扩展可能另有行为。本批限定结论是：这个实际默认构造未内置安装 SharedEncoderOwner、Q24 输入生产、NDU 求解或训练权重写回；不能从此推出所有尚未审阅扩展都不可能实现它们。[codex-rs/core/src/session/session.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/session/session.rs)。

普通输入使用 from_user_input，并把本地图像处理设为 Defer。随后在历史入队前，session 按配置选择图像预算、发出必要缩放通知、准备图像和音频、分配 ID 与时间元数据。冷恢复也处理已有媒体，但不重放新输入的缩放通知。raw payload 确实进入产品链，产物仍是 ResponseItem/ContentItem，未在这里变成学习型 E_phi(x) 或 Cell 初值。[codex-rs/core/src/session/mod.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/session/mod.rs)；[codex-rs/protocol/src/models.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/protocol/src/models.rs)。

上一批已审 turn 的 policy context 入口与可选正文观察者可作为后继接线位置。本批补齐前面的真实 Session 构造，没有看到该处启用 Hepta 共享特征或训练消费者。上一批文件按同 blob 继承，不重复新增覆盖。[继承：turn 入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/session/turn.rs)；[本批：实际构造](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/session/session.rs)。

### 1.2 四模态目前分别做到哪里

| 模态 | 已审实际处理 | 尚不能据此认定的能力 |
|---|---|---|
| 文字 | 角色文本、委派转义、上下文拼接 | 学习型 token/sequence encoder 与 Cell 训练闭环 |
| 图像 | 文件/data URL 解码、格式检查、缩放、detail/标注维护 | 表征训练、跨模态对齐、图像生成初值 |
| 音频 | MIME/base64 规范化、大小边界、时长探测、PCM 转发、服务转写 | 已验证波形预处理、共享声学 encoder、本地语音 decoder |
| 视频 | 已审普通输入/内容类型与 realtime Op/事件没有视频专用变体 | 原始视频采样/同步/时序编码及视频生成训练 |

类型来源为 [codex-rs/protocol/src/user_input.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/protocol/src/user_input.rs)、[codex-rs/protocol/src/models.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/protocol/src/models.rs) 与 [codex-rs/protocol/src/protocol.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/protocol/src/protocol.rs)；实际图像/音频准备来源为 [codex-rs/core/src/image_preparation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/image_preparation.rs)、[codex-rs/utils/audio/src/lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/utils/audio/src/lib.rs)。视频结论仅限定在这些完整已审入口，**不声称全仓没有独立视频工具、附件或其他扩展**；后继要查它们的实际生产者和消费者。

图像 high 与 original/统一预算使用不同边长和 patch 限制；original 并不保证保留任意尺寸。远程 URL、无效数据或不接受的 detail 按当前合同产生错误或文本占位。view_image 真正从选定环境读文件并验证后进入准备链。测试包含真实小 PNG、尺寸、字节和标注位置，已全文阅读但没有执行。[codex-rs/core/src/image_preparation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/image_preparation.rs)；[codex-rs/core/src/image_preparation_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/image_preparation_tests.rs)；[codex-rs/core/src/tools/handlers/view_image.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/tools/handlers/view_image.rs)。

音频接纳检查 data URL、base64 字符/解码大小、MIME 与别名，但这一阶段不解码或重采样波形。可选 Symphonia 探测用于时长和 token 估计，不是声学 encoder。models.rs 中 MAX_PROMPT_AUDIO_INPUT_BYTES 仅再导出 local_media 定义，本批未完整阅读该定义文件，不据再导出猜测数值。[codex-rs/utils/audio/src/lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/utils/audio/src/lib.rs)；[codex-rs/protocol/src/models.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/protocol/src/models.rs)。

MCP 图像/音频会转为结构化 ContentItems；不为 null 的 structured_content 通常优先序列化为文本，而加密内容项有独立优先级，未知内容退回 JSON 文本。纯文本预览助手明确丢弃媒体，原结构化载荷才是模型输入权威来源。以后若只在预览字符串上计算 embedding/NDU，必须说明它是有损视图。[完整 MCP/tool-output 转换](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/protocol/src/models.rs)。

## 2. 实时链的行为与预算合同

实时启动选择新 WebRTC call、现有 call 的 sideband 或 WebSocket。音频输出是服务返回的 PCM/base64，本地进行事件传递、时长簿记、打断和截断。委派把转写组织成文本送回普通 Session；这里没有把波形/视频帧变为共享 Q24/Cell 的调用。[codex-rs/core/src/realtime_conversation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/realtime_conversation.rs)；[codex-rs/codex-api/src/endpoint/realtime_call.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/endpoint/realtime_call.rs)。

V2 session 明确选择一个 Text 或 Audio 输出模态，并配置转写、VAD 和声音；Transcription 模式省略输出/工具/部分指令。V1/Frameless 的模式规范化不同。它们是会话协议配置，不是动态多生成器权重。源码中的外部服务模型名仅表示固定版本构造的请求，不是今天服务可用性的独立验证。[codex-rs/codex-api/src/endpoint/realtime_websocket/methods_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/endpoint/realtime_websocket/methods_v2.rs)；[codex-rs/codex-api/src/endpoint/realtime_websocket/methods_common.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/endpoint/realtime_websocket/methods_common.rs)。

管理器音频队列满时会丢帧并返回 Ok，不能把上游调用成功记成全部音频已消费。WebSocket actor 原始入站队列使用 unbounded，而上层事件队列有界，不能只由后者容量推断整条链 resident bytes 硬上界。这些是输出质量/成本建模的真实流量合同；本批未复现故障或执行网络测试。[codex-rs/core/src/realtime_conversation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/realtime_conversation.rs)；[codex-rs/codex-api/src/endpoint/realtime_websocket/methods.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/endpoint/realtime_websocket/methods.rs)；[codex-rs/codex-api/src/endpoint/responses_websocket.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/endpoint/responses_websocket.rs)。

RealtimeAudioFrame 带采样率/声道元数据，但 writer 的 audio append 只发送 frame.data；此处没有重采样或波形形状验证。测试中出现过标记 48 kHz 的占位 frame，断言仍仅针对消息 envelope。这说明本模块不能证明波形正确性，**不足以认定生产者实际发了错误采样率**；下一步需核对真正采集/上传生产者的 PCM 合同后再决定转换或拒绝的位置。[codex-rs/protocol/src/protocol.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/protocol/src/protocol.rs)；[codex-rs/codex-api/src/endpoint/realtime_websocket/methods.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/endpoint/realtime_websocket/methods.rs)。

共同方法有不适用于 V2 的 handoff 分支，但实际 manager 会改走 item/function-output 路径，所以本批不把该分支单独写成已确认生产缺陷。上下文分块、8 KiB 转写尾部和重连保留提供可靠性，但同一 call 重附着不等于远端 exactly-once 成功证明。[codex-rs/core/src/realtime_conversation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/realtime_conversation.rs)；[codex-rs/codex-api/src/endpoint/realtime_websocket/methods.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/endpoint/realtime_websocket/methods.rs)；[codex-rs/core/src/realtime_conversation/sideband.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/realtime_conversation/sideband.rs)。

## 3. NDU 可用观测与成本接线

| 现有观测 | 当前语义 | 后继要求 |
|---|---|---|
| RawResponseCompleted | 单次上游完成的 ID 与可选 usage | 绑定真实请求、正常终态、策略/模型版本 |
| TokenCount/UsageInfo | 累计、最近用量、上下文估计 | 不代替逐动作成本账本 |
| rollout_budget_units | 内存可接收，序列化跳过，普通 add_assign 不累加 | 若采用则另定持久化/累计规则 |
| realtime budget_tokens | 日志有参数，正文使用固定分段预算 | 不视为最终全局 token 硬上限 |
| 队列/丢帧 | 容量与接纳语义分层 | 区分 accepted/dropped/actually consumed |

用量和终态定义来自 [codex-rs/protocol/src/protocol.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/protocol/src/protocol.rs)，映射来自 [codex-rs/codex-api/src/sse/responses.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/sse/responses.rs) 和 [codex-rs/codex-api/src/endpoint/responses_websocket.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/endpoint/responses_websocket.rs)，上下文合同来自 [codex-rs/core/src/realtime_context.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/realtime_context.rs) 与 [codex-rs/core/src/realtime_context_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/realtime_context_tests.rs)。

只有 output_item.done 不代表成功，响应需要 completed。SSE 等待流结束时保留已解析 response error，WebSocket 调用者会立即返回相应错误；成本账本应使用终态，不能把部分输出记成成功 episode。未知 delta 也不会自动成为新模态生成器。现有完成/缺失完成/用量/错误测试已读，未运行。[codex-rs/codex-api/src/sse/responses.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/sse/responses.rs)；[codex-rs/codex-api/src/endpoint/responses_websocket.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/endpoint/responses_websocket.rs)。

realtime_context 用固定分段和逐 turn 预算，测试明确要求不做最终总裁剪。因此不能未经合同设计就当作 bug 改掉；也不能把传入参数当成已执行的 NDU 硬约束。需要硬预算时应定义结算单位、包装文本费用和最终验证边界。[codex-rs/core/src/realtime_context.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/realtime_context.rs)；[codex-rs/core/src/realtime_context_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/realtime_context_tests.rs)。

一个窄静态正确性候选是 format_allow_prefixes：上限名为 5,000 字节，实际 char_indices().nth(5000) 按字符序号取字节位置，现有长度测试只构造 ASCII。多字节文本下字节合同与实现不一致。本批未改动/运行此代码，不把显示预算问题冒充统一生成的核心 blocker。[codex-rs/protocol/src/models.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/protocol/src/models.rs)。

## 4. 研究训练与动态选择确实实现了什么

### 4.1 被训练的对象

contract/data/models/inference 补齐上一批 training.py 的依赖。合同是有限再生 CTMC：内容状态和有限 active/recovery 状态组成联合状态，观察来自已知生成机制。它没有把原始图片、波形、视频或自然语言生成片段送入学习型共享编码器；它为传播、后验、梯度与控制提供可明确验证的有限模型。[tools/hcsn/unified_cell_r12_20261031/contract.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/contract.py)；[tools/hcsn/unified_cell_r12_20261031/data.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/data.py)；[tools/hcsn/unified_cell_r12_20261031/models.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/models.py)。

HX 用自定义 autograd 桥接解析核的参数/距离导数；当前自由度为受边界映射限制的 theta 槽位与 emission logits。DistributionCell 用矩阵指数和 Bayes 更新；GRU/对角状态空间基线消费合成 token、bit 和时间特征。上一批训练源确实有优化器、有限梯度检查、裁剪、验证选择、state_dict 写回与加载；写回对象是这个研究模型，不能认定产品 encoder/decoder 得到了更新。[tools/hcsn/unified_cell_r12_20261031/models.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/models.py)；[继承：已完整审阅训练器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/training.py)。

推理还区分 native HX episode belief 与经加载状态运行的 Torch sequence/filter，HMM 有另一条明确后验基线。验证一个路径不能覆盖另一路径。后继实验要绑定模型、参数导出、native ABI、实际加载和成本计时。[tools/hcsn/unified_cell_r12_20261031/inference.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/inference.py)；[tools/hcsn/unified_cell_r12_20261031/native/adapter.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/native/adapter.py)。

### 4.2 动态规划的最优范围

control/controller.py 真正实现有限 horizon/READ 预算的动态选择。动作是 ANSWER 0/1、WAIT、READ；WAIT/READ 先传播 belief，READ 对有限观察分支计算后验和后续价值，递减 horizon/预算，末端强制回答；时间和状态相关读取成本按其定义进入。**在它声明的有限模型、有限动作和观察、已知参数范围内，这是动态规划求最优的实际代码。**[tools/hcsn/unified_cell_r12_20261031/control/controller.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/control/controller.py)。

test_controller 使用独立 alpha-vector/条件计划枚举，对多个 belief、horizon 与预算比较完整 Q 值，另检查零概率/稀有观察、成本和空 batch；这是有意义的独立参考设计。Monte Carlo 版本仅近似根 READ 的观测期望，continuation 保持精确，根 Q 无偏不等于 argmax 或选择后价值无偏。测试已全文读而未执行，本批不新增数值结果或连续控制定理。[tools/hcsn/unified_cell_r12_20261031/control/test_controller.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/control/test_controller.py)；[tools/hcsn/unified_cell_r12_20261031/control/controller.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/control/controller.py)。

与用户的 Merton 类多输出生成组合之间，尚缺状态/动作的具体对应：将 ANSWER 0/1 改成文字片段、音频片段、图像生成步骤、视频时间片后，转移、观察、质量收益、跨模态一致性、资源消耗与终止规则都需定义并验证。小有限模型的 DP 正确性不代替这些新增模型的验证，也不自动给出连续时间全局 NDU 最优。这是问题范围的判断，本批不把类比写成证明。

### 4.3 评估边界

evaluation 冻结模型/源码/native 身份，区分选择与确认，设配对控制和多基线，并核对读取的因果关系、成本及校准。statistics 以独立拟合作为统计单位，不把同一拟合内的许多 episode 当独立样本；实现了既定配对检验、多重比较与成本非劣性判定。它还显式保留 **all_scientific_blockers_closed=False**，并承认有限 CTMC、已知家族、缺少真实内容/GPU/生产资格的范围。报告生成器与检验函数存在，不等于所有目标完成。[tools/hcsn/unified_cell_r12_20261031/evaluation.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/evaluation.py)；[tools/hcsn/unified_cell_r12_20261031/statistics.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/statistics.py)。

native test_contract 分开检查传播/后验和事件轨迹回放；真实 jump trace 与期望占据/活动时间不同，production_qualified 未在该合同中变为 True。这些给出诚实的核验证边界，不提供全模态生成质量或生产部署结论。[tools/hcsn/unified_cell_r12_20261031/native/test_contract.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/native/test_contract.py)。

## 5. 对原目标的推进与待闭合连接点

| 连接点 | 本批状态 | 关闭所需具体证据 |
|---|---|---|
| raw text/image/audio → 实际默认请求 | 源码调用链追到，预处理是真实路径 | 运行时绑定输入字节和最终请求正文 |
| raw video → 默认特征/请求 | 已审普通/realtime 类型未接通 | 视频入口、帧/音轨时间戳、同步、最终消费者和真实样本 |
| shared encoder → Q24/sequence → Cell | 继承接口覆盖；新审默认构造未安装真实生产者 | 固定编码器/预处理/形状/量化合同及消费者调用 |
| finite Cell learning → 持久化/重载 | 研究代码存在，范围明确 | 正常执行来源、独立验证、导出到正确 runtime 的参数一致性 |
| 多输出动态选择 | 有限 READ/WAIT/ANSWER DP 存在 | 真实生成动作、转移、质量一致性收益、预算、基线 |
| 全局 NDU 最优 | 本批未证明，源也未宣称全部闭合 | 明确 NDU、信息集、策略类、误差与适用范围 |
| 默认产品训练闭环 | 已审构造/请求/响应未直接调用 | 具体安装、终态回报、更新/加载版本与在线使用端到端来源 |

共享编码器与特征接口继承自 [codex-rs/hepta-neuron/src/shared_encoder.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-neuron/src/shared_encoder.rs)、[FakeDriver 合同测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-neuron/src/shared_encoder_tests.rs)、[codex-rs/hepta-infer-core/src/shared_feature_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-core/src/shared_feature_v2.rs) 和 [codex-rs/hepta-infer-core/src/sequence_feature_v3.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-core/src/sequence_feature_v3.rs)。本批用新读的默认链缩小“实际接线”判断，不增加这些文件的覆盖计数或执行成功声明。

据现有边界，合理实现顺序是：真实 adapter 输出带时间/形状/来源的 feature sequence，由一个现有 Cell 消费相同不可变特征；再把有限控制器接到两个带真实产物和成本的生成动作；最后增加模态及策略自由度。每一步分别记录静态合同、实际执行和质量证据。这个工程建议未在本批实施，不能写成已关闭 blocker。

HIA 可能承担 state/action、输入输出形状、效用/约束、版本化执行合同与后端 lowering 的声明。它是否有用取决于能否减少 Python/Rust/native 的语义差异并连接真实 encoder/生成器，不能仅把有限实验换语法就算完成。本批没有新增 HIA 源码覆盖或 HIA 编译/执行证据，不据此提升其完成度。

## 6. 交付与后续范围

CURRENT_COVERAGE.json 是累计覆盖权威件；SOURCE_IDENTITIES.json 绑定新文件 Git blob/SHA256/字节/行数；SOURCE_READ_NOTES.json 保存 50 份实质结论；READ_SEGMENTS.json 保存完整和截断展示；SELECTION/ADDENDUM 保留原选择及依赖来历；HISTORY 保留 recovery-v3 优先准备时暂停、部分进度及报告写入前被消息打断的历史。finalize_metadata.py/FINALIZE_SPEC.json 只做元数据核验。

冻结清单仓库实现类余量为 **3,798**，测试/测试支持类 **2,012**；Hepta 前缀对应余量仍 **489 / 571**。这是继承分类后的增量账本，不等于全仓完成。后继静态集合应沿 local_media、图像准备依赖、采集/扩展媒体生产者和研究 native/numerics/mechanism 去重选择 40–50 件；收到 ROOT 的运输修复优先任务后，将先冻结本批再准备独立运输修复包，不把新工作混入本批覆盖。

本批保留既有失败与未知，不把 prepared 包写成已运行，不把不可变 Git blob 保存写成分支已发布，不宣称全部 blocker 已闭合。ref 发布与实际科学启动由 ROOT 按独立来源完成。

## 附录：50 个全文源码身份

| # | 文件 | Git blob | 行数 |
|---:|---|---|---:|
| 1 | [codex-rs/core/src/session/mod.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/session/mod.rs) | 5bdd0b54c0ac7c1ca98edbfaf901630df7528545 | 5414 |
| 2 | [codex-rs/core/src/image_preparation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/image_preparation.rs) | d90106929f984bddd010337edb65544a8acc3d7f | 328 |
| 3 | [codex-rs/core/src/image_preparation_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/image_preparation_tests.rs) | 67b1f1d4df0d0ee05095565a21f61e65f77e2801 | 486 |
| 4 | [codex-rs/core/src/original_image_detail.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/original_image_detail.rs) | 47d57d9a47514bebd4d49b55891ca6ebddd05135 | 2 |
| 5 | [codex-rs/core/src/realtime_conversation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/realtime_conversation.rs) | 879c2117d8c81e42c366ce8c9fad0fbac7feb1ae | 2544 |
| 6 | [codex-rs/core/src/realtime_conversation/bem.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/realtime_conversation/bem.rs) | ebe4727cc5395498739ecdd0b7b2539a584b2795 | 71 |
| 7 | [codex-rs/core/src/realtime_conversation/existing_call.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/realtime_conversation/existing_call.rs) | 21ee18dcb37488b8bbfec3d414fc99e5e56edddd | 90 |
| 8 | [codex-rs/core/src/realtime_conversation/sideband.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/realtime_conversation/sideband.rs) | 08d2aeb5a3da93e8f0e7716bd3ec653ec917c3cc | 190 |
| 9 | [codex-rs/core/src/realtime_conversation_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/realtime_conversation_tests.rs) | 70075592d166335a7d12c043f12856417b606400 | 357 |
| 10 | [codex-rs/core/src/realtime_context.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/realtime_context.rs) | 8213054c2092217a95dd37b9f0cb4ddb1aafa29c | 582 |
| 11 | [codex-rs/core/src/realtime_context_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/realtime_context_tests.rs) | d8d13542572930389ea6fb47476cca46a678b442 | 333 |
| 12 | [codex-rs/core/src/realtime_prompt.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/realtime_prompt.rs) | 689c4123875f76e783c1375b0d6ddeab86042772 | 82 |
| 13 | [codex-rs/core/src/context/realtime_delegation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/context/realtime_delegation.rs) | eba3ee70f422d6dfb769c763e48555326ed4a3ff | 105 |
| 14 | [codex-rs/core/src/context/realtime_end_instructions.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/context/realtime_end_instructions.rs) | b658b2a39e39be88e5e06ac8e1e0a1f719096571 | 51 |
| 15 | [codex-rs/core/src/context/realtime_start_instructions.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/context/realtime_start_instructions.rs) | 615ee95093b36b9d0f198a13cb7d24c0171190c8 | 33 |
| 16 | [codex-rs/core/src/context/realtime_start_with_instructions.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/context/realtime_start_with_instructions.rs) | bc411645115928d28ed178c8e5d8bcf8e5c9aaf7 | 42 |
| 17 | [codex-rs/core/src/context/world_state/realtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/context/world_state/realtime.rs) | 7911854c083676a83fdea24a85d7644fa013d055 | 96 |
| 18 | [codex-rs/core/src/context/image_resize_notice.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/context/image_resize_notice.rs) | 53f98d4a0429bef81ecf127618bc6d5e5660710b | 79 |
| 19 | [codex-rs/core/src/tools/handlers/view_image.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/tools/handlers/view_image.rs) | 22ed3415908aaf3bfd539055973ac34ee0881aac | 504 |
| 20 | [codex-rs/core/src/tools/handlers/view_image_spec.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/tools/handlers/view_image_spec.rs) | f28d9f8b1ab5a2f62be97e04c044699198039e95 | 74 |
| 21 | [codex-rs/codex-api/src/endpoint/realtime_call.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/endpoint/realtime_call.rs) | b43e02d9b037a1b665e058fbd804e000486ae7e8 | 796 |
| 22 | [codex-rs/codex-api/src/endpoint/realtime_websocket/methods.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/endpoint/realtime_websocket/methods.rs) | 7dd84e536613ddb00530f67d276a503c1fb1e299 | 3077 |
| 23 | [codex-rs/codex-api/src/endpoint/realtime_websocket/methods_common.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/endpoint/realtime_websocket/methods_common.rs) | e5482e013467bafe2506cbc6ccb3af8a51d9e6dc | 179 |
| 24 | [codex-rs/codex-api/src/endpoint/realtime_websocket/methods_frameless_bidi.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/endpoint/realtime_websocket/methods_frameless_bidi.rs) | 246878febcd9efb8cb5c99c00ea39bc95c7cdefc | 129 |
| 25 | [codex-rs/codex-api/src/endpoint/realtime_websocket/methods_v1.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/endpoint/realtime_websocket/methods_v1.rs) | aa063d07c67f5e78a246ae5e9e6c940ca2b16904 | 83 |
| 26 | [codex-rs/codex-api/src/endpoint/realtime_websocket/methods_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/endpoint/realtime_websocket/methods_v2.rs) | ee5d5031affabcb85a1112e0efabe67edc68b90e | 180 |
| 27 | [codex-rs/codex-api/src/endpoint/realtime_websocket/mod.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/endpoint/realtime_websocket/mod.rs) | e954e489a57b2612b7c306d48307d26148560a4a | 22 |
| 28 | [codex-rs/codex-api/src/endpoint/realtime_websocket/protocol.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/endpoint/realtime_websocket/protocol.rs) | b7fc073dfa2a6294c92499c9270b04e4d843dc5d | 272 |
| 29 | [codex-rs/codex-api/src/endpoint/realtime_websocket/protocol_common.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/endpoint/realtime_websocket/protocol_common.rs) | 2c96280672f0dfbc52cee93a1641801e3d955aa1 | 83 |
| 30 | [codex-rs/codex-api/src/endpoint/realtime_websocket/protocol_frameless_bidi.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/endpoint/realtime_websocket/protocol_frameless_bidi.rs) | bb2154023b5efe5300002a338fa97804485b4f82 | 99 |
| 31 | [codex-rs/codex-api/src/endpoint/realtime_websocket/protocol_v1.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/endpoint/realtime_websocket/protocol_v1.rs) | a46485224400627b31a84f4228dd42799a8ddc85 | 99 |
| 32 | [codex-rs/codex-api/src/endpoint/realtime_websocket/protocol_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/endpoint/realtime_websocket/protocol_v2.rs) | ee0bba99461438b5ae24a1f3d283ab043546e1a3 | 210 |
| 33 | [codex-rs/codex-api/src/endpoint/responses_websocket.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/endpoint/responses_websocket.rs) | 013541c473beb98af951ed6ee852d43f8406a226 | 1459 |
| 34 | [codex-rs/codex-api/src/sse/responses.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/src/sse/responses.rs) | 3bd82f2ab0b145e49238e67a4fc12c838bceb52f | 1962 |
| 35 | [codex-rs/protocol/src/models.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/protocol/src/models.rs) | e8bcab9c981c7e613dec75b3c42aa1ed091c9877 | 4312 |
| 36 | [codex-rs/protocol/src/protocol.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/protocol/src/protocol.rs) | 90b686e7752f622c9cd530a9d575495fba372479 | 6077 |
| 37 | [codex-rs/protocol/src/turn_input.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/protocol/src/turn_input.rs) | b37de3be641aa8eaa82f09cf42facac3c42c272d | 230 |
| 38 | [codex-rs/protocol/src/user_input.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/protocol/src/user_input.rs) | c1e4f239e92c4c017224a321978f14cb10b042df | 227 |
| 39 | [tools/hcsn/unified_cell_r12_20261031/contract.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/contract.py) | 78412efdc932eb4be374de95ad847208fc166018 | 146 |
| 40 | [tools/hcsn/unified_cell_r12_20261031/data.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/data.py) | d0e759e8d5cdcd8ecd6029ab267ae766922ea0e5 | 101 |
| 41 | [tools/hcsn/unified_cell_r12_20261031/models.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/models.py) | 3d5607d8754e5d35bd4153479a3c899c1c052a8d | 104 |
| 42 | [tools/hcsn/unified_cell_r12_20261031/inference.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/inference.py) | 5b04395c19bed2c484bec2270688c49509a0f069 | 61 |
| 43 | [tools/hcsn/unified_cell_r12_20261031/evaluation.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/evaluation.py) | f0e9ea7c52908abbd63de0bf527ac25b148ce29c | 226 |
| 44 | [tools/hcsn/unified_cell_r12_20261031/statistics.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/statistics.py) | 3cf5c8a060e857822ddf2bb239526e6345bceef1 | 94 |
| 45 | [tools/hcsn/unified_cell_r12_20261031/control/controller.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/control/controller.py) | f4a9fa0a176c651db3555e5184bb3aaa550a00a5 | 178 |
| 46 | [tools/hcsn/unified_cell_r12_20261031/control/test_controller.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/control/test_controller.py) | c8a0ae1d27597e97353e967733166ead1c6b622a | 128 |
| 47 | [tools/hcsn/unified_cell_r12_20261031/native/adapter.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/native/adapter.py) | c42d880592e41ba72f5c98c6c9ddfb6ebde28d30 | 51 |
| 48 | [tools/hcsn/unified_cell_r12_20261031/native/test_contract.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/tools/hcsn/unified_cell_r12_20261031/native/test_contract.py) | e1f151893459728685b3868730aecb46ed8e9f26 | 129 |
| 49 | [codex-rs/core/src/session/session.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/session/session.rs) | c96cadf1d2300b2bffe807e5f4f89acece375e4e | 1712 |
| 50 | [codex-rs/utils/audio/src/lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/utils/audio/src/lib.rs) | a2adf86f72082042fb33d8fc4e7154edd77ce610 | 259 |
