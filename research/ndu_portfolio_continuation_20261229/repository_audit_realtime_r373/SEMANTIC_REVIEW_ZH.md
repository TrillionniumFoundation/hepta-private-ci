# 固定全仓审计：realtime 传输与状态接缝

本批完整阅读21个Rust文件，共88590 B、2443行，原文逐字保存。范围为固定85f378d4738b655294ff3b31647a2817ba87232c，没有扩大成当前main的完整全仓审计。

## 对完整多模态控制器的结论

现有realtime层已明确实现外部会话、文字/音频事件、handoff、transcript continuity和Frameless重连。这些是可复用的传输和生命周期接缝。当前所读typed session的output modality仍是单一text/audio选择；response.done保留ID而不传usage。它们没有提供本任务需要的同context联合输出law、预算依赖动作集或原NDU全时域优化。

model-visible RealtimeSnapshot只有active，作用是避免重复注入start/end说明。它不能替代native完整生成初值。sideband恢复transcript与pending outbound，也不能据此声明opaque backend的内部神经状态已逐字恢复。

## 需继续接合的边界

context append的500-byte帽只针对分块，delegation注入字段另各4KiB。自定义start/end指令与BEM header缓存是否被上层总帽限制，必须结合其完整调用链审阅；本批没有把局部缺帽直接当全项目漏洞，也没有虚报这些边界已通过。BEM原封套转发需要继续核对私有与公开通道的端到端策略。

## 逐文件记录

- `codex-rs/app-server-protocol/src/protocol/v2/realtime.rs`（324行）：完整读取线程 realtime v2 请求/响应/通知类型及音频frame双向转换；start区分 output_modality、transport、version、voice及可选初始history，文档限定128项/8192 estimated tokens。此文件是wire合同，不包含限制执行、神经状态或NDU。

- `codex-rs/codex-api/src/endpoint/realtime_websocket/methods_common.rs`（179行）：完整读取V1/Frameless/V2分派、24k采样率和session构造。V1/Frameless强制Conversational；V2保持mode；Frameless携带initial items与ack filler。输出modality是会话配置分派，不是联合输出portfolio优化。

- `codex-rs/codex-api/src/endpoint/realtime_websocket/methods_frameless_bidi.rs`（129行）：完整读取Frameless delegate/session context append与startup JSON。role决定input/output text，500-byte分片按UTF8边界回退；空文本保持一空chunk。这里只限单chunk大小，不能由此推断总体history大小有界。

- `codex-rs/codex-api/src/endpoint/realtime_websocket/methods_v1.rs`（83行）：完整读取V1 message/handoff/session构造，assistant走output_text、user/developer走input_text；Quicksilver默认PCM24k，output modalities/tools等未显式填充。

- `codex-rs/codex-api/src/endpoint/realtime_websocket/methods_v2.rs`（180行）：完整读取V2对话与纯转录两模式，固定background_agent/remain_silent工具、server VAD500ms、24kPCM和input transcription。对话只有一个text/audio output_modality；未定义图像/视频联合生成law或NDU控制。

- `codex-rs/codex-api/src/endpoint/realtime_websocket/mod.rs`（22行）：完整读取模块可见性和对外reexports；methods/protocol是crate可见，具体version helper保持私有。本文件没有算法或执行。

- `codex-rs/codex-api/src/endpoint/realtime_websocket/protocol_common.rs`（83行）：完整读取通用JSON/type解析、session updated、transcript delta/done与error fallback；解析/未知type诊断可包含原payload。字段提取本身没有frame字节帽，需结合调用端边界，未据此断言全链路漏洞。

- `codex-rs/codex-api/src/endpoint/realtime_websocket/protocol_frameless_bidi.rs`（99行）：完整读取Frameless事件解析：24k/mono输出默认，turn done按user/assistant区分，client delegation拼接input_text并保留ID；未知事件不产生typed event。

- `codex-rs/codex-api/src/endpoint/realtime_websocket/protocol_v1.rs`（99行）：完整读取V1事件别名与数值窄化，音频sample_rate/channels必须可转换，保留可选samples_per_channel；handoff携带两个ID和input transcript。

- `codex-rs/codex-api/src/endpoint/realtime_websocket/protocol_v2.rs`（210行）：完整读取V2事件、response生命周期和音频默认；background_agent与remain_silent从完成function_call识别，arguments按五个文本键回退，response.done仅携带response ID。此typed事件不传usage，不能直接作为完整费用law。

- `codex-rs/codex-api/src/endpoint/realtime_websocket/protocol.rs`（272行）：完整读取session/config/outbound消息、音频/工具/角色payload和三种parser分派；Frameless append channel只有Speakable/Commentary。未把这些外部传输类型误记为native生成状态。

- `codex-rs/core/src/context/realtime_delegation.rs`（105行）：完整读取delegation ContextualUserFragment：user role、专属markers、XML文本转义，输入保开头/转录增量保结尾，各4KiB及省略号。限制的是转义后的注入字段，转义临时字符串先按全部输入构造。

- `codex-rs/core/src/context/realtime_end_instructions.rs`（51行）：完整读取结束指令fragment，developer role/固定markers，默认trim END_INSTRUCTIONS或自定义文本；此单文件不实施自定义指令长度门，调用方限制尚需接合。

- `codex-rs/core/src/context/realtime_start_instructions.rs`（33行）：完整读取默认开始指令fragment，developer role/固定markers，引用START_INSTRUCTIONS常量；没有读取本次范围外template正文。

- `codex-rs/core/src/context/realtime_start_with_instructions.rs`（42行）：完整读取自定义开始指令fragment，拥有String、developer role/固定markers、直接render；本文件不实施输入长度门，不能推断上游已无限制接受。

- `codex-rs/core/src/context/world_state/realtime.rs`（96行）：完整读取model-visible realtime world-state diff；snapshot只有active，状态翻转才渲染start/end，Absent/Unknown在active时渲染start。它是可见上下文差分，不是完整神经生成Markov状态。

- `codex-rs/core/src/realtime_conversation/bem.rs`（71行）：完整读取BEM前缀辨别与分片缓存；识别header前缓存，识别后原封套原样流出，finish保留尾部。该文件无buffer总帽；需结合上层界限及私有/公开通道策略审阅，未对未读调用链给通过结论。

- `codex-rs/core/src/realtime_conversation/existing_call.rs`（90行）：完整读取existing-call attachment，从ModelClient得到sideband headers，连接既有call并把初始connection及transcript state交给输入task；无新native生成或NDU计算。

- `codex-rs/core/src/realtime_conversation/sideband.rs`（190行）：完整读取sideband生命周期。Frameless transport lost可携pending outbound重连，200ms指数退避至5s，稳定30s重置计数；stop token优先，重连404/410结束，最终flush transcript tail。传输恢复不等于opaque backend神经状态逐字恢复。

- `codex-rs/core/src/realtime_prompt.rs`（82行）：完整读取backend prompt选择和四个既有测试源码：非空config优先，请求双Option区分省略/显式空/default；默认替换本机首名。测试仅全文审阅未执行。

- `codex-rs/prompts/src/realtime.rs`（3行）：完整读取三个include_str常量绑定；本次只对Rust文件给语义阅读信用，没有把被引用Markdown模板当已读。

## 覆盖率

固定3898个canonical源文件中，1319个已有保留语义阅读记录，剩余2579；全部保留记录1533，含214条原非canonical记录。本批没有测试执行，没有给仅恢复字节的文件或被include的模板额外信用。完整全仓审计尚未完成。
