# B34 的全模态输出 portfolio 消费链定位

本文件只使用固定 9b849 源码及本批完整阅读。没有运行模型或测试，没有新增训练分数。B34 在 ROOT 验收前只计候选覆盖。

| 环节 | 本批直接可见的 producer / consumer | 证据边界 |
|---|---|---|
| 媒体输入描述 | v2/realtime、ThreadHistoryBuilder 的图片/音频 item，websocket 音频帧与采样率协议 | 载荷和协议语义，不是原始媒体神经 encoder |
| 请求初始内容 | ContextManager::for_prompt → normalization，按目标 input_modalities 保留或替换历史媒体 | 是 prompt/wire input；没有数值 latent h0 的构造 |
| 目录与后端选择 | create_model_provider → Configured/Bedrock；catalog → ModelInfo/model slug、context/tool/service-tier 选择 | metadata 控制请求，不是权重或模型训练状态 |
| forward 发送 | provider/model-provider-policy/realtime 的端点实现和请求 fixture；每物理 attempt 独立 owner/terminal | 本批没有新的本地 tensor forward 调用；mock文本或音频帧不等于模型质量 |
| 全局 NDU 与 portfolio | 本批未见调用 NDU objective、求解共享权重或选择多输出 portfolio 的消费者 | 不否定先前研究模块；这里没有新增产品桥接证据 |
| 训练更新 | 当前文件没有参数梯度、optimizer.step 或共享数值 head 更新 | memory extraction model ID、ephemeral marker、catalog刷新不能替代训练更新 |
| checkpoint 与冷加载 | model_switching/rollout测试恢复history、提示、设置；cache保存ModelInfo及版本/ETag | 语义状态/元数据恢复，未证明数值weights loader |
| 输出与效果恢复 | 默认 FailClosedProviderEffectAdapter；显式HTTP adapter要求外部合同，返回typed ACK/Unknown/status | 有可选接口实现，默认尚未取得真实外部效果资格；不能自动启用或重试Unknown |

## 有用的真实接线

1. 历史规范化位于实际 prompt 构建路径，不是单独未调用的辅助函数。切到文本模型时，图片/音频历史会在后续请求中替换；当前 turn 与下个 turn 的设置时点也有明确测试。
2. provider 工厂与 catalog 模式有实际构造分支。后续 NDU policy 若需要外部生成 backend，可以复用现存请求边界，但仍需明确输入状态、动作、输出质量、成本、停止和终态的 typed adapter。
3. provider policy 区分 logical binding 与 physical attempt，保留 pre-dispatch / indeterminate / terminal；后续 NDU scheduler 应接这个 owner 生命周期，不能用优化目标覆盖未决状态。
4. 历史回放的 recovery marker/generation/fingerprint 资格与 UI 展示状态分开。用 rollout作训练数据时，也不能把可显示的assistant输出自动当作已确认、可归因的物理生成样本。

## 应继续核实的产品闭环

需要找到具体产品 entrypoint，把四类原始输入交给真实 encoder，并确认编码状态对后续转移/奖励是否充分；再把状态送到实际 Hepta 数值 forward 和 NDU policy。应沿真实输出/质量/预算观测回到训练样本，核梯度对参数的更新、保存的 tensor/shape/dtype、loader读取与身份校验，以及更新后推理确实消费这些参数。

本批提供控制面与请求面已有接线的位置，不填入不存在的数值调用或训练成功。模型目录、能力字段、文件名中带model/runtime、history/version、semantic memory和mock source_id都不是数值链的替代物。

## 引用

完整原文与 Git/SHA 在 SOURCE_IDENTITIES.json；逐文件语义与精确行段在 FULL_READ_MANIFEST.json。核心文件：codex-rs/core/src/context_manager/history.rs、core/tests/suite/model_switching.rs、model-provider/src/provider.rs、model-provider/src/models_endpoint.rs、model-provider/src/provider_effect.rs、app-server-protocol/src/protocol/thread_history.rs。额外上下文仅核 compact.rs 的局部clone使用与 http-client/client.rs 的 Response别名，不增加全文件信用。完整固定版本链接见 REPORT_ZH.md。
