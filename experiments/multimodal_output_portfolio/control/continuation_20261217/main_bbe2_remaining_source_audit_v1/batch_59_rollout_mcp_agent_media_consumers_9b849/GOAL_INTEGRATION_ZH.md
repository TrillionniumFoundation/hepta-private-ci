# B59 与 encoder → forward → 递归 NDU → 输出组合目标的真实关系

## 可核验的当前结论

本批看到的是可用的产品外部模型调用与事件/会话系统，以及一个明确没有实例化的认知运行时入口。要把研究模型接到产品，必须完成实际数据和数值合同；不能用接口、协议名或“checkpoint”这个词代替消费者证据。以下只对固定9b849本批源码作判断，不把结论扩展为全仓不存在任何相关实现。

| 链路 | 本批实际消费者与证据 | 仍缺的代码级连接 |
| --- | --- | --- |
| 原始输入 | core/event_mapping 97–146把Text/Image URL/Audio URL转UserInput；MCP runner54–60与sample326–333只构造Text | 将真实bytes/采样参数交给确定版本encoder并生成明确shape/dtype/normalization的h0；URL或文本history不是编码张量 |
| 初始状态/恢复 | AgentControl从stored history创建InitialHistory；fork先flush并过滤上下文；MCP ThreadManager使用provider model manager | 研究bank预编码embedding与产品session状态之间需要显式adapter；不能把恢复聊天上下文等同于重新运行encoder或加载神经权重 |
| forward执行 | MCP start_thread/start_turn，next_event消费真实core事件；sample正常return会shutdown | 将固定数值checkpoint及其四个decoder head作为真实backend调用，返回实际payload、更新状态和资源receipt |
| 递归NDU | 本批rollout引用索引/ordinal是事件存储；没有调用研究recursive_ndu_adjoint或全局value归约 | 建立law、chance、STOP、成本、质量与implicit inverse的同义合同和真实callsite，再核与研究oracle互操作 |
| 多输出组合 | 协议assistant内容仅Text；image generation是独立item，MCP终值为threadId/content | 保留研究中已有四输出联合结果，产品返回需显式四payload及统一评分/动作/预算trace，不能把事件多类型直接算联合优化 |
| 全局资源 | RolloutBudget16–109已有root-thread树共享token计费/提醒 | 把实际模态时间、内存、计算成本接入状态和约束；token账本本身不求optimal portfolio，也没有动态最优分配证明 |
| Hepta运行时 | MCP processor78–107安装扩展但传入CognitiveRuntime::Absent，local_turn_lifecycle_enabled=false | 按实际backend能力实例化运行时并完成调用/结束/错误责任；不能只打开flag就宣称训练接线完成 |
| 参数训练和冷加载 | model/provider/reasoning被恢复；rollout保存文本事件和上下文 | 数值theta、optimizer、encoder是否冻结、实际梯度/更新、checkpoint后冷forward同义验收均需单独producer→consumer证据 |

来源：[MCP实际装配](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/mcp-server/src/message_processor.rs#L68-L144)、[文本入口与事件流](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/mcp-server/src/codex_tool_runner.rs#L54-L195)、[spawn与history恢复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/agent/control/spawn.rs#L126-L590)、[媒体映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/event_mapping.rs#L97-L255)、[协议形状](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/protocol/src/items.rs#L40-L146)、[预算](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/rollout_budget.rs#L16-L109)。

## 保留已完成的研究事实，不退回错误描述

先前 ROOT 已核并发布的建模更正指出，现有研究树每叶已有完整四输出、联合 mean/min 评分和至多两次修订。本批没有重跑或削减该事实；“产品MCP最后是文本”也不意味着“研究每叶只有一种输出”。缺口是研究数值实现和产品调用链的明确连接，而不是重新否认研究已存在的joint输出。[已发布建模更正](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/387d3d80fa6af462e0374835e2f702d2301377a7)

同样，固定law/class的旧upper和本批typed协议不能自动证明full-theta全局最优。当前研究中的不可行候选、PARTIAL与UNKNOWN由ROOT原科学记录决定，本批源码审计没有改变它们。

## 最小可实施的下一步

应先选一个现有真实ThreadManager调用点，定义可序列化且版本化的输入状态/四payload输出/资源receipt接口，接到已冻结的小模型forward。保留原权限、owner与取消责任，不能让数值工作逃出当前任务预算。接着用原研究oracle核一次同输入、同checkpoint、同law的forward/quality/NDU，确认能冷加载重现，再接训练梯度和更新；最后才讨论扩展到更大encoder、更多阶段与连续控制。这个顺序是实现设计，并非新增实验授权或完成记录。

HIA是否承担这些操作，必须由其实际类型、算子、数值误差和backend支持决定。本批没有HIA调用，不能因为MCP或Hepta扩展类型存在而给HIA添加任何“已运行全部模型”的能力声明。既有HIA有限native证据仍按原范围保存。

## 本批工程修复与研究目标的关系

F59-02维护冷恢复的选定rollout一致性；F59-03维护MCP异步请求的否定终态。这些是接入任何数值backend前有用的普通工程条件。完成它们仍不等于encoder已训练、NDU全局最优已证或全仓blocker已闭合。B59为50新文件静态证据，候选集合2943；正式前置2893，待ROOT接收，未自动迁移current main。
