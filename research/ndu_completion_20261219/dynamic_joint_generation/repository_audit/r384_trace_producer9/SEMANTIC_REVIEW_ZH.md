# lib.rs：真实记录入口与重放边界

全文 78 行已读，含全部 module 声明和 re-export；本条没有顺带计入外置 tests、model、reducer 或其子文件。该文件明确把低开销 writer/hot-path handles 与从 raw log 重建 Rollout 的 reducer 分开。InferenceTraceContext、CompactionTraceContext、ThreadTraceContext、ToolDispatchTraceContext 是可供 core 调用的实际接口，不只是事件枚举。

导出 replay_bundle/replay_events 只证明有消费入口，不证明每一 raw event、外置 payload 或崩溃尾帧都能完整恢复。RawPayloadRef、BundleManifest、ExecutionStatus 等是观察数据合同，不是 NDU policy/费用认可/权限批准。完整 reducer 的容错与状态迁移不在本文件信用内。没有修改或运行源码。


# writer.rs：同 writer 排序、best-effort 文件写与持久性界限

全文 265 行已读，包含 create、payload 写、append、flush 和一个内联 replay 测试；测试仅源码审阅，未运行。TraceWriter 用一个 std::sync::Mutex 串行化 payload ordinal 与 event seq；payload 先写后引用事件的顺序是在该 writer 的进程内调用顺序。poison 后 into_inner 继续使用原状态，不能据此声称磁盘尾部已恢复。

create 会写 manifest、创建 payloads、以 append 打开 trace.jsonl，seq/ordinal 从 1 开始。单独对已存在 bundle 重复 create 不是安全恢复接口：可能重置编号/覆盖同名 payload。但已全文读的正常 ThreadTraceContext::start_root_in_root 先生成新 UUID 目录；因此不能把公共构造器可重用直接写成正常生产 caller 已复现覆盖事故。

write_json_payload 在真正序列化/写入前推进 ordinal；append 在真正序列化、新行及 flush 前推进 seq。序列化或 I/O 失败不回滚，不持有 poison 状态，可能留下未被引用的 payload、缺号或半行。这是明确 best-effort 诊断路径，不能推导账本完整性。flush 不是文件/父目录 fsync；未声称掉电持久。文件大小、bundle 总量、payload 数量本层没有 admission cap，任何长期留存预算需由额外 owner 合同给出，不从 160-char preview 推出。


# raw_event.rs：实体身份与终态/安装事件的不同含义

全文 312 行已读，连续范围 1–165、166–312。RawTraceEventEnvelope 带 schema version、seq、wall_time_ms 和线程/turn 上下文；wall time 用于显示/近似 latency，不是单调计量时钟或计费输入。root/thread/turn、inference call、tool call、code cell、compaction request/checkpoint、agent notification 保持独立 ID。

InferenceCompleted 必须引用 response payload；Failed/Cancelled 只允许可选 partial response。CompactionRequestCompleted 是上游返回，CompactionInstalled 才是 replacement history 成为 live history；不能把一次 compact 请求返回等同历史已提交。ToolCallStarted 的 requester 区分模型与 code cell，模型可见 call ID 与 runtime tool ID 不混用。AgentResult 是实际通知交付关系，不自动等于已进入下一 prompt。

raw_payload_refs 穷尽返回本 enum 所引用的必需/可选 payload，但不在此读取文件、核完整性或补回丢失内容。CodeCellStarted 可含 source_js；类型本身没有全局字节/费用上限。没有从枚举存在冒称完整 producer/cancel 重放资格。


# inference.rs：逐次请求身份、终态去重与部分响应范围

全文 526 行已读，含全部生产路径与四个内联测试定义；没有执行测试。enabled context 为每次具体 retry/fallback 创建独立 UUID attempt，header x-codex-inference-call-id 是关联标记。record_started 所存 request 在 WebSocket 复用场景可为 logical request，文档明确不总是 wire bytes。

terminal_recorded 是共享 AtomicBool；Completed/Failed/Cancelled 都先 AcqRel swap，再进行 payload 和 event 文件写。它提供同一 attempt 的终态调用去重，不保证终态已写入：写 response 失败会留下已取走的 terminal claim，append 失败也不会重试。诊断写入错误通过 .ok()/let _ 丢弃，因此不能把该 flag 当 durable completion receipt。

Completed 保存可选 TokenUsage 和已收到的完整 output items；Failed/Cancelled 保留已完成 items 的部分响应，但 token_usage 显式 None，不保存尚未组装完成的所有流片段。ResponseItem 的 trace serializer 恢复普通 future-request serializer 省略的 reasoning content；这只是用户源码所定义的证据序列化，没有生成任何模型内容。

本 handle 没有 Drop 自动取消终态；caller 被丢弃时是否显式 record_cancelled 需要调用链另审。即使成功写入，TokenUsage 也不是 provider 价格、实际物理成本或 NDU 参数训练梯度。不能从 trace 推导失败/取消费用为零。


# compaction.rs：上游尝试与 live history 安装分离

全文 284 行已读，连续 1–145、146–284。一个 enabled context 拥有稳定 compaction_id；每次 start_attempt 用 AtomicU64 ordinal 取得独立 compaction_request_id，并记录该请求的具体序列化对象。record_result 将 endpoint 返回分别映射 Completed/Failed；record_installed 才记录输入和 replacement history 的 checkpoint。

