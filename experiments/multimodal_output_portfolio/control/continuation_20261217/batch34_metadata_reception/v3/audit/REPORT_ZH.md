# Batch 34：provider、模型目录与多模态上下文消费者全文审阅

## 1. 范围和结论

本批固定在 main `9b849ab60cb26677831b3fcac409317093e9585e` / tree `87bc796d1993c52fb13ebd1a45edd7b0cc446af2`，完成预先固定的 **50 个文件、873,201 字节、24,146 行**。其中 19 个实现文件、31 个测试或测试支持文件；本批没有新增 Hepta crate 文件。199 个显示段完整可见；另 5 个截断或不可见显示段信用为零，均有 7 个显式补读段完整覆盖。额外 4 个上下文 blob 只有 4 段用于交叉核验，不计新的全文件覆盖。

正式接受基线仍是 ROOT 已接受的 B32：fixed 1,593、DD25 1,595。B33 的 1,643 / 1,645 是已冻结但待 ROOT 接收的前置候选；本批精确并集候选为 **1,693 / 1,695**。本报告不能提前递增 ROOT 的正式计数，也不声称全仓完成。后续若 ROOT 接受前置批次，应另附新回执，不覆盖本冻结历史。

本批确认了真实的目录选择、请求路由、模型设置生效时点、历史媒体规范化和效果状态接口。它们支持产品会话与远程模型调用，但没有给出新的“原始媒体 encoder → 本地数值 forward → 全局 NDU → 数值参数更新 → checkpoint 冷加载”的实现证据。目录缓存、history 恢复和 model slug 不能替代数值权重链。逐文件结论、完整显示段和测试边界均在 FULL_READ_MANIFEST.json、READ_LEDGER.json 与 COMPLETE_READ_INPUT.json。

## 2. 真实存在的消费者链

### 2.1 模型目录会影响请求，而目录本身不是权重

