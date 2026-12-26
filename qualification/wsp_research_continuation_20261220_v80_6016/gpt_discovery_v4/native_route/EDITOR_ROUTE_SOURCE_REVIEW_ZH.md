# HeptaRuntime 编辑器路由：固定源码核对与 GPT Agent 可行路径

本次没有启动编辑器或目标模型。检查仅使用已保存源码、正常 GitHub 只读接口和当前工具合同；没有读取凭据、环境变量、账户配置或探测任何提供商会话。

## 已核实的原生接口

固定版本为 `TrillionniumFoundation/hepta-runtime@588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1`。完整 Git 响应与原文字节保存在本目录。所有文件均用 Git blob SHA 复核，并记录独立 SHA256；这是源码版本证据，不是当前安装二进制的完整来源证明。

| 来源 | 核对到的事实 |
|---|---|
| [hia_contract.rs](https://github.com/TrillionniumFoundation/hepta-runtime/blob/588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1/src/mcp/hia_contract.rs) | 正常与 C703 编译选择对应两个嵌入 catalog，列出固定的 12 / 11 个 HIA 工具。这个入口没有 GPT/completion 生成工具。 |
| [hia_tool_catalog.json](https://github.com/TrillionniumFoundation/hepta-runtime/blob/588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1/src/mcp/hia_tool_catalog.json) | `hia_candidate` 的 change 是 import 或 patch；前者必须提供 retained source，后者必须提供 exact base、patch schema 与 retained patch。它接收已经写好的候选，不代替 Agent 生成提案。 |
| [hia_tool_catalog_c703_native_v1.json](https://github.com/TrillionniumFoundation/hepta-runtime/blob/588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1/src/mcp/hia_tool_catalog_c703_native_v1.json) | 输入格式范围有所区别，但 candidate 仍是给定 source/patch 的导入；不能由新版格式名字推断 GPT 调用能力。 |
| [hia_provider.rs](https://github.com/TrillionniumFoundation/hepta-runtime/blob/588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1/src/mcp/hia_provider.rs) | provider 选择既有受控 worker、验证来源/profile、冻结 request owner 并观察原 native job；模型参数不能选择 executable、host、storage 或 authority。这里的 provider 是 HIA worker 调度，不是已核实的 GPT 服务适配器。 |

`hia_context` budget 中确实有 `max_model_tokens` 和 `cost_policy` 字段，`hia_evaluate` 描述也要求保留模型与工具等成本。这说明合同有成本表达位置，但没有给出一个可调用的 GPT 请求入口、provider deployment ID 或权威计费回执。把“存在 token 字段”推成“已经接入可精确计费的 GPT editor”不成立。

固定源码的 candidate 接口接受已有 retained artifact；独立 agent 可在外部产生程序，再通过正常 HIA 导入、验证、评估、条件采用流程接入。当前本地 typed-array DAG 仍不是被这些 catalog 宣告支持的 HIA 语言。不能把 Python/NumPy 图直接标成 HIA 原生代码，也不能用 HIA code generation 回滚承诺模型权重、optimizer、业务状态和已完成 I/O 的回滚。

补充只读代码搜索 `chat_completion`、`editor_model` 未返回匹配；`model_call` 匹配的是研究记录的计数。搜索回执已保留。负搜索结果只约束本次查询覆盖，不能证明整个用户环境、其他分支或其他平台不存在编辑器。结论是：在当前已核实的 HeptaRuntime HIA 合同中，没有找到可直接调用的 GPT editor route；不据此停下本地实现。

## 可单独采用的实际 GPT Agent 路线

当前 `collaboration.spawn_agent` 允许 `fork_turns="none"`。模型默认继承父 agent，工具目录可列出 GPT 模型族。此次只读取模型目录，没有创建 editor。后续若 root 选择这条路线，固定以下范围：

1. 一次 editor 创建、best-of-one、零修复调用。消息只含冻结任务、语言约束和 capsule 可见视图；完整传入 UTF-8 字节与 SHA 先保存。原始支持先验、全部 2688 原始字与真实 activation 摘要可见，作者 patch、V3 结果、训练梯度、dev/test 标签不传入。
2. Agent 在看到实际 capsule 后自行选择图结构、常数和数据依赖，输出唯一 JSON DAG。主控不预写 LDA/task-vector/公开补丁后再让它署名；也不从多个 proposal 中择优。
3. 明确指示 editor 不调用工具、不读取共享文件、不向其他 agent 请求数据。`fork_turns=none` 只限制继承的对话，不移除共享文件系统、工具或模型已有知识，因此这里只承诺冻结传入内容和可观察轨迹，不能宣称硬隔离、无预训练污染或可靠阻止越界工具调用。
4. 保存实际 spawn 请求/返回、agent identity、全部可见消息、原始最终响应和可得到的工具轨迹。当前 collaboration 合同没有独立的完整 child-transcript 导出、input/output token receipt 或账单字段；缺失项填 `unknown`，不能用 editor 自报替代权威日志。若可观察到额外工具/数据访问，作为明确协议偏离保留，不能写成 capsule-only 实验。
5. 费用和 token 上限在没有可执行控制的这条路线中是期望预算，不能称为已强制执行的美元或 token cap。Agent wall time、返回字节数和候选程序大小仍可记录；不得做等总发现成本或等 token 的速度结论。原 V4 方案中要求完整计费后才能推进的表述由这份分支方案透明放宽，原文和 ZIP 保持不变。
6. 原始响应必须按已冻结输出语法接收；超长、解析失败、预算失败都保留真实失败和成本，不发 repair，不再创建另一个 editor，不自动更换模型。输入/输出格式检查与科学质量门分开。

父模型所属 GPT 家族由当前会话合同支持；精确 provider deployment ID 若未由实际接口回传则仍为未知。模型目录显示可选名称不等于本次调用实际选用了该部署。后续调用继续按已有规则默认继承，不擅自改模型档位。

## 决策边界

这条 Agent 路线足以开展“一个 GPT agent 在明确传入证据后生成一个新程序”的有界探索，但成本与上下文证据弱于独立可计费、工具禁用的服务端调用。这个局限不会阻止当前本地 DAG、参数验证、回滚和 A/B 源码准备。真实 editor 创建与新 GPU 阶段仍等待当前源码和正常计划审查；本次结果没有补写任何实际 GPT 提案或模型质量收益。