response items 使用与 inference 相同的 trace-preserving serializer。所有写入为 best-effort；payload 失败可使 start/completed/installed event 不产生，append 失败被忽略或 warn。没有与 live history 的事务原子提交、取消 Drop、terminal compare-and-set，也没有保存 TokenUsage/价格。现有 API 允许 clone 后重复 record_result；本层不证明正常 caller 会重复，也不能据此报告真实重复安装。

这份记录能够区别请求失败与已安装历史，不能单独作为预算扣账正确性证明。预算何时保留失败尝试费用由 core 的实际 compaction attempt/collector 合同决定，本批没有改其费用/错误/阈值，也未把此前预算修复的实际门结果移给此 trace 模块。


# tool_dispatch.rs：规范工具调度观察面与可见结果

全文 470 行已读，包含全部 requester/payload/result 转换、preview、写入辅助和三个内联测试。ToolDispatchInvocation 保存线程、turn、dispatch ID 和 namespace；Model 与 CodeCell requester 分开，避免把 code-mode runtime 子调用当另一次模型请求。默认 namespace 的 public code-mode Custom wrapper 被刻意抑制，namespaced 或其它 custom tool 仍保留。

start 先记录真实 payload 与预览，再返回 enabled handle；禁用时 caller 的 lazy closure 避免克隆参数。preview 按 Unicode chars 限 160 并追加省略号，仅是展示上限，完整 JSON payload 仍写磁盘。LocalShell command.join 会先形成完整字符串，不能将 preview 当早于分配的输入 cap；本 enum 是否被当前 core adapter 生成另有范围（本次 adapter 只映射 Function/ToolSearch/Custom）。

Completed 使用 caller 指定 ExecutionStatus 和 model-visible/CodeMode result；Failed 保存 Display 字符串，typed 错误仍留在原业务返回，trace 不是其替代物。result payload 写失败仍可记 ToolCallEnded 且 result_payload=None；这避免将缺 payload 冒称成功物化。context 没有 Drop/terminal 去重，完整取消路径不能仅由此 API 保证。

补读 current core adapter 与 registry 真实接合：registry 在 admission 后 start，PostToolUse 可拒绝已执行工具的结果，最终 record_completed 位于 result accepted 之后。因此 trace status=Failed 不能推导工具没有外部效果。相关 support 只按明确范围列出，零新增 canonical credit。


# thread.rs：真实 Session 记录入口、共享 writer 与 disabled 路径

全文 529 行已读，连续 1–275、276–529；外置 thread_tests 未读/未运行。环境变量 CODEX_ROLLOUT_TRACE_ROOT 决定可选诊断；root 创建失败 warn 后返回 Disabled，使 tracing 失败不阻断 Session。start_root_in_root 使用新的 UUID 目录；子线程可共用 writer，但 resumed child 需按文档禁用，不能把同一 ID 重新宣布为新 ThreadStarted。

record_codex_turn_event/record_tool_call_event 接收真实协议事件；高频 delta 被刻意排除，原 payload 是观察摘要而非完整流字节。start_tool_dispatch_trace 只在 enabled 时执行参数构造 closure；inference 和 remote compaction 分配各自语义 handle。agent_result_interaction 是 child→parent 的交付边，补读 Session 中只有 send_inter_agent_communication 成功之后才记录，不是提前记录的传送意图。

record_ended 对 thread 和 root 发结束事件，但本 context 没有整体 terminal 去重；错误仅 warn，不反向修改权限、业务返回或会计。writer 为同步磁盘 I/O，记录可阻塞调用线程；没有在此建立独立时间/字节资源 owner。

这些生产接点证明观察数据确实来自 Session/tool/request 链，但不足以证明自然媒体质量、实际 NDU 费用函数、每次被取消请求的完整 token 用量，或训练采用。source/current identity 相同只继承该完整文件范围。


# payload.rs：bundle-local 引用而非物化或费用收据

全文 49 行已读。RawPayloadRef 由 payload_id、kind、path 组成，body 留在独立 JSON 文件，避免高频 JSONL 行重复内嵌大对象。RawPayloadKind 明确区分 inference request/response、tool invocation/result、compaction request/response/checkpoint 与 protocol/agent payload。

该结构没有字节数、内容摘要、打开文件操作、路径安全校验、fsync 或费用字段。正常 writer 生成的 bundle-local 路径与外部不受信 payload 引用的安全性不能混称；消费者需要自身校验。不存在从这个引用类型直接驱动 NDU 控制器的实现。


# bundle.rs：manifest/schema 与路径约定

全文 49 行已读。固定 manifest.json、trace.jsonl、payloads、state.json 命名与 schema version=1；BundleManifest::new 绑定 trace/rollout/root-thread ID，填入约定相对路径。构造器不执行 I/O，不能将 manifest 存在当作所有 payload 完整或终态已持久。

trace.jsonl 是 raw event 输入，state.json 是重建投影输出；两者不能互换为恢复真源。这里没有输出质量、provider 成本、预算阈值或 adopter，后续若将 trace 当 NDU 训练样本，必须另行定义输入 law、费用观测缺失与成功/失败采用规则。本批没有运行 reducer 或导入任何模型。
