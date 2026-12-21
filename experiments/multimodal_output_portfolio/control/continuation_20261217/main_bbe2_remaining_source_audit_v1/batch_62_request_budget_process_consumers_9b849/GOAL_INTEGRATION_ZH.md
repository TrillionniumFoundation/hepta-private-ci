# B62：全模态 NDU 的真实消费者与代码接线边界

## 已存在的能力

本批读取的是产品控制面和原正常测试：连接器/模型目录、结构化请求、会话准入、上下文预算、工具执行、进程 bytes、会话恢复及外部图像调用。它们是实际实现，不能因为尚未接 NDU 就说成没有功能；相应 initialization/state/model/budget 名称也不能自动证明本地数值 encoder→初值→forward→递归 NDU→权重更新已经接通。

继承 ROOT 已核提交 `387d3d80fa6af462e0374835e2f702d2301377a7` 与 B61 目标附录 `0d3d8fd0e5afb36e97b86c48b6948de2addc4767`：研究树每叶已有四路输出、joint mean/min 评分、至多两次 refine；bank 输入是预编码 embedding。本文不把现有研究改写成“没有联合输出”，也不把 adapter 训练说成基础 encoder 端到端训练。没有本批新科学运行，不推断 θF 或全局最优已获得。

## 可核验映射

| 目标环节 | 本批真实 consumer | 最小代码级剩余接口 |
| --- | --- | --- |
| 原始多模态输入成为初值 | [codex-rs/core/tests/suite/truncation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/tests/suite/truncation.rs) 456–579 保留 tiny PNG input_image；[codex-rs/core/tests/suite/extension_sandbox.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/tests/suite/extension_sandbox.rs) 合法 turn-scoped grant 后调用外部图像服务；[codex-rs/app-server/src/request_processors/initialize_processor.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server/src/request_processors/initialize_processor.rs) 初始化客户端协议。 | 在结构化原始输入与研究 bank 之间增加 encoder adapter，显式声明原始/预编码身份、modality、shape/dtype/mask、encoder 版本和状态输出。协议初始化不等于数值初值。分别测试原始调用与缓存路径。 |
| forward output process | [codex-rs/app-server/src/request_processors/command_exec_processor.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server/src/request_processors/command_exec_processor.rs) 委托命令执行；[codex-rs/app-server/src/request_processors/process_exec_processor.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server/src/request_processors/process_exec_processor.rs) 委托 PTY/pipe 并收集 bytes；[codex-rs/core/tests/suite/tool_parallelism.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/tests/suite/tool_parallelism.rs) 测工具并行及输出顺序。 | 显式消费同一模型权重与状态的 forward adapter，返回共同四输出、下一状态、反馈和实际成本；进程输出和工具并行不自动成为数值 forward。 |
| 全局递归 NDU | [codex-rs/app-server/src/request_processors/catalog_processor.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server/src/request_processors/catalog_processor.rs) 消费模型/技能元数据；[codex-rs/core/tests/suite/rollout_budget.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/tests/suite/rollout_budget.rs) 消费 provider/weighted-token 使用量。 | 将真实四输出叶、机会 law、成本与声明 utility profile 送入同一递归 evaluator，明确精度、codec、Hamilton/连续 law 及代理目标。剩余预算不是 NDU 数值。 |
| 动态输出组合选择 | [codex-rs/app-server/src/request_processors/plugins/search.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server/src/request_processors/plugins/search.rs) 257–270 的发现结果 enabled=false；[codex-rs/core/tests/suite/token_budget.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/tests/suite/token_budget.rs) 测窗口、换模、摘要/重置；rollout_budget.rs475–518 明确 rollback 不退预算。 | 在已有四输出研究树上明确可行动作、原 κ 与成本约束、预算状态，再调用 policy/feasibility 并记录决策和可观察结果。目录命中、插件激活、截断不是最优模态 allocation。 |
| 数值训练和冷恢复 | [codex-rs/core/tests/suite/resume.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/tests/suite/resume.rs) 恢复历史；[codex-rs/core/tests/suite/agents_md.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/tests/suite/agents_md.rs) 恢复指令 WorldState；[codex-rs/core/tests/suite/prompt_cache_key.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/tests/suite/prompt_cache_key.rs) 共用根 session/cache key、保留不同 child thread id。 | 单独定义 numerical checkpoint/loader：架构、全部权重块/dtype、optimizer/训练步、encoder 与 codec/NDU 版本和完整身份；冷开后核相同真实 forward。会话历史/slug/cache key 不证明 weights 已加载。 |
| HIA/Hepta cell 承载 | [codex-rs/app-server/src/request_processors/environment_processor.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server/src/request_processors/environment_processor.rs) 返回 Ready/Pending/Disconnected/Unknown registry；[codex-rs/app-server/src/request_processors/mcp_event_stream.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server/src/request_processors/mcp_event_stream.rs) 管理能力与事件流。 | 分别绑定整数动作、F32 张量/梯度、utility 逆算子和跳跃/停止成本的真实后端能力，明确数据布局与有限资源合同。本批没有验证这些数值后端，不以 IPC 或语言存在宣称已支持全部模型。 |

## 已有消费者约束

agents_md.rs1003–1068 的多环境项目正文字节 cap 支持 F60 窄修复；外部包装不能重新计入并改变原合同。token_budget.rs669–794 要求 HeptaGovernance 或 active ToolPolicy 下不得偷偷调用未治理 notes/thread_hint。未来 adapter 应通过这些已有合法入口和策略边界。

[codex-rs/core/tests/suite/user_message_admission.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/tests/suite/user_message_admission.rs) 已有 oneshot/Barrier 控制正常准入、持久化先后和并发 turn；可复用为未来 adapter 的接受/执行/完成回归，无需增设测试专用公共授权 API。[codex-rs/core/tests/suite/turn_state.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/tests/suite/turn_state.rs) 的 opaque HTTP/WS turn state 是传输元数据，不能推出 encoder 状态对未来转移/奖励已经 Markov 充分。

provider token/window cap、rollout usage、进程退出/drain、四输出推理成本和训练 FLOP/显存是不同单位。后继应在 adapter 上显式记录单位与来源，再说明数值策略如何消费；不能默认把现有 token cap 变成 Merton 型资源状态。

## 有限闭合目标

先连接唯一可复现的合法入口：结构化 multimodal input → 声明的 encoder/bank adapter → 同一 frozen numerical checkpoint 的四输出 forward → 原递归 NDU/可行性 → 可观察输出与成本 → 冷加载核对。该闭合接口通过后，再把策略梯度/伴随更新加入同一版本化模型状态。本批没有实现或执行此桥，因此这是剩余代码接口清单。

静态数据流、数学条件、有限科学结果和产品接通分别验收。本批不能证明全局策略最优、完整 θF 可行、跨模态语义一致或 Hepta cell 使用了同一数值合同。下一固定菜单补普通资源所有权，不将已有 UNKNOWN 或未观察终态改成成功。
