# Ollama 0.35.1 Responses 的停止原因缺口：只读源码追加复核

本报告不访问 Mac，不调用模型，不下载权重，不把上游静态反例写成当前 qwen3:14b 已观测的截断。它补充此前 OLLAMA_0351_PHASE_REVIEW.md（Git blob 3f2c9fe6bb48e71471688bf1b3a0c03187362c3a），不放宽 Hepta 私有 final-answer 门。

## 精确来源

Ollama tag v0.35.1 指向 b0c1ca4f7549d7acdfa52a7dcffc934bc63a43ce。

- openai/responses.go：ee83c2ce1fe6f23f5879303c5e51fcce0cccdf5a；此前已镜像。
- llm/llama_server.go：f11a6d5dd838f5647ba91ec8288caf53c100b435。
- server/sched.go：53549134949386f6071251aee1758320ea30a26e。
- LLAMA_CPP_VERSION：f4f96e6dd60f3ca58c9dbf5ec7e4040d49c23cd4，内容为 b11232 加换行。
- 上游 ggml-org/llama.cpp 的 b11232 指向 6f767fe960c3b97cf37fac4626c86400561ca1e4；tools/server/server-context.cpp：611e82a6afdf6f59a26b94c4cbea6ad3d76f8e4c。

稳定链接：
https://github.com/ollama/ollama/blob/b0c1ca4f7549d7acdfa52a7dcffc934bc63a43ce/openai/responses.go
https://github.com/ollama/ollama/blob/b0c1ca4f7549d7acdfa52a7dcffc934bc63a43ce/llm/llama_server.go
https://github.com/ollama/ollama/blob/b0c1ca4f7549d7acdfa52a7dcffc934bc63a43ce/server/sched.go
https://github.com/ggml-org/llama.cpp/blob/6f767fe960c3b97cf37fac4626c86400561ca1e4/tools/server/server-context.cpp

三个新增源码已作为同 Git blob 身份镜像到 hepta-private-ci；未改内容。

## 1. Responses 的 completed 不是未截断证据

responses.go 的 processCompletion（1940–2007）构造 completed 项和 completed response，不读取 api.ChatResponse.DoneReason。FromResponsesRequest 将 MaxOutputTokens 映射为 num_predict，但 Truncation 字段只参与回显，未形成对应 ChatRequest 截断控制。此前已核对的 assistant phase 缺失仍然存在。

llama_server.go（1818–1831）在原 completion 路径把 stop_type=limit 映射为 DoneReasonLength，同时把实际 timings.PredictN 放入 EvalCount；native chat 路径（2120–2131）也分别保留 finish_reason=length 与实际计数。因此这个原因原先存在于底层，但 Responses 转换没有保留。

## 2. output_tokens < max_output_tokens 不能单独认证完整

在固定 llama.cpp 源码 1896–1904，关闭 context shifting 且 prompt 当前 token 数加 1 达到 slot.n_ctx 时，会以 STOP_TYPE_LIMIT 结束，不要求已生成 token 数达到 n_predict。设有效 context 为 C、原 prompt 已接近 C、输出预算 K 满足 1<K≤C。普通非 EOS token 可以先触发这个容量分支，仅生成少于 K 个 token，而仍报告 limit。独立的输出预算分支在 1906–1911。

这不是只能通过不存在的假想 launch 到达的配置：Ollama sched.go（134–151）在没有显式 shift 值时，对 deepseek2 model family 选择 ContextShift=false；llama_server.go（788–798）只有 true 时才加入 --context-shift。Completion 在 1639 先执行 boundedNumPredict，其 108–120 的裁剪不改变本反例所用的正 K≤有效 num_ctx。旧 prompt 预处理也仅拒绝超过可用容量的输入；接近容量的输入与后续生成耗尽仍是不同条件。

所以仅有“正 num_predict≤num_ctx、未发生预算 clamp”不蕴含 DoneReasonLength ⇒ EvalCount≥num_predict。Responses 已丢失原因时，低于预算的输出计数不能普遍弥补它。

该 C++ 文件另有 indentation/time limit 分支；本报告没有证明 Ollama 暴露对应选项，不用这些分支支撑实际 Ollama 反例。

## 3. 当前本地模型的精确边界

上述反例否定跨模型/配置的普遍计数判据，未证明当前 qwen3:14b 的实际 runner、context shifting、有效 context 或一次输出已触发该分支。Qwen 在此 scheduler 默认通常允许 shifting；不能把 deepseek2 默认直接搬到 Qwen。

若适配器要为一个特定固定 backend 使用计数替代证据，需另证实际 launch、有效 context、所有能产生 length 的条件及计数语义；本次未完成这样的环境证明。更直接的接口应保留原底层 done_reason，并把每个 unknown/length/connection-closed 等结果按显式契约拒绝，而不能从 Responses status=completed 反推 Stop。这需要版本化适配和真实端到端资格，不是本静态报告自动授予的 final-answer 能力。

原始 full terminal 与唯一整段 JSON 约束仍须独立保留；JSON 恰好可解析、单个 message 完成、或输出预算未满，都不单独等于无截断。
