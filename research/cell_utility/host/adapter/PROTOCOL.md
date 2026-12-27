# 主动授权的本机事件接入方案

先于新适配器的回放和故障实验登记。只读取固定的公开模拟档案，另用虚构事件测试。无账号、外部请求、工具执行、跟踪设置或自动采集。只新建本目录，复用原 [Controller](../controller.py)。

## 选择证据

采用 OpenAI Agents Python SDK 的 [RunItemStreamEvent](https://openai.github.io/openai-agents-python/ref/stream_events/) 的一个窄子集。[官方流式说明](https://openai.github.io/openai-agents-python/streaming/)将这类完整项目与逐 token 的原始事件区分，并说明中断和提前退出需要宿主另行处理。[类型文档](https://openai.github.io/openai-agents-python/ref/items/)列出了消息、工具请求、工具输出及函数结果与调用标识的关联。选取下表的匹配组合。

| event.type | event.name | item.type | 本次限定的 raw_item.type |
| --- | --- | --- | --- |
| run_item_stream_event | message_output_created | message_output_item | message |
| run_item_stream_event | tool_called | tool_call_item | function_call |
| run_item_stream_event | tool_output | tool_call_output_item | function_call_output |

[发布策略](https://openai.github.io/openai-agents-python/release/)允许 0.Y.Z 的次版本改变公共接口。只以 [v0.28.0](https://github.com/openai/openai-agents-python/releases/tag/v0.28.0) 为适配目标，不声称跨版本稳定。旧版 [OTel GenAI 页面](https://opentelemetry.io/docs/specs/semconv/gen-ai/index.md)已转移，[当前仓库](https://github.com/open-telemetry/semantic-conventions-genai)使用带 dev 的模式标识。这次不把通用遥测记录当作已授权的转录输入。

版本目标不等于运行过对应发行包。本机未安装 Agents SDK。拟提供显式投影函数、真实 SDK 可选离线类型测试、合成结构测试以及公开轨迹的完整对照。宿主补充已获准可见的用户线索位、单轮分组、全部结果已接受的证明与可信业务终态。SDK 事件自身不能证明用户同意、完成业务目标、轮次归属或某段文本适合训练。

## 验收

1. 学习和影子读取分别显式批准。授权与来源、用途、有效期、工具映射及线索开关绑定。使用 Controller 原有事务另记同意范围。未授权不能先迭代 SDK 事件。每个回调和终态重新核验。
2. 生产侧仅映射已知本地函数，按完整名字查表。接收端只收有限结构字段、轮次、事件顺序、数字工具类别和结果槽位。排除原文、参数、输出、身份、平台调用 ID 和凭证。一次助手动作仅允许一条回复或一组工具请求。未知类型、混合轮、模型变更、未完成工具组或过期授权关闭当前会话。终态必须由可信宿主另交。半轮不训练，重放不得重复累计。
3. 对照[原模拟回放](../replay.py)的 GPT、Claude 训练组和 o4-mini 影子组。逐项检查转换后的事件、训练矩、冻结权重、建议标签及撤回恢复。把不符合窄协议的历史样本单列并报告实际覆盖率，禁止静默补字段或删除失败样本。只在完全一致的范围内声称等价。
4. 测试未知、混合、重放、乱序、截断、撤回、过期、错误用途、过时模型和正文诱饵。报告载荷和剩余风险。本机试验不证明真实 SDK 分发语义、业务成功、安全隔离或链上资格。