`create_model_provider` 实际选择 Configured 或 Bedrock 实现。Configured 的静态 catalog 优先；否则建立 OpenAiModelsEndpoint + OpenAiModelsManager，分别提供有缓存、无缓存和调用者缓存版本。model-provider 的默认模块和导出确实接入这些实现，不是只定义了未声明的文件。目录端点在请求时使用调用者的 HttpClientFactory 与精确版本 URL。［[provider.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/model-provider/src/provider.rs#L323)、[models_endpoint.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/model-provider/src/models_endpoint.rs#L76)、[lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/model-provider/src/lib.rs#L1)］

相应集成测试覆盖最长前缀元数据匹配而保留实际请求 slug、context window 默认与上限、模型配置影响工具/截断、目录 ETag 刷新、TTL/版本缓存以及 injected catalog → turn request。这些是存在的测试源码，本轮没有运行；其返回内容来自 mock SSE/HTTP fixture，不能用作真实模型质量或训练成功证据。［[remote_models.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/tests/suite/remote_models.rs#L1)、[models_cache_ttl.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/tests/suite/models_cache_ttl.rs#L1)、[injected_models_cache.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/tests/suite/injected_models_cache.rs#L1)］

### 2.2 多模态历史进入请求，但未在这些文件中变成神经初值

ContextManager 在形成 prompt 时规范化工具调用/输出，并按目标模型的 input_modalities 替换不支持的图片和音频。图片预算路径确实解码图片尺寸并计算 patch 预算；这属于请求 token 估计，不是神经 encoder forward。model_switching 的完整回归覆盖：当前 turn 保留既有设置、下一个 turn 才使用更新；切到文本模型时历史媒体被说明文本替换；rollback 恢复的是会话、提示和 item provenance。［[history.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/context_manager/history.rs#L215)、[history.rs 图片预算](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/context_manager/history.rs#L777)、[model_switching.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/tests/suite/model_switching.rs#L1)］

v2 realtime 与 websocket 测试提供音频帧、采样率、输出模态、handoff 等线级协议与收发语义。测试使用本地协议 fixture，未证明真实音频生成、视频 encoder、跨模态质量或 NDU policy 的接入。ThreadHistoryBuilder 则把 durable rollout/event 投影为 UI turns/items，并区分可展示的 interrupted 状态与具备明确恢复 marker、binding、generation 资格的恢复候选。它不会仅凭 UI 中断状态授权重放。［[realtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server-protocol/src/protocol/v2/realtime.rs#L1)、[realtime_websocket_e2e.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/codex-api/tests/realtime_websocket_e2e.rs#L1)、[thread_history.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server-protocol/src/protocol/thread_history.rs#L295)］

### 2.3 实际 provider effect 默认边界仍然关闭

正常 Configured 工厂使用 FailClosedProviderEffectAdapter。显式注入 effect adapter 的工厂是另一个接口，Bedrock 分支直接不接受这种构造。默认 Unsupported 是有意保持的资格边界，不应为了“接通”而改成成功或允许自动发送。HTTP adapter 的存在和本地 fixture 也不等于已有真实外部 provider qualification。［[provider.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/model-provider/src/provider.rs#L335)、[provider.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/model-provider/src/provider.rs#L373)、[provider_effect.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/model-provider/src/provider_effect.rs#L590)］

显式 HTTP adapter 把 intent 与确切 wire payload 绑定，保留 key/payload 一致性；可能已经发送后的错误维持 Unknown，状态查询按原 key 返回 typed observation。正常 policy 测试也区分尚未 dispatch、已经进入 transport、明确终态和 indeterminate。测试中的状态恢复只是 fixture 合同，不能改写原真实未决作业，也不构成 physical exactly-once 证明。［[provider_effect.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/model-provider/src/provider_effect.rs#L327)、[provider_effect.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/model-provider/src/provider_effect.rs#L373)、[attempt_owner_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/model_provider_policy/attempt_owner_tests.rs#L1)］

## 3. 新确认的维护事项

### F34-01：响应接受上限与读取资源上限不是同一个合同

`HttpProviderEffectAdapter::body` 先等待 `response.bytes()`，之后才判断长度是否不超过 65,536；HttpResponse 是 reqwest::Response 的类型别名。因此当前实现明确提供“最终 body 接受上限”，不能仅凭这两行宣称读取期间的累计缓冲也被同一数值限制。该观察来自普通静态资源合同审阅，没有网络复现、攻击输入或实际资源耗尽证据。［[provider_effect.rs:322](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/model-provider/src/provider_effect.rs#L322)、[http-client/client.rs:17](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/http-client/src/client.rs#L17)］

建议后续独立维护补丁用增量读取，在追加前核累计长度；保留 65,536、原 timeout、原状态映射、原 key/payload 与资格门。不能把 body 错误转换成成功、不能添加重发，也不能用该修复宣称该 optional adapter 已部署。本批只交最小设计，不改项目源码。

### F34-02：timeout 的文字下界与 predicate 不一致

`contract_sha256` 拒绝零 duration 或超过 300 秒，却把错误说明写成“1ms–300s”。静态可确认的是下界表述不一致，不能擅自推出既有部署是否使用亚毫秒配置。最小兼容修正应先使文案准确反映“正 duration，最多 300 秒”；若产品确实要求 1ms 下界，则另行明确收紧合同和迁移影响。不要悄悄改变已经绑定的配置字节或 timeout。［[provider_effect.rs:130](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/model-provider/src/provider_effect.rs#L130)］

另有文档滞后：provider_effect 模块开头仍说只有 header builder/failclosed 两部分，正文已有显式 HTTP adapter。应更新描述并继续保留默认 failclosed 与外部资格前提。这是说明修正，不是新增后端成功证据。

## 4. 已排除或未升级的疑点

- `remove_first_item` 不直接增加 history_version，但已核的 compaction 调用先 `sess.clone_history()`，仅修剪局部副本，成功后另走 `replace_compacted_history`。本批不把局部缺少递增直接列作产品故障；也未声称已穷尽仓内其他调用点。［[compact.rs:247–397](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/compact.rs#L247)］
- “历史中还没有模型消息时，新增 token 估计为零”已有明确测试合同，不能按直觉认定为新 bug。token 估计和真实 encoder 计算仍须分开。
- models endpoint 的 5 秒 timer 包围 transport 构建和 list_models，前面的 auth().await 与 provider 准备在这个 timeout 外。它不是整个方法无条件 5 秒完成的证明；本轮也没有观测它们阻塞。
- 老字段兼容、release/debug normalization 和特殊 tool-search/external-output 保留均有分支与现存测试。不能把所有 orphan/missing-output 分支笼统描述为同一种路径。
- Bedrock 的 static catalog 与 runtime URL 映射是固定源码声明；本轮没有查询 AWS 可用性，目录中的 model ID 不是实际下载权重。

## 5. 与全模态 NDU 目标的距离

本批把“已实现的消费者”定位到请求管理层：媒体历史进入 wire input；目录控制模型及工具/预算；策略管理每次 physical attempt 的 admission 与终态；effect adapter 提供可选的外部效果合同。尚缺本批直接证据的是：同一产品任务中，真实媒体 encoder 的数值状态如何进入 Hepta forward、NDU 如何决定多输出 portfolio、训练梯度如何更新参数、更新后的参数如何作为 checkpoint 被实际 loader 冷启动并供后续推理使用。

既有研究与先前已审数值实现不因此被否定；本批只是没有发现能够把这些层直接闭合的新消费者。后续应把每个数值 producer 的真实调用者、实际参数类型和 durable artifact loader 对齐，不能用 model metadata、rollout、UI projection、语义 memory 或测试 marker 替代。

## 6. 验收与后继范围

本地早期 50 原源均已经正常全文 Git fetch，并用 Python metadata 核了 byte/SHA256/Git。后续 executor 断连发生于 metadata working-file 保存，原 session 49905 未取得正常终态；保留原输出与错误，不重发那次不明写入。余下完整阅读使用先前固定的全文缓存，显示 ID 与本地 shell chunk 明确区分。新文档通过正常 immutable Git create + full fetch 验证；若本地尚未恢复，交付会明确标注，不能把缓存或 Git 保全写成本地已落盘。

本批没有项目执行、模型导入、科学运行、Rust 编译、测试、H 调用或 Git ref 写入。标准哈希仅用于元数据完整性；没有密码分析或保护绕过研究。下一批固定队列为 50 个未读路径、391,075 字节，其中 27 个 Hepta 文件；继续 provider/catalog 实现和 Hepta 的 evidence/outbox/recovery、operator qualification、supervisor 正常生命周期。该队列在本批交付时仍为零语义信用。
